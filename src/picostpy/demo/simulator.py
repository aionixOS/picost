from __future__ import annotations

import asyncio
import random

from picostpy.core.events import WatchdogEvent
from picostpy.core.models import CallRecord, Provider, RequestStatus, TokenUsage
from picostpy.proxy.server import ProxyServer

DEMO_ROUTES: list[tuple[Provider, str, str, str]] = [
    (Provider.OPENAI, "gpt-4o", "/v1/chat/completions", "sk-p...9a2f"),
    (Provider.OPENAI, "gpt-4o-mini", "/v1/chat/completions", "sk-p...9a2f"),
    (Provider.OPENAI, "gpt-4.1", "/v1/responses", "sk-p...3f8e"),
    (Provider.ANTHROPIC, "claude-sonnet-4-20250514", "/v1/messages", "sk-a...4c11"),
    (Provider.ANTHROPIC, "claude-3-5-haiku-20241022", "/v1/messages", "sk-a...4c11"),
    (Provider.GEMINI, "gemini-2.5-flash", "/v1beta/models/gemini-2.5-flash:generateContent", "AIza...7d02"),
    (Provider.GEMINI, "gemini-2.5-pro", "/v1beta/models/gemini-2.5-pro:streamGenerateContent", "AIza...7d02"),
    (Provider.OLLAMA, "llama3.2", "/api/chat", "local"),
]


class DemoSimulator:
    def __init__(self, proxy: ProxyServer, interval_sec: float = 0.9) -> None:
        self.proxy = proxy
        self.interval_sec = max(0.2, interval_sec)
        self._stop_event = asyncio.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def _emit_record(self, record: CallRecord) -> None:
        self.proxy.tracker.upsert_call(record)
        self.proxy.bus.emit(WatchdogEvent(kind="call", record=record))

    async def simulate_one(self) -> CallRecord:
        provider, model, endpoint, key_label = random.choice(DEMO_ROUTES)
        streaming = random.random() < 0.7
        record = CallRecord(
            provider=provider,
            endpoint=endpoint,
            method="POST",
            model=model,
            api_key_label=key_label,
            streaming=streaming,
            status=RequestStatus.PENDING,
        )

        if self.proxy.paused:
            record.status = RequestStatus.THROTTLED
            record.status_code = 503
            record.latency_ms = 5.0
            self._emit_record(record)
            return record

        if self.proxy.is_key_killed(key_label):
            record.status = RequestStatus.BLOCKED
            record.status_code = 429
            record.latency_ms = 3.0
            self._emit_record(record)
            return record

        in_tokens = random.randint(250, 4200)
        cached_tokens = int(in_tokens * random.choice([0.0, 0.0, 0.35, 0.6]))
        target_out = random.randint(80, 950)
        record.usage = TokenUsage(
            input_tokens=in_tokens,
            output_tokens=0,
            cached_input_tokens=cached_tokens,
        )
        record.status = RequestStatus.STREAMING if streaming else RequestStatus.PENDING
        self._emit_record(record)

        steps = 4 if streaming else 1
        total_ms = random.uniform(350.0, 1450.0)
        step_sleep = (total_ms / 1000.0) / steps
        produced = 0

        for step in range(steps):
            if self._stop_event.is_set():
                break
            if self.proxy.is_key_killed(key_label):
                record.status = RequestStatus.BLOCKED
                record.status_code = 429
                self._emit_record(record)
                return record
            if self.proxy.paused:
                record.status = RequestStatus.THROTTLED
                record.status_code = 503
                self._emit_record(record)
                return record

            await asyncio.sleep(step_sleep)
            delta = (target_out - produced) if step == steps - 1 else max(1, target_out // steps)
            produced += delta
            record.usage.output_tokens = produced
            self.proxy.tracker.record_tokens_delta(delta)
            elapsed_s = max(0.05, (step + 1) * step_sleep)
            record.tokens_per_sec = produced / elapsed_s
            self._emit_record(record)

        record.latency_ms = total_ms
        record.ttft_ms = total_ms * 0.22 if streaming else total_ms
        if random.random() < 0.06:
            record.status = RequestStatus.ERROR
            record.status_code = 500
        else:
            record.status = RequestStatus.COMPLETED
            record.status_code = 200
        self._emit_record(record)
        return record

    async def run(self, max_calls: int | None = None) -> None:
        count = 0
        while not self._stop_event.is_set():
            if max_calls is not None and count >= max_calls:
                break
            count += 1
            await self.simulate_one()
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=random.uniform(self.interval_sec * 0.6, self.interval_sec * 1.4),
                )
            except asyncio.TimeoutError:
                pass
