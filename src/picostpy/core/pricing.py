from __future__ import annotations

import json
from importlib import resources
from typing import Any

from picostpy.core.models import ModelPrice, Provider, TokenUsage


def _to_provider(raw: str) -> Provider:
    try:
        return Provider(raw.lower())
    except ValueError:
        return Provider.CUSTOM


def load_prices(custom_prices: dict[str, dict[str, Any]] | None = None) -> dict[str, ModelPrice]:
    data_text = resources.files("picostpy.data").joinpath("prices.json").read_text(encoding="utf-8")
    raw_table: dict[str, dict[str, Any]] = json.loads(data_text)
    if custom_prices:
        raw_table.update(custom_prices)
    prices: dict[str, ModelPrice] = {}
    for model_name, entry in raw_table.items():
        prices[model_name.lower()] = ModelPrice(
            model=model_name,
            provider=_to_provider(str(entry.get("provider", "custom"))),
            input_per_1m=float(entry.get("input_per_1m", 0.0)),
            output_per_1m=float(entry.get("output_per_1m", 0.0)),
            cached_input_per_1m=float(entry.get("cached_input_per_1m", 0.0)),
            cache_write_per_1m=float(entry.get("cache_write_per_1m", 0.0)),
            context_window=int(entry.get("context_window", 128000)),
            is_local=bool(entry.get("is_local", False)),
        )
    return prices


def resolve_price(model: str, prices: dict[str, ModelPrice]) -> ModelPrice | None:
    key = model.lower().strip()
    if key in prices:
        return prices[key]
    for name, price in prices.items():
        if key.startswith(name) or name in key:
            return price
    return None


def estimate_cost_usd(
    model: str,
    usage: TokenUsage,
    prices: dict[str, ModelPrice],
) -> float:
    price = resolve_price(model, prices)
    if price is None or price.is_local:
        return 0.0
    uncached = usage.uncached_input_tokens
    cached = usage.cached_input_tokens
    output = usage.output_tokens + usage.reasoning_tokens
    cost = (
        (uncached / 1_000_000.0) * price.input_per_1m
        + (cached / 1_000_000.0) * (price.cached_input_per_1m or price.input_per_1m)
        + (usage.cache_creation_tokens / 1_000_000.0) * (price.cache_write_per_1m or price.input_per_1m)
        + (output / 1_000_000.0) * price.output_per_1m
    )
    return round(cost, 8)
