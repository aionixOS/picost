from __future__ import annotations
from dataclasses import dataclass, fieldfrom datetime import datetime, timezone
from enum import Enumfrom typing import Any
from uuid import uuid4
def utc_now() -> datetime:
    return datetime.now(timezone.utc)
def new_id() -> str:
    return uuid4().hex[:12]
class Provider(str, Enum):
    OPENAI = "openai"    ANTHROPIC = "anthropic"
    GEMINI = "gemin









