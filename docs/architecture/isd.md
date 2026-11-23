---
title: ISD — Infrastructure System Design
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [ops, architecture]
---

# Infrastructure System Design (ISD) — ShopFlow + ooaudit

Пов'язані документи: [[sdd|SDD]] · [[0001-local-sonarqube-compatible-metric-server|ADR-0001]] · [[0005-mkdocs-material-github-pages|ADR-0005]] · [[local-setup|Локальне середовище]] · [[handover|Handover Package]].

| Поле | Значення |
|---|---|
| Версія | 1.3 (конвеєр документації, сайт на GitHub Pages) |
| Власник | Artem Petrakovskyi (Documentation Governance Manager) |
| Статус | Active |
| Звірено з кодом | 2026-11-23 (ЛР11: конвеєр документації docs.yml, GitHub Pages) |
| Регламент | [Супровід документації](../developer/documentation-maintenance.md) · review_date у front matter |
| Аудиторія | DevOps, розробники, QA |
| Пов'язані документи | [SDD — внутрішня будова](sdd.md) · [ADR-0001](adr/0001-local-sonarqube-compatible-metric-server.md) · [Головна](../index.md) |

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
    S --> D[("OOAUDIT_DATA_DIR<br/>(.metric-server/)<br/>JSON store")]
    S -->|при старті, якщо сховище порожнє| A[("reports/analyses<br/>архів у git")]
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
| **dev** | Windows 11, PyCharm (`.run/`-конфігурації) | 3.9+ (перевірено 3.11, 3.12, 3.13) | `http://localhost:9000` (`OOAUDIT_PORT` / `--port`, якщо зайнятий) | `.metric-server/` (у `.gitignore`) | локальний демо-токен з `sonar-project.properties` |
| **test** | GitHub Actions, `ubuntu-latest`, ефемерний runner | 3.12 | `http://localhost:9000` всередині runner'а | створюються з `reports/analyses` і зникають після job | `SONAR_TOKEN` з GitHub Secrets (або демо-токен) |
| **prod** (демо-стенд) | робоча станція захисту / приймання, реліз-тег `v*` | 3.9+ | `http://localhost:9000` | `OOAUDIT_DATA_DIR` поза робочою копією (напр. `D:\ooaudit-data`) + архів у git | `SONAR_TOKEN`, заданий на стенді |

Публічного продакшн-сервера немає: сервер слухає лише `127.0.0.1`. Демо-токен у `sonar-project.properties`
призначений тільки для локального сервера без реальних даних. Для будь-якого розгортання поза localhost обов'язково
задається власний `SONAR_TOKEN`.

## 3. Конфігурація

### 3.1 Змінні середовища (значення секретів у документації не зберігаються)

| Змінна | Хто читає | Типове значення | dev | test (CI) | prod |
|---|---|---|---|---|---|
| `SONAR_HOST_URL` | `ooaudit/util.py` → `sonar_scanner.py`, `fetch_metrics.py` | `sonar.host.url` з `sonar-project.properties` | не задається | не задається | не задається |
| `OOAUDIT_CORS_ORIGINS` | `ooaudit/util.py` → `ooaudit/server.py` (CORS) | `http://127.0.0.1:8000,http://localhost:8000,https://artempetrakovskyi.github.io` | не задається | не задається | origins внутрішнього порталу документації |
| `SONAR_TOKEN` (секрет) | `ooaudit/util.py` → усі точки входу; сервер приймає саме цей токен | `sonar.token` з `sonar-project.properties` | не задається | `${{ secrets.SONAR_TOKEN }}` | задається адміністратором стенда |
| `OOAUDIT_PORT` | `ooaudit/util.py` → `main.py`, `metric_server.py` (типове значення `--port`) | `9000` | не задається (або `9100`, якщо порт зайнятий) | не задається | порт стенда |
| `OOAUDIT_DATA_DIR` | `ooaudit/util.py` → `main.py`, `metric_server.py` (типове значення `--data`) | `<корінь проєкту>/.metric-server` | не задається | не задається (ефемерний runner) | каталог поза робочою копією, щоб `git clean` не стер історію |
| `PYTHONPATH`, `PYTHONIOENCODING` | дочірній процес unittest | виставляє сканер автоматично (`src`, `utf-8`) | — | — | — |

`main.py` завжди працює з власним сервером `http://localhost:<--port>`, тому `SONAR_HOST_URL` на нього не впливає.
Пріоритет: параметр командного рядка → змінна середовища → значення за замовчуванням / `sonar-project.properties`.

### 3.2 Параметри запуску

| Команда | Параметри |
|---|---|
| `python main.py` | `--port` (типово `OOAUDIT_PORT` або 9000), `--label BASELINE\|FAIL\|PASS`, `--snapshot NAME`, `--no-serve`, `--no-browser`, `--no-tests`, `--strict` |
| `python metric_server.py` | `--host 127.0.0.1`, `--port` (типово `OOAUDIT_PORT` або 9000), `--data` (типово `OOAUDIT_DATA_DIR` або `.metric-server`) |
| `python sonar_scanner.py` | `-Dsonar.analysis.label=PASS`, `-Dsonar.host.url=…`, `--no-tests` |
| `python fetch_metrics.py` | `--snapshot NAME` |
| `python tools/doc_audit.py` | `--report reports/doc_audit_report.md`, `--today YYYY-MM-DD` |

## 4. Сховища даних

| Сховище | Розташування | Формат | Життєвий цикл |
|---|---|---|---|
| Сховище аналізів сервера | `<OOAUDIT_DATA_DIR>/projects/<projectKey>/*.json` (типово `.metric-server/`) | JSON, один файл на аналіз | runtime, не в git; відтворюється з архіву |
| Архів аналізів | `reports/analyses/*.json` | JSON (`GET /api/ooaudit/analysis`) | у git, append-only; джерело відновлення історії |
| Сирі відповіді Web API | `reports/json/<стан>/*.json`, `reports/json/latest/` | JSON | знімки станів у git; `latest/` — локально |
| Протоколи тестів | `reports/logs/*.log` | text | у git (знімки FAIL/PASS) |
| БД ShopFlow | SQLite `:memory:` (або файл через `build_application(db_path)`) | SQLite | демо-дані створюються при старті |

## 5. Розгортання і відкат

### 5.1 Порядок запуску (startup order)

1. **Сервер метрик**: `main.py` піднімає його у фоновому потоці (або окремо — `python metric_server.py`)
   на порту `--port` / `OOAUDIT_PORT`. `AnalysisStore` читає `<OOAUDIT_DATA_DIR>/projects/*`.
2. **Відновлення історії — на боці сервера**: якщо сховище порожнє, сервер ще до відкриття порту імпортує
   `reports/analyses/*.json` (`restore_archive()`). Це однаково для `main.py` і `metric_server.py`; у консолі —
   `Server restored N archived analyses` / `History: N archived analyses restored`. `POST /api/ooaudit/restore`
   лишився для ручного імпорту.
3. **Готовність**: `main.py` опитує `GET /api/system/status` до `"status": "UP"` (до 5 с).
4. **Скан**: сканер робить AST-зріз і запускає unittest → `POST /api/ce/submit` → New Code + Quality Gate.
5. **Звіт**: REST-клієнт зберігає сирий JSON у `reports/json/latest/`, друкує таблиці й топ-5 hotspots
   (`GET /api/ooaudit/hotspots`); відкривається сторінка `/hotspots`.

Порт зайнятий → `main.py` завершується з підказкою `python main.py --port 9100`.

### 5.2 Розгортання релізу (prod / демо-стенд)

```powershell
git clone <repo> shopflow-lab8; cd shopflow-lab8
git checkout v1.0                    # реліз-тег, створений після зеленого CI на main
python main.py --label PASS          # сервер + історія + скан + дашборд
```

### 5.3 Відкат

* Код і документація: `git revert <sha>` (бажано, історія зберігається) або `git checkout <попередній тег>` на стенді.
* Дані: аналізи append-only, міграцій немає. Зіпсоване сховище → зупинити сервер, видалити каталог
  `OOAUDIT_DATA_DIR` (типово `.metric-server/`), запустити сервер або `python main.py` (історія відновиться з архіву, крок 2).

## 6. CI/CD

Два конвеєри як код. **`quality.yml`** — якість коду; **`docs.yml`** — конвеєр документації за правилом
«не збирається — не їде» ([ADR-0005](adr/0005-mkdocs-material-github-pages.md)).

| Конвеєр / стадія | Тригер | Команда | Gate (умова провалу) |
|---|---|---|---|
| `quality` · Unit tests | `push` у `main`, `pull_request` | `python -m unittest discover -s tests -t . -v` | хоча б один failure / error |
| `quality` · OO Quality Gate | ↑ | `python main.py --no-serve --no-browser --strict --label CI` | gate `ERROR` (CBO > 8, LCOM\* > 0.2, DIT > 2, NMO > 0 на New Code) → exit 1 |
| `docs` · build · markdownlint | `push` у `main`, `pull_request`, щопонеділка 06:17 UTC, вручну | `npx markdownlint-cli2` | будь-яке порушення `.markdownlint-cli2.yaml` |
| `docs` · build · Spectral | ↑ | `spectral lint docs/api/openapi.yaml --fail-severity=warn` | будь-яка помилка чи попередження контракту |
| `docs` · build · Review dates audit | ↑ | `python tools/review_audit.py --github` | зламаний паспорт front matter (прострочені `review_date` — анотації) |
| `docs` · build · doc_audit | ↑ | `python tools/doc_audit.py` | `DOCUMENTATION GATE: FAIL` |
| `docs` · build · strict build | ↑ | `mkdocs build --strict` | будь-яке попередження (мертве посилання, сторінка поза nav, зламана розмітка) → Exit Code 1 |
| `docs` · contract | ↑ | сервер + `schemathesis run docs/api/openapi.yaml …` | хоча б одна розбіжність контракту і коду |
| `docs` · deploy | лише `main` (не PR) | `actions/deploy-pages@v4` | не запускається, якщо впали `build` або `contract` |

CD документації: сайт <https://artempetrakovskyi.github.io/shopflow/> публікується з артефакту збірки на кожен зелений
коміт `main` (середовище `github-pages`). Реліз коду — анотований тег `v*`; знімок документації — тег `docs-vX.Y`.
Рекомендована branch protection: обов'язкові статуси `quality` і `docs` та рев'ю власника з `.github/CODEOWNERS`.

## 7. Моніторинг

| Що | Як | Норма |
|---|---|---|
| Доступність сервера | `GET /api/system/status` (без токена) | `{"status": "UP"}` |
| Якість дизайну | `GET /api/qualitygates/project_status?projectKey=shopflow-lab8`, вкладка *Overview* | `OK` |
| Ризик-рейтинг | `GET /api/ooaudit/hotspots?project=shopflow-lab8`, вкладка *Hotspots* | немає класів `HIGH` |
| Тренд метрик | `GET /api/measures/search_history`, вкладка *Activity* | CBO / LCOM\* не зростають |
| Журнали | stdout сервера (HTTP-лог), лог сканера `HH:MM:SS.mmm INFO …`, протокол unittest в аналізі | без `ERROR` |
| Конвеєри | статуси `quality` і `docs` у GitHub Actions, бейджі в README | зелені |
| Актуальність документації | `docs` · Review dates audit (щопонеділка і на кожен push), `doc_audit.py` | прострочених `review_date` немає, `PASS` |

## 8. Резервне копіювання, RTO / RPO

| Актив | Резервна копія | Частота | RPO | RTO |
|---|---|---|---|---|
| Код і документація | git remote (GitHub) | кожен `git push` | останній push | ≤ 5 хв (`git clone` + `python main.py`) |
| Історія аналізів | `reports/analyses/*.json` у git (`main.py --snapshot NAME`) | після кожного BASELINE / FAIL / PASS | останній знімок у git (ціль ≤ 1 робочий день) | < 1 хв (сервер відновлює при старті, крок 5.1.2; виміряно 0,4 с на 6 аналізів) |
| Runtime-сховище `OOAUDIT_DATA_DIR` (`.metric-server/`) | не копіюється (похідні дані) | — | не застосовується | як для історії аналізів |
| БД ShopFlow | не потрібна (`:memory:`, демо-дані) | — | — | миттєво при старті |

Перевірка відновлення: видалити каталог `OOAUDIT_DATA_DIR` (типово `.metric-server/`) → `python metric_server.py`
→ у виводі `History: 6 archived analyses restored from reports/analyses`, а `GET /api/project_analyses/search`
повертає ≥ 6 аналізів.
