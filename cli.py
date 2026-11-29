import argparse
import json
import sys
from pathlib import Path

from dispatcher import AlertDispatcher
from engine import AlertEngine
from models import Observation, Rule
from storage import EngineStorage

def load_rules(path: Path) -> list[Rule]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Rule(**item) for item in raw]

def load_observations(path: Path) -> list[Observation]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Observation(**item) for item in raw]

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="alert-execution-engine",
        description="Движок оценки правил, анти-дребезга и доставки алертов",
    )
    parser.add_argument("--db", default="engine.db", help="Путь к SQLite базе")
    parser.add_argument("--rules", default=None, help="Путь к JSON файлу с правилами")
    parser.add_argument("--events", default=None, help="Путь к JSON файлу с наблюдениями")
    parser.add_argument("--history", action="store_true", help="Показать историю сработавших алертов")
    return parser

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    storage = EngineStorage(args.db)

    if args.history:
        rows = storage.list_alerts(limit=20)
        for r in rows:
            print(f"[{r['delivery_status']}] {r['message']} (attempts={r['attempts']})")
        return 0

    if not args.rules or not args.events:
        print("Укажите --rules и --events или флаг --history", file=sys.stderr)
        return 1

    try:
        rules = load_rules(Path(args.rules))
        observations = load_observations(Path(args.events))
    except (FileNotFoundError, json.JSONDecodeError, TypeError, KeyError) as exc:
        print(f"Ошибка загрузки входных данных: {exc}", file=sys.stderr)
        return 1

    engine = AlertEngine(storage)
    dispatcher = AlertDispatcher(storage)
    emitted_total = []
    for obs in observations:
        emitted_total.extend(engine.ingest(obs, rules))
    stats = dispatcher.dispatch(emitted_total)
    print(f"Обработано замеров: {len(observations)} | Алертов отправлено: {stats['sent']} | Ошибок: {stats['failed']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())