# ShopFlow + ooaudit

Сервіс обробки замовлень **ShopFlow** разом із платформою **ooaudit**, яка на кожну зміну вимірює якість
ООП-дизайну (CK, MOOD, Лоренц–Кід) і не пропускає зміни, що погіршують зв'язність.
Python 3.9+, лише стандартна бібліотека: **без Docker і без `pip install`**.

## Призначення

**Що робить система.** ShopFlow приймає замовлення інтернет-магазину електроніки: рахує ціну (валюта, промокод,
ПДВ країни, доставка), перевіряє і резервує склад, проводить оплату з антифрод-перевіркою, робить повернення,
надсилає клієнту e-mail з рахунком і SMS, формує CSV-звіт продажів.
ooaudit — «рентген» коду ShopFlow: SonarQube-сумісний сервер метрик, дашборд і Quality Gate, який зупиняє зміну,
якщо зв'язність (CBO), згуртованість (LCOM\*) або глибина успадкування (DIT) виходять за пороги, і будує
**ризик-рейтинг класів (Hotspots)**: `risk = WMC × CBO × (1 + LCOM*)` — з яких класів починати рефакторинг.

**Для кого.** Команда розробки (розробники, QA, DevOps) — щоб безпечно змінювати код; власник продукту / приймальна
сторона — щоб бачити на дашборді, що система лишається підтримуваною (Quality Gate *Passed*, тренд метрик)
і де зосереджено технічний ризик (сторінка *Hotspots*: HIGH / MEDIUM / LOW).

## Швидкий старт

Потрібно: Python 3.9+ і Git (або розпакований архів проєкту).

```powershell
git clone <repo-url> shopflow-lab8
cd shopflow-lab8
python main.py
```

За ~1 с піднімається сервер метрик (він сам відновлює історію аналізів), виконується скан із тестами, друкуються
таблиці CK / MOOD, вердикт `Quality Gate: PASSED` і топ-5 hotspots, а в браузері відкривається сторінка
**Hotspots** <http://localhost:9000/hotspots?id=shopflow-lab8> (поряд вкладка *Overview* з Quality Gate).
Порт зайнятий → `python main.py --port 9100` або змінна `OOAUDIT_PORT=9100`. Зупинка — `Ctrl+C`.

**PyCharm:** `File → Open…` → тека проєкту → будь-який інтерпретатор Python 3.9+ → готові конфігурації з `.run/`:

| Конфігурація | Що робить |
|---|---|
| **1. Lab8 - full audit (main.py)** | усе в один клік: сервер → історія → скан → REST-звіт → дашборд |
| 2. Metric server (localhost-9000) | лише сервер метрик |
| 3. sonar-scanner | AST-зріз + unit-тести → `POST /api/ce/submit` |
| 4. Fetch metrics via Web API | GET-запити, сирий JSON у `reports/json/latest/`, таблиці |
| 5. Unit tests | unittest |
| 6. ShopFlow demo | демо-прогін застосунку (`python -m shopflow`) |
| 7. Documentation audit | перевірка актуальності документації (`tools/doc_audit.py`) |

## Онбординг

Шлях нового учасника команди (≈ 1 година):

1. **Запустити** «Швидкий старт» і переглянути вкладки дашборда *Hotspots*, *Overview* і *Coupling Matrix* (10 хв).
2. **Зрозуміти будову** — [SDD](docs/sdd.md): контейнерна діаграма C4, знайти свій модуль у таблиці компонентів,
   переглянути API-контракти (15 хв).
3. **Зрозуміти рішення** — [ADR-0001](docs/architecture/adr/0001-local-sonarqube-compatible-metric-server.md)
   (чому без Docker) і [ADR-0002](docs/architecture/adr/0002-protocol-contracts-and-constructor-di.md)
   (чому `Protocol` + DI і композиція) (10 хв).
4. **Зрозуміти середовища** — [ISD](docs/isd.md): змінні, порядок запуску, CI/CD, відновлення (10 хв).
5. **Перша зміна**: тест → код → `python main.py --no-serve --no-browser --strict` → оновити документацію
   за правилом «зміна коду = зміна документації» ([maintenance.md](docs/maintenance.md)) →
   `python tools/doc_audit.py` = PASS → коміт.

## Тести

| Перевірка | Команда | Умова успіху |
|---|---|---|
| Unit-тести (17: поведінка фасаду `shopflow.bootstrap` + ризик-рейтинг) | `python -m unittest discover -s tests -t . -v` | 0 failures / errors |
| Quality Gate ООП-дизайну | `python main.py --no-serve --no-browser --strict` | CBO ≤ 8, LCOM\* ≤ 0.2, DIT ≤ 2, NMO = 0 на New Code; тести зелені |
| Documentation gate | `python tools/doc_audit.py` | `DOCUMENTATION GATE: PASS` |

Усі три запускаються в CI на кожен push і pull request: `.github/workflows/quality.yml` (деталі — [ISD §6](docs/isd.md)).

## Конфігурація

Параметри аналізу — `sonar-project.properties`. Змінні середовища мають пріоритет над файлом і типовими значеннями
(параметри командного рядка `--port` / `--data` — над змінними):

| Змінна | Призначення | Типово |
|---|---|---|
| `OOAUDIT_PORT` | порт сервера метрик для `main.py` і `metric_server.py` | `9000` |
| `OOAUDIT_DATA_DIR` | каталог runtime-сховища аналізів | `.metric-server` у корені проєкту |
| `SONAR_HOST_URL` | адреса сервера метрик для `sonar_scanner.py` і `fetch_metrics.py` | з `sonar-project.properties` |
| `SONAR_TOKEN` | токен Web API (секрет; у CI — з GitHub Secrets) | з `sonar-project.properties` |

## Ручний режим (Web API)

```powershell
python metric_server.py                 # термінал 1
python sonar_scanner.py                 # термінал 2
curl.exe -s -u <token>: "http://localhost:9000/api/qualitygates/project_status?projectKey=shopflow-lab8"
python fetch_metrics.py
```

`<token>` — значення `sonar.token` із `sonar-project.properties` (локальний демо-токен) або `SONAR_TOKEN`.
Готові приклади — `curl_requests.ps1`. Повний перелік маршрутів — [SDD, «API-контракти»](docs/sdd.md).
`postman_collection.json` — **deprecated** (не оновлюється, лишений для відтворення ранніх станів).

## Документація

| Документ | Для кого | Відповідає на питання |
|---|---|---|
| `README.md` | новачок, бізнес, усі | що це, як запустити, з чого почати |
| [docs/sdd.md](docs/sdd.md) | розробники, QA | як система влаштована: контейнери, компоненти, дані, API |
| [docs/isd.md](docs/isd.md) | DevOps | де і як працює: середовища, змінні, CI/CD, моніторинг, RTO/RPO |
| [docs/architecture/adr/](docs/architecture/adr/) | розробники, архітектор | чому прийнято ключові рішення |
| [docs/audience_matrix.md](docs/audience_matrix.md) | власник документації | чи має кожна аудиторія відповіді |
| [docs/maintenance.md](docs/maintenance.md) | усі автори змін | хто, коли і за яким правилом оновлює документи |
| [docs/handover.md](docs/handover.md) | наступний власник | реєстр, онбординг, Bus Factor, готовність до передачі |
| [docs/doc_registry.json](docs/doc_registry.json), [docs/audit/](docs/audit/) | власник документації | реєстр документів і результати аудиту |

## Структура

```
src/shopflow/      domain/ (сервіси + contracts.py), dto/, infrastructure/, services/, reporting/, utils/, bootstrap.py
ooaudit/           analysis.py, scanner.py, store.py, server.py, dashboard.py, client.py, util.py
tests/             поведінкові тести фасаду
tools/doc_audit.py аудит документації (Documentation as Code)
docs/              SDD, ISD, ADR, матриця аудиторій, реєстр і аудит документації
reports/           архів аналізів і сирих відповідей Web API (історичні знімки станів)
```

## Власник

Код і документація: **Artem Petrakovskyi** (Documentation Governance Manager).
Регламент підтримки документації — [docs/maintenance.md](docs/maintenance.md). Звірено з кодом: 2026-11-23 (коміт `62f2033`).
