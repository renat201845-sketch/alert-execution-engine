import tempfile
import unittest
from pathlib import Path

from dispatcher import AlertDispatcher
from engine import AlertEngine
from models import AlertEvent, Observation, Rule
from storage import EngineStorage

class TestAlertExecutionEngine(unittest.TestCase):
    def test_confirmations_window_and_cooldown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = EngineStorage(Path(tmp) / "test.db")
            engine = AlertEngine(storage)
            rule = Rule(
                rule_id="cpu_high",
                source="web-1",
                metric="cpu",
                operator=">",
                threshold=80.0,
                window_size=2,
                confirmations=2,
                cooldown_sec=60.0,
            )
            # 1-й замер: 90 -> streak=1, алерта ещё нет
            self.assertEqual(len(engine.ingest(Observation("web-1", "cpu", 90.0, 100.0), [rule])), 0)
            # 2-й замер: 90 -> среднее 90 > 80, streak=2 -> срабатывает 1-й алерт
            alerts_2 = engine.ingest(Observation("web-1", "cpu", 90.0, 110.0), [rule])
            self.assertEqual(len(alerts_2), 1)
            # 3-й замер через 10 сек: кулдаун 60 сек ещё не прошёл -> дубля нет
            self.assertEqual(len(engine.ingest(Observation("web-1", "cpu", 95.0, 120.0), [rule])), 0)
            # 4-й замер: значение упало до 50 -> streak сбрасывается
            self.assertEqual(len(engine.ingest(Observation("web-1", "cpu", 50.0, 130.0), [rule])), 0)
            state = storage.get_rule_state("cpu_high")
            self.assertEqual(state["streak"], 0)

    def test_dispatcher_retries_until_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = EngineStorage(Path(tmp) / "retry.db")
            calls = 0
            def flaky_sink(_ev: AlertEvent) -> None:
                nonlocal calls
                calls += 1
                if calls < 3:
                    raise RuntimeError("transient error")
            dispatcher = AlertDispatcher(storage, log_file=Path(tmp) / "a.jsonl", max_retries=3, backoff_sec=0.0, sink_fn=flaky_sink)
            ev = AlertEvent("e1", "r1", "s1", "m1", "critical", 99.0, 80.0, 200.0, "msg")
            stats = dispatcher.dispatch([ev])
            self.assertEqual(stats, {"sent": 1, "failed": 0})
            self.assertEqual(calls, 3)

if __name__ == "__main__":
    unittest.main()