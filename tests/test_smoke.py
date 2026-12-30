from __future__ import annotations

import json

from picostpy.core.config import AppConfig
from picostpy.core.events import EventBus, WatchdogEvent
from picostpy.core.models import CallRecord, Provider, RequestStatus, TokenUsage
from picostpy.core.pricing import estimate_cost_usd, load_prices
from picostpy.core.tracker import LiveTracker
from picostpy.demo.simulator import DemoSimulator
from picostpy.proxy.forwarder import detect_provider, extract_api_key_label, parse_request_meta
from picostpy.proxy.server import ProxyServer
from picostpy.proxy.sse import SseAccumulator


def test_pricing_estimate() -> None:
    prices = load_prices()
    usage = TokenUsage(input_tokens=1000, output_tokens=500)
    cost = estimate_cost_usd("gpt-4o", usage, prices)
    assert cost > 0.0
    local_cost = estimate_cost_usd("llama3.2", usage, prices)
    assert local_cost == 0.0


def test_detect_provider_and_key_masking() -> None:
    assert detect_provider("/v1/messages", {"x-api-key": "sk-ant-1234567890"}) == Provider.ANTHROPIC
    assert detect_provider("/v1/chat/completions", {"authorization": "Bearer sk-1234567890"}) == Provider.OPENAI
    assert detect_provider("/api/chat", {}) == Provider.OLLAMA
    assert extract_api_key_label({"authorization": "Bearer sk-1234567890"}) == "sk-1...7890"
    assert extract_api_key_label({}) == "no-key"


def test_parse_request_meta() -> None:
    body = json.dumps({"model": "gpt-4o-mini", "stream": True}).encode("utf-8")
    model, streaming = parse_request_meta(body)
    assert model == "gpt-4o-mini"
    assert streaming is True


def test_sse_accumulator_openai() -> None:
    acc = SseAccumulator(provider=Provider.OPENAI)
    chunk = (
        b'data: {"model":"gpt-4o-mini","choices":[{"delta":{"content":"hello world"}}]}\n\n'
        b'data: {"usage":{"prompt_tokens":10,"completion_tokens":2}}\n\n'
        b"data: [DONE]\n\n"
    )
    acc.feed(chunk)
    usage = acc.finalize()
    assert acc.model == "gpt-4o-mini"
    assert usage.input_tokens == 10
    assert usage.output_tokens == 2


def test_sse_accumulator_anthropic() -> None:
    acc = SseAccumulator(provider=Provider.ANTHROPIC)
    chunk = (
        b'data: {"type":"message_start","message":{"model":"claude-3-5-haiku-20241022","usage":{"input_tokens":12,"cache_read_input_tokens":4}}}\n\n'
        b'data: {"type":"content_block_delta","delta":{"text":"hi there"}}\n\n'
        b'data: {"type":"message_delta","usage":{"output_tokens":3}}\n\n'
    )
    acc.feed(chunk)
    usage = acc.finalize()
    assert acc.model == "claude-3-5-haiku-20241022"
    assert usage.input_tokens == 16
    assert usage.cached_input_tokens == 4
    assert usage.output_tokens == 3


def test_tracker_and_event_bus() -> None:
    bus = EventBus()
    seen: list[str] = []
    bus.subscribe(lambda ev: seen.append(ev.kind))
    tracker = LiveTracker(load_prices())
    record = CallRecord(
        provider=Provider.OPENAI,
        model="gpt-4o-mini",
        status=RequestStatus.COMPLETED,
        usage=TokenUsage(input_tokens=100, output_tokens=50),
    )
    tracker.upsert_call(record)
    bus.emit(WatchdogEvent(kind="call", record=record))
    assert tracker.total_calls == 1
    assert tracker.total_cost_usd > 0.0
    assert tracker.active_model == "gpt-4o-mini"
    assert seen == ["call"]


def test_proxy_kill_switch_and_pause() -> None:
    config = AppConfig()
    proxy = ProxyServer(config=config)
    assert proxy.toggle_pause() is True
    assert proxy.toggle_pause() is False
    proxy.kill_key("sk-test")
    assert proxy.is_key_killed("sk-test") is True
    proxy.unkill_key("sk-test")
    assert proxy.is_key_killed("sk-test") is False


async def test_demo_simulator_respects_kill_switch() -> None:
    proxy = ProxyServer(config=AppConfig())
    sim = DemoSimulator(proxy=proxy, interval_sec=0.2)
    proxy.kill_key("*")
    record = await sim.simulate_one()
    assert record.status == RequestStatus.BLOCKED
    assert proxy.tracker.blocked_calls == 1

