import json
import time
import urllib.request
from pathlib import Path
from typing import Callable

from models import AlertEvent
from storage import EngineStorage

class AlertDispatcher:
    def __init__(
        self,
        storage: EngineStorage,
        log_file: Path | str = "alerts.jsonl",
        webhook_url: str | None = None,
        timeout_sec: float = 5.0,
        max_retries: int = 3,
        backoff_sec: float = 0.05,
        sink_fn: Callable[[AlertEvent], None] | None = None,
    ) -> None:
        self.storage = storage
        self.log_file = Path(log_file)
        self.webhook_url = webhook_url
        self.timeout_sec = max(0.5, float(timeout_sec))
        self.max_retries = max(1, int(max_retries))
        self.backoff_sec = max(0.0, float(backoff_sec))
        self.sink_fn = sink_fn or self._default_sink

    def _serialize(self, event: AlertEvent) -> dict[str, object]:
        return {
            "event_id": event.event_id,
            "rule_id": event.rule_id,
            "source": event.source,
            "metric": event.metric,
            "severity": event.severity,
            "value": event.value,
            "threshold": event.threshold,
            "triggered_at": event.triggered_at,
            "message": event.message,
        }

    def _send_webhook(self, payload: dict[str, object]) -> None:
        if not self.webhook_url:
            return
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            self.webhook_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
            if resp.status >= 400:
                raise RuntimeError(f"Webhook returned HTTP {resp.status}")

    def _default_sink(self, event: AlertEvent) -> None:
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        payload = self._serialize(event)
        with self.log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._send_webhook(payload)
        print(f"ALERT -> {event.message}")

    def dispatch(self, events: list[AlertEvent]) -> dict[str, int]:
        stats = {"sent": 0, "failed": 0}
        for event in events:
            delivered = False
            attempts = 0
            for attempt in range(1, self.max_retries + 1):
                attempts = attempt
                try:
                    self.sink_fn(event)
                    delivered = True
                    break
                except Exception:
                    if attempt < self.max_retries and self.backoff_sec > 0:
                        time.sleep(self.backoff_sec)
            status = "sent" if delivered else "failed"
            self.storage.save_delivery(event, status, attempts)
            stats[status] += 1
        return stats