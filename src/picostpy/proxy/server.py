from __future__ import annotations

import asyncio
import json
import time

import httpx
from aiohttp import web

from picostpy.core.config import AppConfig
from picostpy.core.events import EventBus, WatchdogEvent
from picostpy.core.models import CallRecord, RequestStatus
from picostpy.core.pricing import load_prices
from picostpy.core.tracker import LiveTracker
from picostpy.proxy.forwarder import (
    HOP_BY_HOP_HEADERS,
    build_upstream_url,
    detect_provider,
    extract_api_key_label,
    extract_usage_from_json,
    filter_request_headers,
    parse_request_meta,
)
from picostpy.proxy.sse import SseAccumulator, estimate_tokens_from_text


class ProxyServer:
    def __init__(
        self,
        config: AppConfig,
        bus: EventBus | None = None,
        tracker: LiveTracker | None = None,
    ) -> None:
        self.config = config
        self.host = config.proxy.host
        self.port = config.proxy.port
        self.bus = bus or EventBus()
        self.tracker = tracker or LiveTracker(load_prices(config.custom_prices))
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
        self.bus.emit(WatchdogEvent(kind="state", payload={"paused": self.paused}))
        return self.paused

    def kill_key(self, label: str) -> None:
        self.killed_keys.add(label)
        self.bus.emit(WatchdogEvent(kind="kill", payload={"key": label, "action": "kill"}))

    def unkill_key(self, label: str) -> None:
        self.killed_keys.discard(label)
        self.bus.emit(WatchdogEvent(kind="kill", payload={"key": label, "action": "unkill"}))

    def is_key_killed(self, label: str) -> bool:
        return "*" in self.killed_keys or label in self.killed_keys

    def _publish(self, record: CallRecord) -> None:
        self.tracker.upsert_call(record)
        self.bus.emit(WatchdogEvent(kind="call", record=record))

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
                "total_cost_usd": round(self.tracker.total_cost_usd, 6),
                "total_calls": self.tracker.total_calls,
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
            self._publish(record)
            return web.json_response(
                {"error": {"message": "proxy paused by picostpy"}},
                status=503,
            )

        if self.is_key_killed(key_label):
            record.status = RequestStatus.BLOCKED
            record.status_code = 429
            self._publish(record)
            return web.json_response(
                {"error": {"message": f"key {key_label} blocked by picostpy kill switch"}},
                status=429,
            )

        self._publish(record)
        assert self._client is not None
        upstream_url = build_upstream_url(
            self.config.proxy,
            provider,
            request.path,
            request.query_string,
        )
        fwd_headers = filter_request_headers(raw_headers)
        started = time.perf_counter()

        try:
            if streaming:
                return await self._handle_streaming(
                    request=request,
                    record=record,
                    upstream_url=upstream_url,
                    fwd_headers=fwd_headers,
                    body=body,
                    started=started,
                )

            upstream_resp = await self._client.request(
                method=request.method,
                url=upstream_url,
                headers=fwd_headers,
                content=body,
            )
        except httpx.HTTPError as exc:
            record.status = RequestStatus.ERROR
            record.status_code = 502
            record.error_message = str(exc)
            record.latency_ms = (time.perf_counter() - started) * 1000.0
            self._publish(record)
            return web.json_response(
                {"error": {"message": f"upstream error: {exc}"}},
                status=502,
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

        if record.usage.output_tokens > 0:
            self.tracker.record_tokens_delta(record.usage.output_tokens)
            if elapsed_ms > 0:
                record.tokens_per_sec = record.usage.output_tokens / (elapsed_ms / 1000.0)
        self._publish(record)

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

    async def _handle_streaming(
        self,
        request: web.Request,
        record: CallRecord,
        upstream_url: str,
        fwd_headers: dict[str, str],
        body: bytes,
        started: float,
    ) -> web.StreamResponse:
        assert self._client is not None
        record.status = RequestStatus.STREAMING
        self._publish(record)
        acc = SseAccumulator(provider=record.provider)
        prompt_est = estimate_tokens_from_text(body.decode("utf-8", errors="ignore"))
        first_chunk_seen = False

        async with self._client.stream(
            method=request.method,
            url=upstream_url,
            headers=fwd_headers,
            content=body,
        ) as upstream_resp:
            resp_headers = {
                k: v
                for k, v in upstream_resp.headers.items()
                if k.lower() not in HOP_BY_HOP_HEADERS
            }
            stream_resp = web.StreamResponse(
                status=upstream_resp.status_code,
                headers=resp_headers,
            )
            await stream_resp.prepare(request)
            record.status_code = upstream_resp.status_code

            async for chunk in upstream_resp.aiter_bytes():
                if self.is_key_killed(record.api_key_label) or self.paused:
                    record.status = RequestStatus.BLOCKED if self.is_key_killed(record.api_key_label) else RequestStatus.THROTTLED
                    break
                if not first_chunk_seen and chunk:
                    first_chunk_seen = True
                    record.ttft_ms = (time.perf_counter() - started) * 1000.0
                added_chars = acc.feed(chunk)
                if added_chars > 0:
                    est_delta = max(1, added_chars // 4)
                    self.tracker.record_tokens_delta(est_delta)
                await stream_resp.write(chunk)

            await stream_resp.write_eof()

        record.usage = acc.finalize()
        if record.usage.input_tokens == 0 and prompt_est > 0:
            record.usage.input_tokens = prompt_est
        if acc.model:
            record.model = acc.model
        record.latency_ms = (time.perf_counter() - started) * 1000.0
        if record.latency_ms > 0 and record.usage.output_tokens > 0:
            record.tokens_per_sec = record.usage.output_tokens / (record.latency_ms / 1000.0)
        if record.status == RequestStatus.STREAMING:
            record.status = RequestStatus.COMPLETED if record.status_code < 400 else RequestStatus.ERROR
        self._publish(record)
        return stream_resp
