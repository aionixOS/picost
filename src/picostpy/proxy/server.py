from __future__ import annotations
import asynciofrom aiohttp import web
from picostpy.core.config import AppConfig

class ProxyServer:    def __init__(self, config: AppConfig) -> None:
        self.config = config        self.host = config.proxy.host
        self.port = config.proxy.port        self.paused = False
        self.killed_keys: set[str] = set()        self.app = web.Application(client_max_size=64 * 1024 * 1024)
        self.app.router.add_get("/_picost/health", self._handle_health)        self.app.router.add_route("*", "/{path:.*}", self._handle_proxy)
        self._runner: web.AppRunner | None = None        self._site: web.TCPSite | None = None
    @property
    def base_url(self) -> str:        return f"http://{self.host}:{self.port}"
    def toggle_pause(self) -> bool:
        self.paused = not self.paused        return self.paused
    def kill_key(self, label: str) -> None:
        self.killed_keys.add(label)
    def unkill_key(self, label: str) -> None:        self.killed_keys.discard(label)
    def is_key_killed(self, label: str) -> bool:
        return "*" in self.killed_keys or label in self.killed_keys
    async def start(self) -> None:        self._runner = web.AppRunner(self.app)
        await self._runner.setup()        self._site = web.TCPSite(self._runner, self.host, self.port)
        await self._site.start()        if self._site._server and self._site._server.sockets:
            self.port = int(self._site._server.sockets[0].getsockname()[1])
    async def stop(self) -> None:        if self._runner is not None:
            await self._runner.cleanup()            self._runner = None
            self._site = None
    async def run_forever(self) -> None:        await self.start()
        try:            await asyncio.Event().wait()
        finally:            await self.stop()
    async def _handle_health(self, request: web.Request) -> web.Response:
        return web.json_response(            {
                "status": "ok",                "paused": self.paused,
                "killed_keys": sorted(self.killed_keys),            }
        )
    async def _handle_proxy(self, request: web.Request) -> web.Response:        if self.paused:
            return web.json_response(                {"error": {"message": "proxy paused by picostpy"}},
                status=503,            )
        return web.json_response(            {"error": {"message": "forwarding not configured"}},
            status=501,        )







































