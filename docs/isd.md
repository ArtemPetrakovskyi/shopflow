# Infrastructure System Design (ISD) — ShopFlow + ooaudit

| Поле | Значення |
|---|---|
| Версія | 1.0 |
| Власник | Artem Petrakovskyi (Documentation Governance Manager) |
| Статус | Active |
| Звірено з кодом | 2026-11-23 (коміт `4b2147b`) |
| Регламент | [maintenance.md](maintenance.md) |
| Аудиторія | DevOps, розробники, QA |
| Пов'язані документи | [SDD — внутрішня будова](sdd.md) · [ADR-0001](architecture/adr/0001-local-sonarqube-compatible-metric-server.md) · [README](../README.md) |

ISD відповідає на питання **«де і як система працює»**: топологія, середовища, конфігурація, порядок запуску,
CI/CD, моніторинг, резервне копіювання. Внутрішня будова (компоненти, дані, API) — у [SDD](sdd.md).

## 1. Топологія

Система не потребує Docker, бази даних-сервера чи `pip install`: усі процеси — Python 3.9+ зі стандартною бібліотекою.

```mermaid
flowchart LR
  subgraph WS["Робоча станція: Windows 11 + PyCharm (dev / demo)"]
    M["main.py<br/>pipeline runner"] -->|HTTP 127.0.0.1:9000| S["Metric server<br/>ooaudit.server"]
    SC["Scanner<br/>sonar_scanner.py"] -->|POST /api/ce/submit| S
    C["REST client<br/>fetch_metrics.py"] -->|GET /api/measures/*| S
    S --> D[(".metric-server/<br/>JSON store")]
    B["Браузер"] -->|/dashboard| S
  end
  subgraph CI["GitHub Actions: ubuntu-latest (test)"]
    J["job quality:<br/>tests → OO gate → doc gate"]
  end
  G[("GitHub remote<br/>код + docs + reports/analyses")]
  WS -- git push --> G
  G -- push / pull_request --> CI
```

## 2. Середовища

| Середовище | Де | Python | Адреса сервера | Дані | Токен API |
|---|---|---|---|---|---|
| **dev** | Windows 11, PyCharm (`.run/`-конфігурації) | 3.9+ (перевірено 3.12, 3.13) | `http://localhost:9000` (`--port` якщо зайнятий) | `.metric-server/` (у `.gitignore`) | локальний демо-токен з `sonar-project.properties` |
| **test** | GitHub Actions, `ubuntu-latest`, ефемерний runner | 3.12 | `http://localhost:9000` всередині runner'а | створюються з `reports/analyses` і зникають після job | `SONAR_TOKEN` з GitHub Secrets (або демо-токен) |
| **prod** (демо-стенд) | робоча станція захисту / приймання, реліз-тег `v*` | 3.9+ | `http://localhost:9000` | `.metric-server/` + архів у git | `SONAR_TOKEN`, заданий на стенді |

Публічного продакшн-сервера немає: сервер слухає лише `127.0.0.1`. Демо-токен у `sonar-project.properties`
призначений тільки для локального сервера без реальних даних. Для будь-якого розгортання поза localhost обов'язково
задається власний `SONAR_TOKEN`.

## 3. Конфігурація

### 3.1 Змінні середовища (значення секретів у документації не зберігаються)

| Змінна | Хто читає | Типове значення | dev | test (CI) | prod |
|---|---|---|---|---|---|
| `SONAR_HOST_URL` | `ooaudit/util.py` → `sonar_scanner.py`, `fetch_metrics.py` | `sonar.host.url` з `sonar-project.properties` | не задається | не задається | не задається |
| `SONAR_TOKEN` (секрет) | `ooaudit/util.py` → усі точки входу; сервер приймає саме цей токен | `sonar.token` з `sonar-project.properties` | не задається | `${{ secrets.SONAR_TOKEN }}` | задається адміністратором стенда |
| `PYTHONPATH`, `PYTHONIOENCODING` | дочірній процес unittest | виставляє сканер автоматично (`src`, `utf-8`) | — | — | — |

`main.py` завжди працює з власним сервером `http://localhost:<--port>`, тому `SONAR_HOST_URL` на нього не впливає.

### 3.2 Параметри запуску

| Команда | Параметри |
|---|---|
| `python main.py` | `--port 9000`, `--label BASELINE\|FAIL\|PASS`, `--snapshot NAME`, `--no-serve`, `--no-browser`, `--no-tests`, `--strict` |
| `python metric_server.py` | `--host 127.0.0.1`, `--port 9000`, `--data .metric-server` |
| `python sonar_scanner.py` | `-Dsonar.analysis.label=PASS`, `-Dsonar.host.url=…`, `--no-tests` |
| `python fetch_metrics.py` | `--snapshot NAME` |
| `python tools/doc_audit.py` | `--report docs/audit/doc_audit_report.md`, `--today YYYY-MM-DD` |

## 4. Сховища даних

| Сховище | Розташування | Формат | Життєвий цикл |
|---|---|---|---|
| Сховище аналізів сервера | `.metric-server/projects/<projectKey>/*.json` | JSON, один файл на аналіз | runtime, не в git; відтворюється з архіву |
| Архів аналізів | `reports/analyses/*.json` | JSON (`GET /api/ooaudit/analysis`) | у git, append-only; джерело відновлення історії |
| Сирі відповіді Web API | `reports/json/<стан>/*.json`, `reports/json/latest/` | JSON | знімки станів у git; `latest/` — локально |
| Протоколи тестів | `reports/logs/*.log` | text | у git (знімки FAIL/PASS) |
| БД ShopFlow | SQLite `:memory:` (або файл через `build_application(db_path)`) | SQLite | демо-дані створюються при старті |

## 5. Розгортання і відкат

### 5.1 Порядок запуску (startup order)

1. **Сервер метрик**: `main.py` піднімає його у фоновому потоці (або окремо — `python metric_server.py`).
   `AnalysisStore` читає `.metric-server/projects/*`.
2. **Готовність**: `main.py` опитує `GET /api/system/status` до `"status": "UP"` (до 5 с).
3. **Відновлення історії**: якщо `GET /api/project_analyses/search` порожній, **`main.py`** надсилає
   `reports/analyses/*.json` у `POST /api/ooaudit/restore`. Сам сервер історію не відновлює: якщо запустити лише
   `metric_server.py` на чистій машині, дашборд буде порожнім, доки не виконано `main.py`.
4. **Скан**: сканер робить AST-зріз і запускає unittest → `POST /api/ce/submit` → New Code + Quality Gate.
5. **Звіт**: REST-клієнт зберігає сирий JSON у `reports/json/latest/` і друкує таблиці; відкривається дашборд.

Порт зайнятий → `main.py` завершується з підказкою `python main.py --port 9100`.

### 5.2 Розгортання релізу (prod / демо-стенд)

```powershell
git clone <repo> shopflow-lab8; cd shopflow-lab8
git checkout v1.0                    # реліз-тег, створений після зеленого CI на main
python main.py --label PASS          # сервер + історія + скан + дашборд
```

### 5.3 Відкат

* Код і документація: `git revert <sha>` (бажано, історія зберігається) або `git checkout <попередній тег>` на стенді.
* Дані: аналізи append-only, міграцій немає. Зіпсоване сховище → зупинити сервер, видалити `.metric-server/`,
  запустити `python main.py` (історія відновиться з архіву, крок 3).

## 6. CI/CD

Конвеєр як код: `.github/workflows/quality.yml`, job `quality`.

| Стадія | Тригер | Команда | Gate (умова провалу) |
|---|---|---|---|
| Checkout | `push` у `main`, будь-який `pull_request` | `actions/checkout@v4` з `fetch-depth: 0` (потрібна повна історія для git-метрик) | — |
| Unit tests | ↑ | `python -m unittest discover -s tests -t . -v` | хоча б один failure / error |
| OO Quality Gate | ↑ | `python main.py --no-serve --no-browser --strict --label CI` | gate `ERROR` (CBO > 8, LCOM\* > 0.2, DIT > 2, NMO > 0 на New Code або впали тести) → exit 1 |
| Documentation gate | ↑ | `python tools/doc_audit.py` | `DOCUMENTATION GATE: FAIL` → exit 1 |

CD: автоматичного деплою немає. Реліз — анотований тег `v*` на зеленому коміті `main`; розгортання — кроки 5.2.
Рекомендована branch protection: обов'язковий статус `quality` для злиття PR.

## 7. Моніторинг

| Що | Як | Норма |
|---|---|---|
| Доступність сервера | `GET /api/system/status` (без токена) | `{"status": "UP"}` |
| Якість дизайну | `GET /api/qualitygates/project_status?projectKey=shopflow-lab8`, вкладка *Overview* | `OK` |
| Тренд метрик | `GET /api/measures/search_history`, вкладка *Activity* | CBO / LCOM\* не зростають |
| Журнали | stdout сервера (HTTP-лог), лог сканера `HH:MM:SS.mmm INFO …`, протокол unittest в аналізі | без `ERROR` |
| Конвеєр | статус job `quality` у GitHub Actions | зелений |
| Актуальність документації | `python tools/doc_audit.py` (у CI на кожен push) | `PASS` |

## 8. Резервне копіювання, RTO / RPO

| Актив | Резервна копія | Частота | RPO | RTO |
|---|---|---|---|---|
| Код і документація | git remote (GitHub) | кожен `git push` | останній push | ≤ 5 хв (`git clone` + `python main.py`) |
| Історія аналізів | `reports/analyses/*.json` у git (`main.py --snapshot NAME`) | після кожного BASELINE / FAIL / PASS | останній знімок у git (ціль ≤ 1 робочий день) | < 1 хв (автовідновлення, крок 5.1.3; виміряно 0,4 с на 6 аналізів) |
| Runtime-сховище `.metric-server/` | не копіюється (похідні дані) | — | не застосовується | як для історії аналізів |
| БД ShopFlow | не потрібна (`:memory:`, демо-дані) | — | — | миттєво при старті |

Перевірка відновлення: видалити `.metric-server/` → `python main.py --no-serve --no-browser` → у виводі
`Restored 6 archived analyses`, а `GET /api/project_analyses/search` повертає ≥ 6 аналізів.
