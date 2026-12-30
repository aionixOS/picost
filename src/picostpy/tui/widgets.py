from __future__ import annotations
from rich.text import Textfrom textual.app import ComposeResult
from textual.containers import Verticalfrom textual.widgets import Sparkline, Static
from picostpy.core.tracker import LiveTracker

class StatsBar(Static):    def refresh_from(self, tracker: LiveTracker, paused: bool, killed_count: int) -> None:
        rate = tracker.current_tok_per_sec()        text = Text()
        text.append("SPEND ", style="bold #8b949e")        text.append(f"${tracker.total_cost_usd:.5f}", style="bold #3fb950")
        text.append("   |   ", style="#30363d")        text.append("TOK/S ", style="bold #8b949e")
        text.append(f"{rate:.1f}", style="bold #58a6ff")        text.append("   |   ", style="#30363d")
        text.append("MODEL ", style="bold #8b949e")        text.append(tracker.active_model, style="bold #e6edf3")
        text.append("   |   ", style="#30363d")        text.append("CALLS ", style="bold #8b949e")
        text.append(str(tracker.total_calls), style="bold #e6edf3")        if paused:
            text.append("   |   PAUSED", style="bold #d29922")        if killed_count > 0:
            text.append(f"   |   KILLED:{killed_count}", style="bold #ff7b72")        self.update(text)

class TokSparkline(Vertical):    def compose(self) -> ComposeResult:
        yield Static("TOKENS / SEC (LIVE)", id="spark-label")        yield Sparkline(data=[0.0] * 40, id="tok-sparkline")
    def refresh_from(self, tracker: LiveTracker) -> None:
        rate = tracker.sample_sparkline()        label = self.query_one("#spark-label", Static)
        label.update(f"TOKENS / SEC  live={rate:.1f}  peak={tracker.peak_tok_per_sec:.1f}")        spark = self.query_one("#tok-sparkline", Sparkline)
        spark.data = list(tracker.tok_history)





















