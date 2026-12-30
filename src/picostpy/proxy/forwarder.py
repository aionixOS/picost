from __future__ import annotations
import jsonfrom typing import Any
from picostpy.core.config import ProxyConfig
from picostpy.core.models import Provider, TokenUsage
HOP_BY_HOP_HEADERS = frozenset(    {
        "host",        "content-length",
        "connection",        "keep-alive",
        "transfer-encoding",        "proxy-authenticate",
        "proxy-authorization",        "te",
        "trailers",        "upgrade",
        "accept-encoding",    }
)
def detect_provider(path: str, headers: dict[str, str]) -> Provider:
    lower_path = path.lower()    if "x-api-key" in {k.lower() for k in headers} or "/v1/messages" in lower_path:
        return Provider.ANTHROPIC    if "generativelanguage" in lower_path or ":generatecontent" in lower_path or ":streamgeneratecontent" in lower_path:
        return Provider.GEMINI    if "/api/chat" in lower_path or "/api/generate" in lower_path:
        return Provider.OLLAMA    return Provider.OPENAI

def build_upstream_url(config: ProxyConfig, provider: Provider, path: str, query: str) -> str:    if provider == Provider.ANTHROPIC:
        base = config.anthropic_upstream    elif provider == Provider.GEMINI:
        base = config.gemini_upstream    elif provider == Provider.OLLAMA:
        base = config.ollama_upstream    elif provider == Provider.OPENROUTER:
        base = config.openrouter_upstream    elif provider == Provider.GROQ:
        base = config.groq_upstream    else:
        base = config.openai_upstream    clean_base = base.rstrip("/")
    clean_path = path.lstrip("/")    url = f"{clean_base}/{clean_path}" if clean_path else clean_base
    if query:        return f"{url}?{query}"
    return url
def filter_request_headers(headers: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() not in HOP_BY_HOP_HEADERS}
def extract_api_key_label(headers: dict[str, str]) -> str:
    lower_map = {k.lower(): v for k, v in headers.items()}    raw = ""
    auth = lower_map.get("authorization", "")    if auth.lower().startswith("bearer "):
        raw = auth[7:].strip()    elif auth:
        raw = auth.strip()    elif "x-api-key" in lower_map:
        raw = lower_map["x-api-key"].strip()    elif "x-goog-api-key" in lower_map:
        raw = lower_map["x-goog-api-key"].strip()    if not raw:
        return "no-key"    if len(raw) <= 8:
        return f"***{raw[-3:]}"    return f"{raw[:4]}...{raw[-4:]}"

def parse_request_meta(body: bytes) -> tuple[str, bool]:    if not body:
        return "unknown", False    try:
        payload = json.loads(body.decode("utf-8", errors="ignore"))    except json.JSONDecodeError:
        return "unknown", False    if not isinstance(payload, dict):
        return "unknown", False    model = str(payload.get("model") or "unknown")
    streaming = bool(payload.get("stream", False))    return model, streaming

def extract_usage_from_json(payload: dict[str, Any], provider: Provider) -> TokenUsage:    usage = payload.get("usage")
    if isinstance(usage, dict):        if provider == Provider.ANTHROPIC:
            cached = int(usage.get("cache_read_input_tokens") or 0)            cache_create = int(usage.get("cache_creation_input_tokens") or 0)
            base_in = int(usage.get("input_tokens") or 0)            out = int(usage.get("output_tokens") or 0)
            return TokenUsage(                input_tokens=base_in + cached,
                output_tokens=out,                cached_input_tokens=cached,
                cache_creation_tokens=cache_create,            )
        prompt_details = usage.get("prompt_tokens_details") or {}        comp_details = usage.get("completion_tokens_details") or {}
        return TokenUsage(            input_tokens=int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or usage.get("output_tokens") or 0),            cached_input_tokens=int(prompt_details.get("cached_tokens") or 0),
            reasoning_tokens=int(comp_details.get("reasoning_tokens") or 0),        )
    meta = payload.get("usageMetadata")    if isinstance(meta, dict):
        return TokenUsage(            input_tokens=int(meta.get("promptTokenCount") or 0),
            output_tokens=int(meta.get("candidatesTokenCount") or 0),            cached_input_tokens=int(meta.get("cachedContentTokenCount") or 0),
            reasoning_tokens=int(meta.get("thoughtsTokenCount") or 0),        )
    return TokenUsage()






























































