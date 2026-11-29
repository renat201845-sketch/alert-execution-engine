# alert-execution-engine

Модульный движок мониторинга метрик, оценки правил с окном усреднения, анти-дребезгом (`confirmations`), кулдауном (`cooldown_sec`), повторными попытками доставки (`retries`) и SQLite-журналом состояний на стандартной библиотеке Python.

## Архитектура

- `models.py` — структуры данных (`Observation`, `Rule`, `AlertEvent`).
- `storage.py` — SQLite-хранилище наблюдений, состояний правил (`streak`, `is_active`, `last_alert_at`) и журнала доставки.
- `engine.py` — вычисление правил по скользящему окну, защита от ложных срабатываний и дедупликация событий.
- `dispatcher.py` — доставка алертов с ретраями и записью статуса (`sent` / `failed`) в БД.
- `cli.py` — консольный интерфейс для прогона потока событий и просмотра истории алертов.
- `tests/test_engine.py` — модульные тесты логики движка и ретраев.

## Запуск

```bash
python cli.py --rules rules.json --events events.json
python cli.py --history
python -m unittest discover -s tests -v
```