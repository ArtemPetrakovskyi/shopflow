# ЛР №8 — ООП-аудит системного дизайну (CK & MOOD), декомпозиція God Object, Inheritance Hell → Composition

Об'єкт дослідження — **ShopFlow** (сервіс обробки замовлень, `src/shopflow`).
Інструментарій — **ooaudit**: AST-аналізатор + сервер із **SonarQube-сумісним Web API** на `http://localhost:9000`
(ті самі ендпоінти й формат JSON: `api/measures/component`, `api/measures/component_tree`,
`api/qualitygates/project_status`, `api/project_analyses/search`, `api/ce/submit` …).

> Чому не «справжній» SonarQube у Docker: SonarQube не рахує CK-метрики CBO / RFC / LCOM / DIT
> (відповідь SonarSource: «SonarQube doesn't calculate these metrics»), а `class_complexity`
> видалено з сервера. Тому метрики рахує локальний сервер з тим самим контрактом Web API —
> усі curl/Postman-запити з методички працюють без змін. **Docker не потрібен, pip install не потрібен.**

## Запуск у PyCharm (без заморочок)

1. `File → Open…` → тека `shopflow-lab8`. Якщо PyCharm попросить інтерпретатор — оберіть будь-який **Python 3.9+**
   (жодних залежностей ставити не треба, лише стандартна бібліотека).
2. У списку конфігурацій (праворуч угорі) вже є готові **Run Configurations** (тека `.run/`):

| Конфігурація | Що робить |
|---|---|
| **1. Lab8 - full audit (main.py)** | Усе в один клік: сервер :9000 → імпорт історії Baseline/FAIL/PASS → сканер → REST-запити → таблиці CK/MOOD → відкриває дашборд |
| 2. Metric server (localhost-9000) | Лише сервер (аналог `docker run sonarqube`) |
| 3. sonar-scanner | Аналог `sonar-scanner`: AST-зріз + unit-тести → `POST /api/ce/submit` |
| 4. Fetch metrics via Web API | Завдання 1: GET-запити, збереження сирого JSON у `reports/json/latest/`, парсинг у таблиці |
| 5. Unit tests | Тести (unittest) |
| 6. ShopFlow demo | Демо-прогін самого застосунку |

Без PyCharm: `python main.py` (з кореня проєкту). Зупинка сервера — `Ctrl+C` / кнопка Stop.

Дашборд: <http://localhost:9000/dashboard?id=shopflow-lab8> — вкладки *Overview* (Quality Gate),
*Coupling Matrix* (матриця зв'язності + граф), *Classes (CK)*, *Inheritance (Lorenz-Kidd)*, *Activity* (історія станів).
У списку *View analysis* можна відкрити будь-який стан: BASELINE / FAIL / PASS.

## Ручний режим (як у методичці)

```powershell
python metric_server.py                 # термінал 1
python sonar_scanner.py                 # термінал 2
curl.exe -s -u squ_lab8_7d3f9a2c41e85b06f1c4a9e2d7b30c58: "http://localhost:9000/api/measures/component?component=shopflow-lab8:src/shopflow/domain/checkout_service.py&metricKeys=class_complexity,coupling_between_objects,lcom4,cohesion_in_methods"
python fetch_metrics.py
```
Більше прикладів: `curl_requests.ps1` (PowerShell: curl.exe та Invoke-RestMethod), `api-requests.http`
(HTTP-клієнт PyCharm), `postman_collection.json` (імпорт у Postman).

## Метрики (ключі Web API)

| Ключ | Метрика | Примітка |
|---|---|---|
| `complexity`, `class_complexity`, `wmc` | McCabe, складність/клас, CK **WMC** | для файлу/проєкту `wmc` = max по класах |
| `coupling_between_objects` | CK **CBO** = \|Ca ∪ Ce\| | + `afferent_couplings`, `efferent_couplings`, `instability` |
| `cohesion_in_methods` | **LCOM\*** Henderson-Sellers (0 — ідеал, ~1 — брак згуртованості) | конструктор і dunder-методи не враховуються |
| `lcom4` | LCOM4 Hitz–Montazeri (1 — ідеал) | для інтерфейсів не інтерпретується |
| `rfc`, `dit`, `noc` | CK **RFC**, **DIT**, **NOC** | реалізація Protocol/ABC-контракту не збільшує DIT (як `implements`) |
| `pim`, `nmo`, `nma`, `nmi`, `six` | Лоренц–Кід | NMO — перевизначення *конкретних* методів предків |
| `mhf`, `ahf`, `mif`, `aif`, `pof`, `cof` | MOOD (Абреу), % | лише для компонента-проєкту |
| `new_*`, `alert_status` | New Code відносно останнього BASELINE, Quality Gate | gate «Lab8 OO Design Way» |

Quality Gate: CBO ≤ 8, LCOM\* ≤ 0.2, DIT ≤ 2, NMO = 0 (на новому коді; BASELINE — повний аудит), 0 помилок тестів.

## Історія Git (стани)

```
* docs(audit): ...
*   Merge branch 'audit/inheritance'
|\
| * refactor(audit): replace inheritance with composition pattern, PASS
| * arch(audit): capture inheritance fragility crash, FAIL
| * arch(audit): baseline captured - inheritance hierarchy DIT=3, PIM=21, BASELINE
|/
*   Merge branch 'audit/god-object'
|\
| * refactor(audit): eliminate god object via interface decomposition, PASS
| * arch(audit): capture god object coupling failure, FAIL
|/
* arch(audit): baseline captured - CK & MOOD snapshot via SonarQube Web API, BASELINE
* feat(shopflow): order processing service - semester project state before Lab 8
```
Будь-який стан можна відкрити: PyCharm → *Git → Log* → ПКМ на коміті → *Checkout Revision*, і знову запустити `main.py`.

## Артефакти

* `reports/json/<стан>/*.json` — сирі JSON-відповіді Web API для кожного стану (Завдання 1–3);
* `reports/analyses/*.json` — повні знімки аналізів (з них `main.py` відновлює історію на «чистому» сервері);
* `reports/logs/*_unittest.log` — протоколи краш-тестів (FAIL/PASS).

## Структура

```
src/shopflow/domain/       checkout_service.py, pricing_service.py, inventory_service.py,
                           payment_service.py, notification_service.py, contracts.py (Protocol-контракти)
src/shopflow/reporting/    sales_report.py (SalesReportExporter + SalesLedger), table_renderer.py
src/shopflow/infrastructure, services, dto, utils
ooaudit/                   analysis.py (CK/MOOD/LK/DSM), server.py (Web API), dashboard.py, scanner.py, client.py
```
