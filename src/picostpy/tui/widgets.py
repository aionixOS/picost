from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import DataTable, Sparkline, Static

from picostpy.core.models import CallRecord, RequestStatus
from picostpy.core.tracker import LiveTracker

ASCII_LOGO = (
    '88""Yb 88  dP""b8  dP"Yb  .dP"Y8 888888 88""Yb Yb  dP\n'
    '88__dP 88 dP   `" dP   Yb `Ybo."   88   88__dP  YbdP\n'
    '88"""  88 Yb      Yb   dP o.`Y8b   88   88"""    8P\n'
    "88     88  YboodP  YbodP  8bodP'   88   88      dP"
)

MASCOT_IDLE = (
    " /\\_/\\\n"
    "( o.o )  sniffing...\n"
    " > ^ <   all quiet"
)

MASCOT_BUSY = (
    " /\\_/\\\n"
    "( ^.^ )  nom nom tok\n"
    " > = <   chomping"
)

MASCOT_PRICEY = (
    " /\\_/\\\n"
    "( O_O )  bro pls...\n"
    " > ~ <   my wallet"
)

MASCOT_PAUSED = (
    " /\\_/\\\n"
    "( -.- )  zZz nap\n"
    " > _ <   paused"
)

MASCOT_KILLED = (
    " /\\_/\\\n"
    "( x_x )  BONK!\n"
    " > ! <   key blocked"
)


class AsciiBanner(Static):
    def on_mount(self) -> None:
        self.update(Text(ASCII_LOGO, style="bold #cba6f7"))


class MascotBox(Static):
    def refresh_from(self, tracker: LiveTracker, paused: bool, killed_count: int) -> None:
        if killed_count > 0:
            art = MASCOT_KILLED
            style = "bold #f38ba8"
        elif paused:
            art = MASCOT_PAUSED
            style = "bold #f9e2af"
        elif tracker.total_cost_usd >= 0.25:
            art = MASCOT_PRICEY
            style = "bold #fab387"
        elif tracker.current_tok_per_sec() > 1.0:
            art = MASCOT_BUSY
            style = "bold #a6e3a1"
        else:
            art = MASCOT_IDLE
            style = "#89dceb"
        self.update(Text(art, style=style))


class StatsBar(Static):
    def refresh_from(self, tracker: LiveTracker, paused: bool, killed_count: int) -> None:
        rate = tracker.current_tok_per_sec()
        text = Text()
        text.append("wallet ", style="#bac2de")
        text.append(f"${tracker.total_cost_usd:.5f}", style="bold #a6e3a1")
        text.append("   ~   ", style="#585b70")
        text.append("speed ", style="#bac2de")
        text.append(f"{rate:.1f} tok/s", style="bold #89dceb")
        text.append("   ~   ", style="#585b70")
        text.append("brain ", style="#bac2de")
        text.append(tracker.active_model, style="bold #cba6f7")
        text.append("   ~   ", style="#585b70")
        text.append("pings ", style="#bac2de")
        text.append(str(tracker.total_calls), style="bold #f9e2af")
        if paused:
            text.append("   ~   [nap mode]", style="bold #f9e2af")
        if killed_count > 0:
            text.append(f"   ~   [bonked:{killed_count}]", style="bold #f38ba8")
        self.update(text)


class TokSparkline(Vertical):
    def compose(self) -> ComposeResult:
        yield Static("token muncher  (live)", id="spark-label")
        yield Sparkline(data=[0.0] * 40, id="tok-sparkline")

    def refresh_from(self, tracker: LiveTracker) -> None:
        rate = tracker.sample_sparkline()
        label = self.query_one("#spark-label", Static)
        text = Text()
        text.append("token muncher   ", style="bold #94e2d5")
        text.append(f"now: {rate:.1f}/s", style="bold #a6e3a1")
        text.append("   ", style="#585b70")
        text.append(f"high score: {tracker.peak_tok_per_sec:.1f}/s", style="bold #f9e2af")
        label.update(text)
        spark = self.query_one("#tok-sparkline", Sparkline)
        spark.data = list(tracker.tok_history)


class CallsTable(DataTable):
    def on_mount(self) -> None:
        self.cursor_type = "row"
        self.zebra_stripes = True
        self.add_columns(
            "when",
            "who",
            "brain",
            "key",
            "vibe",
            "in",
            "out",
            "tok/s",
            "spent",
            "ms",
        )

    def _status_cell(self, status: RequestStatus) -> Text:
        mapping = {
            RequestStatus.COMPLETED: ("done", "bold #a6e3a1"),
            RequestStatus.STREAMING: ("typing..", "bold #89dceb"),
            RequestStatus.BLOCKED: ("bonked", "bold #f38ba8"),
            RequestStatus.THROTTLED: ("napping", "bold #f9e2af"),
            RequestStatus.ERROR: ("oops", "bold #fab387"),
            RequestStatus.PENDING: ("waiting", "#b4befe"),
        }
        label, color = mapping.get(status, (status.value, "#b4befe"))
        return Text(label, style=color)

    def refresh_calls(self, calls: list[CallRecord]) -> None:
        prev_row = self.cursor_row
        self.clear(columns=False)
        for call in calls:
            self.add_row(
                Text(call.timestamp.strftime("%H:%M:%S"), style="#9399b2"),
                Text(call.provider.value, style="#89b4fa"),
                Text(call.effective_model, style="#cdd6f4"),
                Text(call.api_key_label, style="#b4befe"),
                self._status_cell(call.status),
                str(call.usage.input_tokens),
                str(call.usage.output_tokens),
                Text(f"{call.tokens_per_sec:.1f}", style="#94e2d5"),
                Text(f"${call.cost_usd:.5f}", style="#a6e3a1"),
                Text(f"{call.latency_ms:.0f}", style="#f9e2af"),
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
