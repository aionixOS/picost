from __future__ import annotations

import json
from dataclasses import dataclass, field

from picostpy.core.models import Provider, TokenUsage


def estimate_tokens_from_text(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 4)


@dataclass(slots=True)
class SseAccumulator:
    provider: Provider
    usage: TokenUsage = field(default_factory=TokenUsage)
    has_provider_usage: bool = False
    model: str = ""
    _buffer: str = ""
    _output_chars: int = 0

    def feed(self, chunk: bytes) -> int:
        self._buffer += chunk.decode("utf-8", errors="ignore")
        added_chars = 0
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            line = line.strip()
            if not line.startswith("data:"):
                continue
            raw = line[5:].strip()
            if not raw or raw == "[DONE]":
                continue
            added_chars += self._process_json_line(raw)
        return added_chars

    def finalize(self) -> TokenUsage:
        if self._buffer.strip():
            self.feed(b"\n")
        if not self.has_provider_usage and self._output_chars > 0:
            self.usage.output_tokens = max(self.usage.output_tokens, self._output_chars // 4 or 1)
        return self.usage

    def _process_json_line(self, raw: str) -> int:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return 0
        if not isinstance(payload, dict):
            return 0
        if payload.get("model") and not self.model:
            self.model = str(payload["model"])
        if self.provider == Provider.ANTHROPIC:
            return self._process_anthropic(payload)
        return self._process_openai(payload)

    def _process_openai(self, payload: dict) -> int:
        added = 0
        usage = payload.get("usage")
        if isinstance(usage, dict):
            self.has_provider_usage = True
            details = usage.get("prompt_tokens_details") or {}
            comp_details = usage.get("completion_tokens_details") or {}
            self.usage.input_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or self.usage.input_tokens)
            self.usage.output_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or self.usage.output_tokens)
            self.usage.cached_input_tokens = int(details.get("cached_tokens") or self.usage.cached_input_tokens)
            self.usage.reasoning_tokens = int(comp_details.get("reasoning_tokens") or self.usage.reasoning_tokens)
        choices = payload.get("choices")
        if isinstance(choices, list):
            for choice in choices:
                if not isinstance(choice, dict):
                    continue
                delta = choice.get("delta") or {}
                if isinstance(delta, dict):
                    content = delta.get("content")
                    if isinstance(content, str):
                        added += len(content)
                        self._output_chars += len(content)
        return added

    def _process_anthropic(self, payload: dict) -> int:
        added = 0
        event_type = payload.get("type")
        if event_type == "message_start":
            message = payload.get("message") or {}
            if message.get("model") and not self.model:
                self.model = str(message["model"])
            usage = message.get("usage")
            if isinstance(usage, dict):
                self.has_provider_usage = True
                cached = int(usage.get("cache_read_input_tokens") or 0)
                self.usage.input_tokens = int(usage.get("input_tokens") or 0) + cached
                self.usage.cached_input_tokens = cached
                self.usage.cache_creation_tokens = int(usage.get("cache_creation_input_tokens") or 0)
        elif event_type == "content_block_delta":
            delta = payload.get("delta") or {}
            if isinstance(delta, dict):
                text = delta.get("text")
                if isinstance(text, str):
                    added += len(text)
                    self._output_chars += len(text)
        elif event_type == "message_delta":
            usage = payload.get("usage")
            if isinstance(usage, dict):
                self.has_provider_usage = True
                self.usage.output_tokens = int(usage.get("output_tokens") or self.usage.output_tokens)
        return added
