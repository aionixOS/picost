from __future__ import annotations

from collections.abc import Callable

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Footer, Header, Static

from picostpy.core.config import AppConfig
from picostpy.core.events import WatchdogEvent
from picostpy.proxy.server import ProxyServer
from picostpy.tui.widgets import CallsTable, StatsBar, TokSparkline


class WatchdogApp(App[None]):
    CSS_PATH = "theme.tcss"
    TITLE = "picostpy"
    SUB_TITLE = "Live AI Token & Spend Watchdog"
    BINDINGS = [
        Binding("ctrl+k", "kill_switch", "Kill/Unkill Key", priority=True),
        Binding("p", "toggle_pause", "Pause/Resume"),
        Binding("c", "clear_calls", "Clear"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, proxy: ProxyServer, config: AppConfig) -> None:
        super().__init__()
        self.proxy = proxy
        self.config = config
        self._unsubscribe: Callable[[], None] | None = None
        self._dirty_table = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield StatsBar(id="stats-bar")
        yield TokSparkline(id="spark-panel")
        with Vertical(id="calls-panel"):
            yield CallsTable(id="calls-table")
        yield Static(f"Proxy: {self.proxy.base_url}  |  Ctrl+K kill key  |  p pause", id="status-banner")
        yield Footer()

    def on_mount(self) -> None:
        self._unsubscribe = self.proxy.bus.subscribe(self._on_watchdog_event)
        self._refresh_all()
        self.set_interval(0.5, self._tick)

    def on_unmount(self) -> None:
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    def _on_watchdog_event(self, event: WatchdogEvent) -> None:
        self._dirty_table = True

    def _tick(self) -> None:
        self._refresh_stats()
        if self._dirty_table:
            self._dirty_table = False
            self._refresh_table()

    def _refresh_all(self) -> None:
        self._refresh_stats()
        self._refresh_table()

    def _refresh_stats(self) -> None:
        stats = self.query_one("#stats-bar", StatsBar)
        stats.refresh_from(
            tracker=self.proxy.tracker,
            paused=self.proxy.paused,
            killed_count=len(self.proxy.killed_keys),
        )
        spark = self.query_one("#spark-panel", TokSparkline)
        spark.refresh_from(self.proxy.tracker)

    def _refresh_table(self) -> None:
        table = self.query_one("#calls-table", CallsTable)
        table.refresh_calls(self.proxy.tracker.recent_calls())

    def _set_banner(self, message: str) -> None:
        banner = self.query_one("#status-banner", Static)
        banner.update(message)

    def action_kill_switch(self) -> None:
        table = self.query_one("#calls-table", CallsTable)
        target = table.selected_key_label() or "*"
        if self.proxy.is_key_killed(target):
            self.proxy.unkill_key(target)
            label = "ALL keys" if target == "*" else f"key {target}"
            self._set_banner(f"Restored {label}  |  Proxy: {self.proxy.base_url}")
        else:
            self.proxy.kill_key(target)
            label = "ALL keys" if target == "*" else f"key {target}"
            self._set_banner(f"KILL SWITCH ON for {label} (press Ctrl+K to restore)")
        self._refresh_stats()

    def action_toggle_pause(self) -> None:
        paused = self.proxy.toggle_pause()
        state = "PAUSED" if paused else "LIVE"
        self._set_banner(f"Proxy {state}: {self.proxy.base_url}  |  Ctrl+K kill key")
        self._refresh_stats()

    def action_clear_calls(self) -> None:
        self.proxy.tracker.clear()
        self._refresh_all()
        self._set_banner(f"Cleared table  |  Proxy: {self.proxy.base_url}")
