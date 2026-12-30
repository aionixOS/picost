from __future__ import annotations
import timefrom collections import deque
from picostpy.core.models import CallRecord, ModelPrice, RequestStatus
from picostpy.core.pricing import estimate_cost_usd
class LiveTracker:
    def __init__(self, prices: dict[str, ModelPrice], max_calls: int = 200) -> None:        self.prices = prices
        self.max_calls = max_calls        self.calls: dict[str, CallRecord] = {}
        self.order: deque[str] = deque(maxlen=max_calls)        self.total_cost_usd: float = 0.0
        self.total_input_tokens: int = 0        self.total_output_tokens: int = 0
        self.total_calls: int = 0        self.blocked_calls: int = 0
        self.active_model: str = "-"        self.peak_tok_per_sec: float = 0.0
        self._token_samples: deque[tuple[float, int]] = deque()        self.tok_history: deque[float] = deque([0.0] * 40, maxlen=40)
    def record_tokens_delta(self, tokens: int) -> None:
        if tokens <= 0:            return
        now = time.monotonic()        self._token_samples.append((now, tokens))
        self._prune_samples(now)
    def current_tok_per_sec(self, window_sec: float = 5.0) -> float:        now = time.monotonic()
        self._prune_samples(now, window_sec)        if not self._token_samples:
            return 0.0        total = sum(count for _, count in self._token_samples)
        rate = total / window_sec        if rate > self.peak_tok_per_sec:
            self.peak_tok_per_sec = rate        return rate
    def sample_sparkline(self) -> float:
        rate = self.current_tok_per_sec()        self.tok_history.append(rate)
        return rate
    def upsert_call(self, record: CallRecord) -> CallRecord:        is_new = record.id not in self.calls
        if is_new:            self.total_calls += 1
            if len(self.order) >= self.max_calls:                evicted = self.order.popleft()
                self.calls.pop(evicted, None)            self.order.append(record.id)
        previous = self.calls.get(record.id)        prev_cost = previous.cost_usd if previous else 0.0
        prev_in = previous.usage.input_tokens if previous else 0        prev_out = previous.usage.output_tokens if previous else 0
        prev_status = previous.status if previous else None
        if record.model and record.model != "unknown":            self.active_model = record.effective_model
        record.cost_usd = estimate_cost_usd(record.effective_model, record.usage, self.prices)
        self.total_cost_usd += record.cost_usd - prev_cost        self.total_input_tokens += record.usage.input_tokens - prev_in
        self.total_output_tokens += record.usage.output_tokens - prev_out        if record.status == RequestStatus.BLOCKED and prev_status != RequestStatus.BLOCKED:
            self.blocked_calls += 1        if record.tokens_per_sec > self.peak_tok_per_sec:
            self.peak_tok_per_sec = record.tokens_per_sec
        self.calls[record.id] = record        return record
    def recent_calls(self, limit: int = 100) -> list[CallRecord]:
        ids = list(self.order)[-limit:]        ids.reverse()
        return [self.calls[cid] for cid in ids if cid in self.calls]
    def clear(self) -> None:        self.calls.clear()
        self.order.clear()        self.total_cost_usd = 0.0
        self.total_input_tokens = 0        self.total_output_tokens = 0
        self.total_calls = 0        self.blocked_calls = 0
        self.active_model = "-"        self.peak_tok_per_sec = 0.0
        self._token_samples.clear()        self.tok_history.clear()
        self.tok_history.extend([0.0] * 40)
    def _prune_samples(self, now: float, window_sec: float = 5.0) -> None:        cutoff = now - window_sec
        while self._token_samples and self._token_samples[0][0] < cutoff:            self._token_samples.popleft()


















































