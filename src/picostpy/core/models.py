from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid4().hex[:12]


class Provider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    OLLAMA = "ollama"
    OPENROUTER = "openrouter"
    GROQ = "groq"
    CUSTOM = "custom"


class RequestStatus(str, Enum):
    PENDING = "pending"
    STREAMING = "streaming"
    COMPLETED = "completed"
    THROTTLED = "throttled"
    BLOCKED = "blocked"
    REROUTED = "rerouted"
    ERROR = "error"
    SHADOW = "shadow"


class RoutingAction(str, Enum):
    ALLOW = "allow"
    WARN = "warn"
    THROTTLE = "throttle"
    REROUTE = "reroute"
    BLOCK = "block"


class AlertSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass(slots=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0
    cache_creation_tokens: int = 0
    reasoning_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens + self.reasoning_tokens

    @property
    def uncached_input_tokens(self) -> int:
        return max(0, self.input_tokens - self.cached_input_tokens)


@dataclass(slots=True)
class ModelPrice:
    model: str
    provider: Provider
    input_per_1m: float
    output_per_1m: float
    cached_input_per_1m: float = 0.0
    cache_write_per_1m: float = 0.0
    context_window: int = 128000
    is_local: bool = False


@dataclass(slots=True)
class ToolCallRecord:
    name: str
    arguments_hash: str
    arguments_preview: str = ""


@dataclass(slots=True)
class CallRecord:
    id: str = field(default_factory=new_id)
    session_id: str = ""
    timestamp: datetime = field(default_factory=utc_now)
    provider: Provider = Provider.OPENAI
    endpoint: str = ""
    method: str = "POST"
    model: str = ""
    routed_model: str = ""
    api_key_label: str = "default"
    status: RequestStatus = RequestStatus.PENDING
    status_code: int = 0
    streaming: bool = False
    usage: TokenUsage = field(default_factory=TokenUsage)
    cost_usd: float = 0.0
    cache_savings_usd: float = 0.0
    missed_cache_usd: float = 0.0
    ttft_ms: float = 0.0
    latency_ms: float = 0.0
    tokens_per_sec: float = 0.0
    prompt_hash: str = ""
    prompt_preview: str = ""
    response_preview: str = ""
    headers: dict[str, str] = field(default_factory=dict)
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    bloat_ratio: float = 1.0
    is_bloat_spike: bool = False
    is_loop_hit: bool = False
    routing_action: RoutingAction = RoutingAction.ALLOW
    error_message: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def effective_model(self) -> str:
        return self.routed_model or self.model


@dataclass(slots=True)
class LoopAlert:
    id: str = field(default_factory=new_id)
    timestamp: datetime = field(default_factory=utc_now)
    kind: str = "prompt_repeat"
    severity: AlertSeverity = AlertSeverity.WARNING
    message: str = ""
    fingerprint: str = ""
    repeat_count: int = 1
    api_key_label: str = "default"
    model: str = ""
    estimated_burn_usd: float = 0.0
    action_taken: RoutingAction = RoutingAction.WARN


@dataclass(slots=True)
class BudgetState:
    max_spend_usd: float | None = None
    max_tpm: int | None = None
    max_loops: int | None = None
    warn_ratio: float = 0.8
    spent_usd: float = 0.0
    current_tpm: int = 0
    loop_count: int = 0
    paused: bool = False
    killed_keys: set[str] = field(default_factory=set)

    @property
    def spend_ratio(self) -> float:
        if not self.max_spend_usd or self.max_spend_usd <= 0:
            return 0.0
        return self.spent_usd / self.max_spend_usd


@dataclass(slots=True)
class WhatIfEstimate:
    model: str
    provider: Provider
    estimated_cost_usd: float
    delta_usd: float
    savings_pct: float


@dataclass(slots=True)
class SessionSummary:
    session_id: str
    started_at: datetime = field(default_factory=utc_now)
    ended_at: datetime | None = None
    command: str = ""
    total_calls: int = 0
    completed_calls: int = 0
    blocked_calls: int = 0
    rerouted_calls: int = 0
    error_calls: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cached_tokens: int = 0
    total_cost_usd: float = 0.0
    total_cache_savings_usd: float = 0.0
    peak_tokens_per_sec: float = 0.0
    loops_detected: int = 0
    loops_killed: int = 0
    top_model: str = ""
    model_breakdown: dict[str, float] = field(default_factory=dict)
