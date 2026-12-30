from __future__ import annotations
from collections.abc import Callablefrom dataclasses import dataclass
from typing import Any
from picostpy.core.models import CallRecord
@dataclass(slots=True)
class WatchdogEvent:    kind: str
    record: CallRecord | None = None    payload: Any = None

Subscriber = Callable[[WatchdogEvent], None]
class EventBus:
    def __init__(self) -> None:        self._subscribers: list[Subscriber] = []
    def subscribe(self, callback: Subscriber) -> Callable[[], None]:
        self._subscribers.append(callback)
        def unsubscribe() -> None:            if callback in self._subscribers:
                self._subscribers.remove(callback)
        return unsubscribe
    def emit(self, event: WatchdogEvent) -> None:        for callback in list(self._subscribers):
            callback(event)

















