from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Footer, Header, Static

from picostpy.core.config import AppConfig
from picostpy.proxy.server import ProxyServer
from picostpy.tui.widgets import StatsBar, TokSparkline


class WatchdogApp(App[None]):
    CSS_PATH = "theme.tcss"
    TITLE = "picostpy"
    SUB_TITLE = "Live AI Token & Spend Watchdog"

    def __init__(self, proxy: ProxyServer, config: AppConfig) -> None:
        super().__init__()
        self.proxy = proxy
        self.config = config

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield StatsBar(id="stats-bar")
        yield TokSparkline(id="spark-panel")
        yield Vertical(id="calls-panel")
        yield Static(f"Proxy: {self.proxy.base_url}", id="status-banner")
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_stats()
        self.set_interval(0.5, self._refresh_stats)

    def _refresh_stats(self) -> None:
        stats = self.query_one("#stats-bar", StatsBar)
        stats.refresh_from(
            tracker=self.proxy.tracker,
            paused=self.proxy.paused,
            killed_count=len(self.proxy.killed_keys),
        )
        spark = self.query_one("#spark-panel", TokSparkline)
        spark.refresh_from(self.proxy.tracker)
