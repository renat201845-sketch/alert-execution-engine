import hashlib
import operator
import statistics
from typing import Callable

from models import AlertEvent, Observation, Rule
from storage import EngineStorage

COMPARATORS: dict[str, Callable[[float, float], bool]] = {
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne,
}

class AlertEngine:
    def __init__(self, storage: EngineStorage) -> None:
        self.storage = storage

    def _make_event_id(self, rule: Rule, bucket: int) -> str:
        raw = f"{rule.rule_id}:{rule.source}:{rule.metric}:{bucket}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def ingest(self, obs: Observation, rules: list[Rule]) -> list[AlertEvent]:
        self.storage.record_observation(obs)
        emitted: list[AlertEvent] = []

        for rule in rules:
            if rule.source != obs.source or rule.metric != obs.metric:
                continue
            cmp_fn = COMPARATORS.get(rule.operator)
            if cmp_fn is None:
                raise ValueError(f"Неподдерживаемый оператор правила: {rule.operator}")

            window_vals = self.storage.recent_values(rule.source, rule.metric, rule.window_size)
            current_val = statistics.fmean(window_vals) if window_vals else obs.value
            matched = cmp_fn(current_val, rule.threshold)

            state = self.storage.get_rule_state(rule.rule_id)
            streak = int(state["streak"])
            is_active = int(state["is_active"])
            last_alert_at = state["last_alert_at"]

            if matched:
                streak += 1
                cooldown_ok = (
                    last_alert_at is None
                    or (obs.timestamp - float(last_alert_at)) >= rule.cooldown_sec
                )
                if streak >= max(1, rule.confirmations) and cooldown_ok:
                    bucket = int(obs.timestamp // max(1.0, rule.cooldown_sec))
                    event_id = self._make_event_id(rule, bucket)
                    if not self.storage.has_event(event_id):
                        event = AlertEvent(
                            event_id=event_id,
                            rule_id=rule.rule_id,
                            source=rule.source,
                            metric=rule.metric,
                            severity=rule.severity,
                            value=round(current_val, 4),
                            threshold=rule.threshold,
                            triggered_at=obs.timestamp,
                            message=f"[{rule.severity.upper()}] {rule.rule_id}: {rule.source}.{rule.metric}={round(current_val, 4)} {rule.operator} {rule.threshold}",
                        )
                        emitted.append(event)
                        is_active = 1
                        last_alert_at = obs.timestamp
            else:
                streak = 0
                is_active = 0

            self.storage.save_rule_state(rule.rule_id, streak, is_active, last_alert_at)

        return emitted