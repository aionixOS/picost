from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import DataTable, Sparkline, Static

from picostpy.core.models import CallRecord, RequestStatus
from picostpy.core.tracker import LiveTracker


class StatsBar(Static):
    def refresh_from(self, tracker: LiveTracker, paused: bool, killed_count: int) -> None:
        rate = tracker.current_tok_per_sec()
        text = Text()
        text.append("SPEND ", style="bold #8b949e")
        text.append(f"${tracker.total_cost_usd:.5f}", style="bold #3fb950")
        text.append("   |   ", style="#30363d")
        text.append("TOK/S ", style="bold #8b949e")
        text.append(f"{rate:.1f}", style="bold #58a6ff")
        text.append("   |   ", style="#30363d")
        text.append("MODEL ", style="bold #8b949e")
        text.append(tracker.active_model, style="bold #e6edf3")
        text.append("   |   ", style="#30363d")
        text.append("CALLS ", style="bold #8b949e")
        text.append(str(tracker.total_calls), style="bold #e6edf3")
        if paused:
            text.append("   |   PAUSED", style="bold #d29922")
        if killed_count > 0:
            text.append(f"   |   KILLED:{killed_count}", style="bold #ff7b72")
        self.update(text)


class TokSparkline(Vertical):
    def compose(self) -> ComposeResult:
        yield Static("TOKENS / SEC (LIVE)", id="spark-label")
        yield Sparkline(data=[0.0] * 40, id="tok-sparkline")

    def refresh_from(self, tracker: LiveTracker) -> None:
        rate = tracker.sample_sparkline()
        label = self.query_one("#spark-label", Static)
        label.update(f"TOKENS / SEC  live={rate:.1f}  peak={tracker.peak_tok_per_sec:.1f}")
        spark = self.query_one("#tok-sparkline", Sparkline)
        spark.data = list(tracker.tok_history)


class CallsTable(DataTable):
    def on_mount(self) -> None:
        self.cursor_type = "row"
        self.zebra_stripes = True
        self.add_columns(
            "TIME",
            "PROVIDER",
            "MODEL",
            "KEY",
            "STATUS",
            "IN",
            "OUT",
            "TOK/S",
            "COST",
            "MS",
        )

    def _status_cell(self, status: RequestStatus) -> Text:
        color = "#8b949e"
        if status == RequestStatus.COMPLETED:
            color = "#3fb950"
        elif status == RequestStatus.STREAMING:
            color = "#58a6ff"
        elif status == RequestStatus.BLOCKED:
            color = "#ff7b72"
        elif status == RequestStatus.THROTTLED:
            color = "#d29922"
        elif status == RequestStatus.ERROR:
            color = "#f85149"
        return Text(status.value.upper(), style=f"bold {color}")

    def refresh_calls(self, calls: list[CallRecord]) -> None:
        prev_row = self.cursor_row
        self.clear(columns=False)
        for call in calls:
            self.add_row(
                call.timestamp.strftime("%H:%M:%S"),
                call.provider.value,
                call.effective_model,
                call.api_key_label,
                self._status_cell(call.status),
                str(call.usage.input_tokens),
                str(call.usage.output_tokens),
                f"{call.tokens_per_sec:.1f}",
                f"${call.cost_usd:.5f}",
                f"{call.latency_ms:.0f}",
                key=call.id,
            )
        if calls and 0 <= prev_row < len(calls):
            self.move_cursor(row=prev_row)

    def selected_key_label(self) -> str | None:
        if self.row_count == 0:
            return None
        row_data = self.get_row_at(self.cursor_row)
        if len(row_data) >= 4:
            return str(row_data[3])
        return None
