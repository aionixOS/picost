from __future__ import annotations

import asyncio
import json
import time

import httpx
from aiohttp import web

from picostpy.core.config import AppConfig
from picostpy.core.models import CallRecord, RequestStatus
from picostpy.proxy.forwarder import (
    HOP_BY_HOP_HEADERS,
    build_upstream_url,
    detect_provider,
    extract_api_key_label,
    extract_usage_from_json,
    filter_request_headers,
    parse_request_meta,
)


class ProxyServer:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.host = config.proxy.host
        self.port = config.proxy.port
        self.paused = False
        self.killed_keys: set[str] = set()
        self.app = web.Application(client_max_size=64 * 1024 * 1024)
        self.app.router.add_get("/_picost/health", self._handle_health)
        self.app.router.add_route("*", "/{path:.*}", self._handle_proxy)
        self._runner: web.AppRunner | None = None
        self._site: web.TCPSite | None = None
        self._client: httpx.AsyncClient | None = None

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def toggle_pause(self) -> bool:
        self.paused = not self.paused
        return self.paused

    def kill_key(self, label: str) -> None:
        self.killed_keys.add(label)

    def unkill_key(self, label: str) -> None:
        self.killed_keys.discard(label)

    def is_key_killed(self, label: str) -> bool:
        return "*" in self.killed_keys or label in self.killed_keys

    async def start(self) -> None:
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.config.proxy.timeout_sec),
            follow_redirects=False,
        )
        self._runner = web.AppRunner(self.app)
        await self._runner.setup()
        self._site = web.TCPSite(self._runner, self.host, self.port)
        await self._site.start()
        if self._site._server and self._site._server.sockets:
            self.port = int(self._site._server.sockets[0].getsockname()[1])

    async def stop(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None
            self._site = None

    async def run_forever(self) -> None:
        await self.start()
        try:
            await asyncio.Event().wait()
        finally:
            await self.stop()

    async def _handle_health(self, request: web.Request) -> web.Response:
        return web.json_response(
            {
                "status": "ok",
                "paused": self.paused,
                "killed_keys": sorted(self.killed_keys),
            }
        )

    async def _handle_proxy(self, request: web.Request) -> web.StreamResponse:
        raw_headers = dict(request.headers)
        key_label = extract_api_key_label(raw_headers)
        provider = detect_provider(request.path, raw_headers)
        body = await request.read()
        model, streaming = parse_request_meta(body)
        record = CallRecord(
            provider=provider,
            endpoint=request.path,
            method=request.method,
            model=model,
            api_key_label=key_label,
            streaming=streaming,
        )

        if self.paused:
            record.status = RequestStatus.THROTTLED
            record.status_code = 503
            return web.json_response(
                {"error": {"message": "proxy paused by picostpy"}},
                status=503,
            )

        if self.is_key_killed(key_label):
            record.status = RequestStatus.BLOCKED
            record.status_code = 429
            return web.json_response(
                {"error": {"message": f"key {key_label} blocked by picostpy kill switch"}},
                status=429,
            )

        assert self._client is not None
        upstream_url = build_upstream_url(
            self.config.proxy,
            provider,
            request.path,
            request.query_string,
        )
        fwd_headers = filter_request_headers(raw_headers)
        started = time.perf_counter()

        upstream_resp = await self._client.request(
            method=request.method,
            url=upstream_url,
            headers=fwd_headers,
            content=body,
        )
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        resp_body = upstream_resp.content
        record.status_code = upstream_resp.status_code
        record.latency_ms = elapsed_ms
        record.status = RequestStatus.COMPLETED if upstream_resp.status_code < 400 else RequestStatus.ERROR

        try:
            payload = json.loads(resp_body.decode("utf-8", errors="ignore"))
            if isinstance(payload, dict):
                record.usage = extract_usage_from_json(payload, provider)
        except json.JSONDecodeError:
            pass

        resp_headers = {
            k: v
            for k, v in upstream_resp.headers.items()
            if k.lower() not in HOP_BY_HOP_HEADERS
        }
        return web.Response(
            body=resp_body,
            status=upstream_resp.status_code,
            headers=resp_headers,
        )
