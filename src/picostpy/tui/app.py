from __future__ import annotations
from textual.app import App, ComposeResultfrom textual.containers import Vertical
from textual.widgets import Footer, Header, Static
from picostpy.core.config import AppConfigfrom picostpy.proxy.server import ProxyServer

class WatchdogApp(App[None]):    CSS_PATH = "theme.tcss"
    TITLE = "picostpy"    SUB_TITLE = "Live AI Token & Spend Watchdog"
    def __init__(self, proxy: ProxyServer, config: AppConfig) -> None:
        super().__init__()        self.proxy = proxy
        self.config = config
    def compose(self) -> ComposeResult:        yield Header(show_clock=True)
        yield Static("Starting watchdog...", id="stats-bar")        yield Vertical(id="spark-panel")
        yield Vertical(id="calls-panel")        yield Static(f"Proxy: {self.proxy.base_url}", id="status-banner")
        yield Footer()













