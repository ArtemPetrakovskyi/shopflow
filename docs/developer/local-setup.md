---
title: Локальне середовище
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [developer, ops]
---

# Локальне середовище

Розгортання на серверах і в CI описує [[isd|ISD]]; тут — робоче місце розробника.

## Вимоги

| Що | Версія | Навіщо |
|---|---|---|
| Python | 3.9+ (перевірено 3.11–3.13) | код ShopFlow і ooaudit — лише стандартна бібліотека |
| Git | 2.30+ | історія потрібна для метрик актуальності документації |
| PyCharm | будь-яка | готові конфігурації запуску в `.run/` |
| Node.js | 18+ (необов'язково) | лінтери документації: markdownlint-cli2, Spectral |

## Запуск системи

```powershell
python main.py                     # сервер :9000 + скан + звіт + сторінка Hotspots
python main.py --port 9100         # якщо порт 9000 зайнятий (або змінна OOAUDIT_PORT)
python metric_server.py            # лише сервер метрик
```

Конфігурації PyCharm (`.run/`): «1. Lab8 - full audit (main.py)», «2. Metric server (localhost-9000)»,
«3. sonar-scanner», «4. Fetch metrics via Web API», «5. Unit tests», «6. ShopFlow demo»,
«7. Documentation audit». Змінні середовища (`OOAUDIT_PORT`, `OOAUDIT_DATA_DIR`, `OOAUDIT_ACCESS_LOG`, `OOAUDIT_CORS_ORIGINS`, `SONAR_HOST_URL`, `SONAR_TOKEN`)
описано в [ISD §3](../architecture/isd.md). Експлуатаційні змінні `tools/ops.py` (`OOAUDIT_BACKUP_DIR`,
`OOAUDIT_BACKUP_KEY`, `OOAUDIT_PROBE_LOG`) і команди проб, резервних копій та restore drill — у розділі
[Експлуатація](../ops/index.md).

## Тести

| Перевірка | Команда | Умова успіху |
|---|---|---|
| Unit-тести | `python -m unittest discover -s tests -t .` | 0 failures / errors |
| Quality Gate ООП-дизайну | `python main.py --no-serve --no-browser --strict` | `Quality Gate: PASSED` |
| Паспорт проти коду | `python tools/doc_audit.py` | `DOCUMENTATION GATE: PASS` |
| Контракт API | `spectral lint docs/api/openapi.yaml` | 0 errors |

## Сайт документації локально

```powershell
pip install -r requirements-docs.txt
mkdocs serve                        # http://127.0.0.1:8000, перезбирається при збереженні
mkdocs build --strict               # як у CI: будь-яке попередження = Exit Code 1
```

> **Git 2.43 (Ubuntu 24.04):** якщо `mkdocs build --strict` падає з «has no git logs», задайте
> `GIT_REVISION_STRICT=false` — дати сторінок візьмуться з часу збірки (у CI git новіший, змінна не потрібна).

Репозиторій можна відкрити як **Obsidian Vault** (`File → Open folder as vault`): налаштування графа
(`.obsidian/graph.json`) розфарбовують архітектуру, API, DevOps і документи розробника; вікі-посилання Obsidian (у подвійних квадратних дужках)
перетворюються на звичайні посилання плагіном `roamlinks` під час збірки сайту.
