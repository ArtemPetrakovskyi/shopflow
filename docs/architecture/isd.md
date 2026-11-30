---
title: ISD — Infrastructure System Design
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-28
tags: [ops, architecture]
---

# Infrastructure System Design (ISD) — ShopFlow + ooaudit

Пов'язані документи: [[sdd|SDD]] · [[0001-local-sonarqube-compatible-metric-server|ADR-0001]] · [[0005-mkdocs-material-github-pages|ADR-0005]] · [[local-setup|Локальне середовище]] · [[handover|Handover Package]].

| Поле | Значення |
|---|---|
| Версія | 1.4 (експлуатаційний пакет: розгортання, оновлення, відновлення, резервне копіювання, restore drill) |
| Власник | Artem Petrakovskyi (Documentation Governance Manager) |
| Статус | Active |
| Звірено з кодом | 2026-11-30 (ЛР12: `tools/ops.py`, `docs/slo.yaml`, RB-001) |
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
| `OOAUDIT_ACCESS_LOG` | `ooaudit/util.py` → `ooaudit/server.py` (журнал запитів, RFC-001) | `<OOAUDIT_DATA_DIR>/access.jsonl` | не задається | не задається | не задається (журнал поряд зі сховищем, входить у копії §9) |
| `OOAUDIT_BACKUP_DIR` | `tools/ops.py` (backup, restore, drill, алерт `OoauditBackupStale`) | `<корінь проєкту>/.backups` | не задається | не задається | зовнішній диск, напр. `E:\ooaudit-backups` (§9) |
| `OOAUDIT_BACKUP_KEY` (секрет) | `tools/ops.py` → `openssl enc -aes-256-cbc -pbkdf2` | — (без ключа копія не створюється) | не задається (`--no-encrypt` лише для dev) | не задається | з менеджера паролів команди |
| `OOAUDIT_PROBE_LOG` | `tools/ops.py probe`, `alerts`, `slo` | `<OOAUDIT_DATA_DIR>/probe.jsonl` | не задається | не задається | не задається |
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
| Сховище аналізів сервера | `<OOAUDIT_DATA_DIR>/projects/<projectKey>/*.json` (типово `.metric-server/`) | JSON, один файл на аналіз | runtime, не в git; резервні копії — §9 |
| Архів аналізів | `reports/analyses/*.json` | JSON (`GET /api/ooaudit/analysis`) | у git, append-only; джерело відновлення історії |
| Сирі відповіді Web API | `reports/json/<стан>/*.json`, `reports/json/latest/` | JSON | знімки станів у git; `latest/` — локально |
| Протоколи тестів | `reports/logs/*.log` | text | у git (знімки FAIL/PASS) |
| Журнал запитів (з 1.6.0) | `<OOAUDIT_DATA_DIR>/access.jsonl` (+ `.1` після 10 МБ) | JSONL | runtime; джерело SLI `latency`, `analysis_success`, маршрут `GET /api/ooaudit/sli` |
| Журнали моніторингу | `<OOAUDIT_DATA_DIR>/probe.jsonl`, `alerts.jsonl` | JSONL | runtime; джерело SLI `availability` (§7) |
| Резервні копії | `OOAUDIT_BACKUP_DIR/*.tar.gz.enc` + `*.manifest.json` | tar.gz, AES-256 | за політикою §9 |
| Звіти restore drill | `reports/ops/restore-drill-*.json` | JSON | у git: доказ перевірених копій (§10) |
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

Перше встановлення стенда: `git clone <repo>`, змінні з §3.1, далі — процедура розгортання версії [§8.1](#deploy)
(копія → тег → старт → health-перевірка → димовий прогін). Оновлення наявного стенда — [§8.2](#upgrade).

### 5.3 Відкат

* Код і документація: `git revert <sha>` (бажано, історія зберігається) або `git checkout <попередній тег>` на стенді.
* Дані: аналізи append-only. Зіпсоване сховище не видаляється, а ізолюється й відновлюється з резервної копії —
  [RB-001](../runbooks/RB-001.md), кроки 5–6; порядок підняття сервісів — [§8.3](#recovery).

## 6. CI/CD

Два конвеєри як код. **`quality.yml`** — якість коду; **`docs.yml`** — конвеєр документації за правилом
«не збирається — не їде» ([ADR-0005](adr/0005-mkdocs-material-github-pages.md)).

| Конвеєр / стадія | Тригер | Команда | Gate (умова провалу) |
|---|---|---|---|
| `quality` · Unit tests | `push` у `main`, `pull_request` | `python -m unittest discover -s tests -t . -v` | хоча б один failure / error |
| `quality` · OO Quality Gate | ↑ | `python main.py --no-serve --no-browser --strict --label CI` | gate `ERROR` (CBO > 8, LCOM\* > 0.2, DIT > 2, NMO > 0 на New Code) → exit 1 |
| `docs` · build · markdownlint | `push` у `main`, `pull_request`, щопонеділка 06:17 UTC, вручну | `npx markdownlint-cli2` | будь-яке порушення `.markdownlint-cli2.yaml` |
| `docs` · build · Spectral | ↑ | `spectral lint docs/api/openapi.yaml --fail-severity=warn` | будь-яка помилка чи попередження контракту |
| `docs` · build · SLO spec check | ↑ | `python tools/ops.py slo --check` | бюджет не за формулою, SLA ≥ SLO, алерт без runbook |
| `docs` · build · Review dates audit | ↑ | `python tools/review_audit.py --github` | зламаний паспорт front matter (прострочені `review_date` — анотації) |
| `docs` · build · doc_audit | ↑ | `python tools/doc_audit.py` | `DOCUMENTATION GATE: FAIL` |
| `docs` · build · strict build | ↑ | `mkdocs build --strict` | будь-яке попередження (мертве посилання, сторінка поза nav, зламана розмітка) → Exit Code 1 |
| `docs` · contract | ↑ | сервер + `schemathesis run docs/api/openapi.yaml …` | хоча б одна розбіжність контракту і коду |
| `docs` · deploy | лише `main` (не PR) | `actions/deploy-pages@v5` | не запускається, якщо впали `build` або `contract` |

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
| Синтетичні проби (SLI `availability`) | `python tools/ops.py probe` кожні 30 с → `probe.jsonl`; алерт `OoauditDown` | усі проби `OK` |
| Алерти і бюджет помилок | каталог `alerts` у [`docs/slo.yaml`](../ops/slo.md), `python tools/ops.py alerts`, `python tools/ops.py slo` | `FIRING: 0`, витрата бюджету < 50 % |

Кожен алерт має runbook ([RB-001](../runbooks/RB-001.md#alerts)); перевірка `python tools/ops.py slo --check` у конвеєрі
`docs` не пропускає алерт без runbook.

## 8. Експлуатаційна документація {#operations}

Операції стенда prod виконуються з Git Bash у каталозі робочої копії. Аварійні дії — [RB-001](../runbooks/RB-001.md),
рівні послуг — [SLA / SLO / SLI](../ops/slo.md).

### 8.1 Розгортання версії {#deploy}

```bash
python tools/ops.py backup --type full                  # 1. копія перед будь-яким розгортанням (§9)
git fetch --tags && git checkout "$RELEASE"             # 2. реліз-тег (напр. v1.6.0) після зеленого CI і рішення CCB
netstat -ano | grep ':9000 '                             # 3. зупинити попередній процес: taskkill //PID <PID> //F
nohup python metric_server.py --data "$OOAUDIT_DATA_DIR" >> "$OOAUDIT_DATA_DIR/server.log" 2>&1 &
sleep 5
curl -s -m 2 http://localhost:9000/api/system/status    # 4. health-перевірка: status UP, version = тег
python main.py --no-serve --no-browser --strict --label DEPLOY   # 5. димовий прогін: Quality Gate PASSED
python tools/ops.py alerts                               # 6. FIRING: 0
```

Розгортання вважається успішним, якщо версія в `/api/system/status` дорівнює тегу, димовий прогін завершився з
exit 0 і за 15 хв після старту немає алертів. Інакше — відкат: `git checkout <попередній тег>` і кроки 3–4.

### 8.2 Оновлення з міграціями {#upgrade}

Перед оновленням черговий читає розділ версії в [історії змін](../changelog.md): кожен реліз, що змінює формат
сховища, має там підрозділ «Міграції» з командою, ознакою зворотності та способом відкату.

1. Повна копія (§8.1, крок 1) — точка повернення, якщо міграція незворотна.
2. Зупинка сервера, `git checkout <новий тег>`.
3. Кроки з підрозділу «Міграції» changelog (за наявності) — до старту нової версії.
4. Старт і health-перевірка (§8.1, кроки 4–6).
5. Відкат: `git checkout <попередній тег>`; якщо міграція незворотна — ще й `python tools/ops.py restore` з копії кроку 1.

| Перехід | Міграція даних | Зворотність |
|---|---|---|
| 1.4.x → 1.5.x | немає | так |
| 1.5.1 → 1.6.0 | немає: з'являється новий файл `access.jsonl` (RFC-001), формат аналізів не змінюється | так: 1.5.1 ігнорує файл |

### 8.3 Відновлення після відмови {#recovery}

Сервіси піднімаються в порядку залежностей: спершу сховище (аналог бази даних), потім застосунок, далі моніторинг
і клієнти. Сервер, піднятий на недоступному чи пошкодженому сховищі, падає або показує порожню історію.

```mermaid
flowchart LR
  V["1 · Том і каталог<br/>OOAUDIT_DATA_DIR"] --> S["2 · Сервер метрик<br/>metric_server.py :9000"]
  B[("Копії §9<br/>OOAUDIT_BACKUP_DIR")] -. "restore, якщо сховище пошкоджене" .-> V
  S --> P["3 · Проби й алерти<br/>tools/ops.py probe"]
  S --> C["4 · Клієнти: CI, сканер,<br/>дашборд, Swagger UI"]
```

| Порядок | Компонент | Готовність | Команда |
|---|---|---|---|
| 1 | Том зі сховищем, `OOAUDIT_DATA_DIR` | каталог доступний на запис, вільне місце > 1 ГБ | `df -h "$OOAUDIT_DATA_DIR"`; пошкоджене — RB-001, кроки 5–6 |
| 2 | Сервер метрик | `GET /api/system/status` = UP | §8.1, кроки 3–4 |
| 3 | Моніторинг | перша проба `OK` | `nohup python tools/ops.py probe >> "$OOAUDIT_DATA_DIR/probe.out" 2>&1 &` |
| 4 | Клієнти | димовий прогін зелений | `python main.py --no-serve --no-browser --strict --label RECOVERY` |

### 8.4 Цільові RTO і RPO {#rto-rpo}

**RTO = 30 хв** — допустимий час від початку збою до повернення сервісу. Розрахунок за кроками RB-001:

| Етап | Норматив | Звідки |
|---|---|---|
| Виявлення | 1 хв | 2 проби × 30 с (`OoauditDown`) |
| Підтвердження L1 | 5 хв | матриця ескалації RB-001 |
| Діагностика | 5 хв | RB-001, кроки 1–3 |
| Відновлення | 10 хв | RB-001, кроки 4–6; технічна частина відновлення з копії виміряна drill — 0.15 с (§10) |
| Верифікація | 5 хв | RB-001, таблиця верифікації (`main.py --strict` ≈ 20 с) |
| **Разом** | **26 хв ≤ 30 хв** | запас 4 хв |

Одна відмова з повним RTO витрачає 30 / 216 = 14 % місячного бюджету доступності (SLO 99.5 %): бюджет витримує
не більше 7 таких інцидентів на місяць.

**RPO = 1 год** — допустима втрата даних. Інкрементні копії робляться щогодини (§9), тож втрачаються аналізи
максимум за останню годину: за моделлю 10 аналізів на добу це до 10 / 24 ≈ 0.4 аналізу. Втрачений аналіз відтворюється
повторним скануванням коміту з git (RB-001, крок 7), тому остаточно втрачаються лише мітка й час історичного запуску.

| Актив | Копія | RPO | RTO |
|---|---|---|---|
| Код і документація | git remote (GitHub) | останній `git push` | ≤ 5 хв (`git clone` + §8.1) |
| Сховище аналізів і журнали (`OOAUDIT_DATA_DIR`) | §9: full щодоби + incr щогодини, AES-256, 3-2-1 | 1 год | 30 хв |
| Ключові аналізи (BASELINE / FAIL / PASS) | `reports/analyses/*.json` у git (`main.py --snapshot`) | останній знімок у git | < 1 хв (автоімпорт у порожнє сховище) |
| БД ShopFlow | не потрібна (`:memory:`, демо-дані) | — | миттєво |

## 9. Політика резервного копіювання {#backup-policy}

| Параметр | Значення |
|---|---|
| Що копіюється | увесь `OOAUDIT_DATA_DIR`: `projects/**/*.json` (аналізи), `access.jsonl`, `probe.jsonl`, `alerts.jsonl`; не копіюються `quarantine/`, `*.tmp`. Код і документація — у git |
| Обсяг | 8 аналізів ≈ 0.87 МБ (у середньому 109 КБ на аналіз); стиснена й зашифрована повна копія — 65.7 КБ (виміряно 2026-11-30) |
| Приріст | ≈ 10 аналізів/добу → 1.1 МБ/добу, ≈ 33 МБ/міс; журнали ≈ 0.3 МБ/добу (2880 проб) |
| Повна копія (full) | щодоби о 01:30 UTC і перед кожним розгортанням: `python tools/ops.py backup --type full` |
| Інкрементна (incr) | щогодини о :15 — лише файли, змінені після останньої копії ланцюжка (аналізи append-only, тому incr малий) |
| Зберігання (retention) | incr — 48 год; щоденні full — 14 днів; недільні full — 8 тижнів; full 1-го числа — 12 місяців |
| Шифрування | AES-256-CBC, ключ із PBKDF2 (200 000 ітерацій) — `openssl enc`; ключ `OOAUDIT_BACKUP_KEY` у менеджері паролів, друга копія ключа — у власника сервісу |
| Цілісність | sha256 архіву і кожного файлу в `*.manifest.json`; відновлення без збігу сум зупиняється |
| Контроль | алерт `OoauditBackupStale` (> 26 год), щомісячний restore drill (§10) |

Планувальник Windows на стенді (03:30 за київським часом = 01:30 UTC):

```bash
schtasks //Create //TN ooaudit-backup-full //SC DAILY //ST 03:30 //TR "python C:\ooaudit\tools\ops.py backup --type full"
schtasks //Create //TN ooaudit-backup-incr //SC HOURLY //ST 00:15 //TR "python C:\ooaudit\tools\ops.py backup --type incr"
```

**Правило 3-2-1:**

| Копія | Де | Носій | Майданчик |
|---|---|---|---|
| 1 — робочі дані | `OOAUDIT_DATA_DIR` на внутрішньому SSD стенда (`D:\ooaudit-data`) | SSD | стенд |
| 2 — локальна копія | `OOAUDIT_BACKUP_DIR` на зовнішньому USB-диску (`E:\ooaudit-backups`) | HDD | стенд |
| 3 — поза майданчиком | ті самі зашифровані `*.enc` + `*.manifest.json`, щогодини синхронізуються в хмарне сховище (`robocopy E:\ooaudit-backups %OneDrive%\ooaudit-backups *.enc *.json /XO`) | хмарне сховище | інший майданчик |

Три копії, два типи носіїв (SSD і HDD, плюс хмара), одна — поза майданчиком. Ключові аналізи додатково лежать у git
(`reports/analyses/`) на GitHub.

## 10. Тестове відновлення (restore drill) {#restore-drill}

Резервна копія, відновлення з якої ніколи не перевірялося, резервною копією не вважається. Drill проводиться
**щомісяця** (перший робочий день), а також після зміни процедури копіювання і після кожного інциденту з даними.

1. Обрати останній ланцюжок: повна копія + інкрементні після неї (`*.manifest.json`).
2. Перевірити sha256 архівів, розшифрувати, розпакувати в **ізольований** тимчасовий каталог (робоче сховище не чіпається).
3. Звірити sha256 кожного файлу з маніфестом.
4. Підняти сервер на відновлених даних на вільному порту.
5. Перевірити через API: кількість аналізів кожного проєкту дорівнює кількості в копії, Quality Gate обчислюється.
6. Зафіксувати час кожного етапу (технічна частина RTO) і вік копії (фактичний RPO); записати рядок у журнал нижче.

```bash
python tools/ops.py drill        # кроки 1–6; звіт JSON — reports/ops/restore-drill-<UTC>.json
```

Критерії успіху: усі перевірки `PASS`, технічна частина відновлення ≤ 5 хв, вік копії ≤ 26 год.

| Дата, UTC | Стенд | Ланцюжок | Перевірки | Технічний RTO | Результат | Звіт |
|---|---|---|---|---|---|---|
| 2026-11-30 07:13 | prod (v1.5.1) | `ooaudit-20261130T071346Z-full` | 8 / 8 аналізів, Quality Gate OK | 0.15 с | PASS | `reports/ops/restore-drill-20261130T071348Z.json` |
