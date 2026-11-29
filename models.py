from dataclasses import dataclass, field
from typing import Any

@dataclass(frozen=True)
class Observation:
    source: str
    metric: str
    value: float
    timestamp: float
    meta: dict[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class Rule:
    rule_id: str
    source: str
    metric: str
    operator: str
    threshold: float
    window_size: int = 1
    confirmations: int = 1
    cooldown_sec: float = 60.0
    severity: str = "warning"
    action: str = "console"

@dataclass
class AlertEvent:
    event_id: str
    rule_id: str
    source: str
    metric: str
    severity: str
    value: float
    threshold: float
    triggered_at: float
    message: str