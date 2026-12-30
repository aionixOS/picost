from __future__ import annotations
import osimport tomllib
from dataclasses import dataclass, fieldfrom pathlib import Path
from typing import Any
def default_config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")    if xdg:
        return Path(xdg) / "picostpy"    return Path.home() / ".config" / "picostpy"

def default_data_dir() -> Path:    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:        return Path(xdg) / "picostpy"
    return Path.home() / ".local" / "share" / "picostpy"
def default_config_path() -> Path:
    return default_config_dir() / "config.toml"
@dataclass(slots=True)
class ProxyConfig:    host: str = "127.0.0.1"
    port: int = 8787    timeout_sec: float = 120.0
    shadow_mode: bool = False    openai_upstream: str = "https://api.openai.com"
    anthropic_upstream: str = "https://api.anthropic.com"    gemini_upstream: str = "https://generativelanguage.googleapis.com"
    ollama_upstream: str = "http://127.0.0.1:11434"    openrouter_upstream: str = "https://openrouter.ai/api"
    groq_upstream: str = "https://api.groq.com/openai"
@dataclass(slots=True)
class BudgetConfig:    max_spend_usd: float | None = None
    max_tpm: int | None = None    max_loops: int = 3
    warn_ratio: float = 0.8    throttle_delay_ms: int = 750
    hard_stop: bool = False    bloat_multiplier: float = 2.5
    bloat_min_tokens: int = 4000
@dataclass(slots=True)
class RoutingConfig:    downgrade_enabled: bool = True
    downgrade_ratio: float = 0.8    fallback_models: dict[str, str] = field(
        default_factory=lambda: {            "gpt-4o": "gpt-4o-mini",
            "gpt-4.1": "gpt-4.1-mini",            "claude-3-5-sonnet-20241022": "claude-3-5-haiku-20241022",
            "claude-sonnet-4-20250514": "claude-3-5-haiku-20241022",            "claude-opus-4-20250514": "claude-sonnet-4-20250514",
            "gemini-2.5-pro": "gemini-2.5-flash",        }
    )    local_fallback_model: str = ""

@dataclass(slots=True)class AlertConfig:
    desktop_notifications: bool = False    webhook_url: str = ""
    webhook_min_severity: str = "warning"    sound_on_loop: bool = False

@dataclass(slots=True)class LocalPowerConfig:
    gpu_watts: float = 250.0    electricity_kwh_usd: float = 0.16
    tokens_per_sec_estimate: float = 45.0    enabled: bool = True

@dataclass(slots=True)class AppConfig:
    proxy: ProxyConfig = field(default_factory=ProxyConfig)    budget: BudgetConfig = field(default_factory=BudgetConfig)
    routing: RoutingConfig = field(default_factory=RoutingConfig)    alerts: AlertConfig = field(default_factory=AlertConfig)
    local_power: LocalPowerConfig = field(default_factory=LocalPowerConfig)    db_path: Path = field(default_factory=lambda: default_data_dir() / "sessions.db")
    log_dir: Path = field(default_factory=lambda: default_data_dir() / "logs")    custom_prices: dict[str, dict[str, Any]] = field(default_factory=dict)
    theme: str = "htop"    max_history_rows: int = 500

def _merge_dataclass(instance: Any, data: dict[str, Any]) -> None:    for key, value in data.items():
        if hasattr(instance, key):            setattr(instance, key, value)

def _apply_env_overrides(config: AppConfig) -> None:    if host := os.environ.get("PICOST_HOST"):
        config.proxy.host = host    if port := os.environ.get("PICOST_PORT"):
        config.proxy.port = int(port)    if max_spend := os.environ.get("PICOST_MAX_SPEND"):
        config.budget.max_spend_usd = float(max_spend)    if max_tpm := os.environ.get("PICOST_MAX_TPM"):
        config.budget.max_tpm = int(max_tpm)    if max_loops := os.environ.get("PICOST_MAX_LOOPS"):
        config.budget.max_loops = int(max_loops)    if webhook := os.environ.get("PICOST_WEBHOOK_URL"):
        config.alerts.webhook_url = webhook    if shadow := os.environ.get("PICOST_SHADOW_MODE"):
        config.proxy.shadow_mode = shadow.lower() in {"1", "true", "yes", "on"}    if db_path := os.environ.get("PICOST_DB_PATH"):
        config.db_path = Path(db_path).expanduser()    if theme := os.environ.get("PICOST_THEME"):
        config.theme = theme
def load_config(path: str | Path | None = None) -> AppConfig:
    config = AppConfig()    target = Path(path).expanduser() if path else default_config_path()
    if not target.exists():        local_candidate = Path.cwd() / "picostpy.toml"
        if local_candidate.exists():            target = local_candidate
    if target.exists():        raw = tomllib.loads(target.read_text(encoding="utf-8"))
        if isinstance(raw.get("proxy"), dict):            _merge_dataclass(config.proxy, raw["proxy"])
        if isinstance(raw.get("budget"), dict):            _merge_dataclass(config.budget, raw["budget"])
        if isinstance(raw.get("routing"), dict):            routing_data = dict(raw["routing"])
            if isinstance(routing_data.get("fallback_models"), dict):                merged = dict(config.routing.fallback_models)
                merged.update(routing_data.pop("fallback_models"))                config.routing.fallback_models = merged
            _merge_dataclass(config.routing, routing_data)        if isinstance(raw.get("alerts"), dict):
            _merge_dataclass(config.alerts, raw["alerts"])        if isinstance(raw.get("local_power"), dict):
            _merge_dataclass(config.local_power, raw["local_power"])        if isinstance(raw.get("prices"), dict):
            config.custom_prices = dict(raw["prices"])        if "db_path" in raw:
            config.db_path = Path(str(raw["db_path"])).expanduser()        if "log_dir" in raw:
            config.log_dir = Path(str(raw["log_dir"])).expanduser()        if "theme" in raw:
            config.theme = str(raw["theme"])        if "max_history_rows" in raw:
            config.max_history_rows = int(raw["max_history_rows"])    _apply_env_overrides(config)
    return config

















































































