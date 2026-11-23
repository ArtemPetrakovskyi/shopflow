# Software Design Document (SDD) — ShopFlow + ooaudit

| Поле | Значення |
|---|---|
| Версія | 1.1 (Hotspots, автовідновлення історії сервером) |
| Власник | Artem Petrakovskyi (Documentation Governance Manager) |
| Статус | Active |
| Звірено з кодом | 2026-11-23 (коміт `62f2033`) |
| Регламент | [maintenance.md](maintenance.md) |
| Аудиторія | розробники, QA, архітектор |
| Пов'язані документи | [ISD — інфраструктура і розгортання](isd.md) · [ADR-0001](architecture/adr/0001-local-sonarqube-compatible-metric-server.md) · [ADR-0002](architecture/adr/0002-protocol-contracts-and-constructor-di.md) · [README](../README.md) |

SDD відповідає на питання **«як система влаштована зсередини»**: контейнери, компоненти, дані, контракти.
Питання **«де і як вона працює»** (середовища, змінні, CI/CD, бекапи, порядок запуску) — у [ISD](isd.md).

## 1. Призначення і межі

Репозиторій містить дві підсистеми:

* **ShopFlow** — сервіс обробки замовлень інтернет-магазину: розрахунок ціни (валюта, промокод, ПДВ, доставка),
  резервування складу, оплата з антифрод-перевіркою, повернення коштів, сповіщення клієнта (e-mail + SMS), звіт продажів.
* **ooaudit** — платформа контролю якості ООП-дизайну ShopFlow: AST-сканер, сервер метрик із SonarQube-сумісним
  Web API (CK, MOOD, Лоренц–Кід, матриця зв'язності), Quality Gate на New Code, ризик-рейтинг класів (Hotspots)
  і веб-дашборд.

Поза межами: реальний банк, SMTP/SMS-провайдери (використовуються sandbox-реалізації), багатокористувацький доступ.

## 2. Контейнерна діаграма (C4, рівень 2)

```mermaid
C4Container
title ShopFlow + ooaudit — контейнери
Person(dev, "Розробник / QA", "запускає аудит, читає дашборд")
Person(ops, "DevOps / CI", "GitHub Actions: тести + Quality Gates")
System_Ext(git, "Git-репозиторій", "код, архів аналізів reports/analyses")
System_Boundary(sys, "shopflow-lab8") {
  Container(runner, "Pipeline runner", "main.py", "оркеструє запуск: сервер → скан → звіт → hotspots")
  Container(server, "Metric server", "ooaudit.server, http.server :9000", "SonarQube-сумісний Web API, hotspots, дашборд")
  ContainerDb(store, "Analysis store", "JSON-файли, OOAUDIT_DATA_DIR", "історія аналізів, Quality Gate")
  Container(scanner, "Scanner", "sonar_scanner.py + ooaudit.scanner", "AST-зріз + unittest → звіт")
  Container(client, "REST client", "fetch_metrics.py + ooaudit.client", "GET /api/measures/* → таблиці, сирий JSON")
  ContainerDb(db, "Order DB", "SQLite (in-memory)", "customers, products, orders")
  Container(shop, "ShopFlow", "Python 3.9+, src/shopflow", "домен замовлень; фасад bootstrap.py")
}
Rel(dev, runner, "python main.py", "CLI / PyCharm")
Rel(ops, runner, "main.py --strict", "CI job")
Rel(runner, server, "старт; GET /api/ooaudit/hotspots", "HTTP")
Rel(server, store, "читає / пише JSON")
Rel(server, git, "при старті відновлює reports/analyses")
Rel(runner, scanner, "run_scan()")
Rel(scanner, shop, "AST-аналіз коду + тести")
Rel(shop, db, "SQL", "sqlite3")
Rel(scanner, server, "POST /api/ce/submit", "HTTP + Basic token")
Rel(client, server, "GET /api/measures/*", "HTTP + Basic token")
UpdateRelStyle(dev, runner, $offsetX="-90", $offsetY="-40")
UpdateRelStyle(ops, runner, $offsetX="10", $offsetY="-30")
UpdateRelStyle(runner, server, $offsetX="-40", $offsetY="-75")
UpdateRelStyle(server, store, $offsetX="-70", $offsetY="-45")
UpdateRelStyle(server, git, $offsetX="10", $offsetY="-20")
UpdateRelStyle(runner, scanner, $offsetX="-75", $offsetY="0")
UpdateRelStyle(scanner, shop, $offsetX="-150", $offsetY="0")
UpdateRelStyle(shop, db, $offsetX="20", $offsetY="10")
UpdateRelStyle(scanner, server, $offsetX="-40", $offsetY="-10")
UpdateRelStyle(client, server, $offsetX="10", $offsetY="0")
UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

## 3. Компоненти (C4, рівень 3)

### 3.1 ShopFlow (`src/shopflow`)

Правило залежностей: **domain** знає лише `contracts.py` і `dto`; конкретні класи інфраструктури та сторонніх
сервісів зв'язує один composition root — `bootstrap.py` ([ADR-0002](architecture/adr/0002-protocol-contracts-and-constructor-di.md)).

| Шар | Модуль | Відповідальність | Ключові класи / функції |
|---|---|---|---|
| Composition root | `bootstrap.py` | збирає граф об'єктів, стабільний фасад для тестів і демо | `build_application`, `quote`, `place_order`, `refund`, `invoice`, `sales_report` |
| Demo | `__main__.py` | демо-прогін `python -m shopflow` | — |
| Domain | `checkout_service.py` | координатор сценаріїв «оформити» / «повернути» | `CheckoutService` |
| Domain | `pricing_service.py` | ціна: валюта, знижка, ПДВ, доставка | `PricingService`, `estimate_shipping` |
| Domain | `inventory_service.py` | перевірка наявності і резерв складу | `InventoryService` |
| Domain | `payment_service.py` | оплата / повернення з антифродом | `PaymentService` |
| Domain | `notification_service.py` | e-mail з документом + SMS | `NotificationService` |
| Domain | `contracts.py` | 18 контрактів `typing.Protocol` (точки інверсії) | `PriceCalculator`, `PaymentProcessor`, `OrderRepository`, … |
| Domain | `errors.py` | доменні винятки | `OutOfStockError`, `PaymentDeclinedError`, `OrderNotFoundError`, `UnknownCustomerError` |
| DTO | `order_dto.py` | об'єкти перенесення даних | `OrderDTO`, `OrderLineDTO`, `CustomerDTO` |
| Infrastructure | `persistence.py` | SQLite-репозиторії | `SqliteOrderRepository`, `CustomerRepository`, `InventoryRepository` |
| Infrastructure | `payment_gateway.py` | sandbox-шлюз еквайрингу | `CardPaymentGateway`, `PaymentResult` |
| Infrastructure | `notifications.py` | sandbox-канали (outbox) | `EmailSender`, `SmsSender` |
| Infrastructure | `audit_log.py` | журнал бізнес-подій | `AuditLogger` |
| Third-party adapters | `pricing.py` | ПДВ, промокоди, курси валют | `TaxCalculator`, `DiscountEngine`, `CurrencyConverter` |
| Third-party adapters | `shipping.py` | тарифи доставки | `ShippingRateService` |
| Third-party adapters | `fraud.py` | антифрод-ліміти | `FraudChecker` |
| Third-party adapters | `invoice.py` | рахунки-фактури і кредит-ноти | `InvoiceRenderer` |
| Reporting | `sales_report.py` | звіт продажів (композиція) | `SalesReportExporter`, `SalesLedger` |
| Reporting | `table_renderer.py` | рендеринг таблиць | `TableRenderer` (контракт), `CsvTableRenderer` |
| Utils | `money.py` | банківське округлення до копійки | `money()` |

### 3.2 ooaudit і точки входу

| Компонент | Модуль | Відповідальність |
|---|---|---|
| Pipeline runner | `main.py` | один клік: сервер → скан → REST-звіт → топ-5 hotspots → сторінка Hotspots; `--strict` для CI |
| Server launcher | `metric_server.py` | лише сервер метрик (аналог `docker run sonarqube`); теж відновлює історію при старті |
| Scanner CLI | `sonar_scanner.py` | аналог `sonar-scanner`, параметри `-Dkey=value` |
| Client CLI | `fetch_metrics.py` | видобуток метрик через Web API, архів знімків `--snapshot` |
| Analyzer | `analysis.py` | AST-модель проєкту і `MetricsEngine`: CK (WMC, CBO, RFC, LCOM\*, LCOM4, DIT, NOC), MOOD, Лоренц–Кід, DSM |
| Scanner core | `scanner.py` | читає `sonar-project.properties`, запускає unittest, надсилає звіт |
| Store | `store.py` | `AnalysisStore`: збереження аналізів, міри файлів/каталогів/проєкту, New Code, Quality Gate |
| HTTP API | `server.py` | маршрутизація `api_<verb>_<path>`, автентифікація токеном, формат помилок SonarQube; `restore_archive()` при старті |
| Hotspots | `hotspots.py` | ризик-рейтинг `risk = WMC × CBO × (1 + LCOM*)`, рівні HIGH ≥ 300 / MEDIUM ≥ 100 / LOW, правила антипатернів (God Object, Inheritance Hell, Fragile base) |
| Dashboard | `dashboard.py` | HTML-сторінки: Overview, Hotspots, Coupling Matrix, Classes, Inheritance, Activity |
| REST client | `client.py` | `SonarApi`: GET/POST, збереження сирого JSON, таблиці |
| Utilities | `util.py` | `.properties` + змінні `SONAR_*`, `OOAUDIT_PORT` / `OOAUDIT_DATA_DIR`, git-метадані, запуск unittest |
| Doc gate | `tools/doc_audit.py` | Documentation as Code: метрики актуальності документації, структурні перевірки |

## 4. Послідовність аналізу

```mermaid
sequenceDiagram
  participant M as main.py
  participant S as Metric server :9000
  participant St as AnalysisStore
  participant Sc as Scanner
  participant C as REST client
  M->>S: старт (якщо не запущений)
  S->>St: завантажити OOAUDIT_DATA_DIR
  alt сховище порожнє
    S->>St: restore_archive(reports/analyses/*.json)
  end
  M->>S: очікування GET /api/system/status = UP
  M->>Sc: run_scan(): AST-зріз src + unittest
  Sc->>S: POST /api/ce/submit
  S->>St: зберегти аналіз, порахувати New Code і Quality Gate
  M->>C: fetch_all()
  C->>S: GET /api/measures/component, component_tree, qualitygates/project_status
  C-->>M: таблиці CK / MOOD + reports/json/latest/*.json
  M->>S: GET /api/ooaudit/hotspots?top=5
  M-->>M: топ-5 hotspots, відкрити /hotspots
```

## 5. Модель даних

### 5.1 ShopFlow (SQLite, `persistence.py`)

| Таблиця | Поля | Примітка |
|---|---|---|
| `customers` | `id` PK, `name`, `email`, `phone`, `country` | довідник клієнтів (seed у `bootstrap.py`) |
| `products` | `sku` PK, `title`, `price` (TEXT, Decimal), `qty` | склад; резерв зменшує `qty` |
| `orders` | `id` PK, `payload` (JSON `OrderDTO`), `status` | `NEW → PAID → REFUNDED` |

`OrderDTO`: `order_id`, `customer_id`, `ship_to`, `lines[OrderLineDTO(sku, quantity, unit_price)]`, `currency`,
`promo_code`, `subtotal`, `discount`, `tax`, `shipping`, `total`, `status`, `payment_ref`. Усі суми — `Decimal`.

### 5.2 ooaudit (JSON, `<OOAUDIT_DATA_DIR>/projects/<projectKey>/*.json`, типово `.metric-server/`)

| Поле аналізу | Зміст |
|---|---|
| `key`, `projectKey`, `date`, `label` | ідентифікатор, проєкт, час, мітка стану (BASELINE / FAIL / PASS / LOCAL / CI) |
| `revision`, `branch`, `commitMessage` | git-метадані HEAD на момент скану |
| `report` | сирий звіт сканера: `files`, `classes`, `mood`, `dsm`, `tests` |
| `measures` | обчислені міри для `project`, `files` (у т.ч. каталоги `DIR`) і `classes` |
| `newCode` | еталонний аналіз (останній BASELINE) і перелік нових/змінених класів |
| `qualityGate` | статус `OK`/`ERROR` і умови gate «Lab8 OO Design Way» |

Архівні копії аналізів зберігаються в git: `reports/analyses/*.json` (див. ISD, розділ «Резервне копіювання»).

## 6. API-контракти

### 6.1 Загальні правила Web API

* Базова адреса: `http://localhost:9000` (порт — параметр `--port`); формат відповідей — як у SonarQube Web API.
* Автентифікація: HTTP Basic (токен як логін, порожній пароль: `curl -u TOKEN: …`) або `Authorization: Bearer TOKEN`.
  Без токена — `401`.
  Публічні маршрути: `system/status`, `server/version`, `authentication/validate`.
* Помилка: `{"errors": [{"msg": "…"}]}` зі статусом `400` (невалідні параметри), `401` (немає токена),
  `404` (невідомий маршрут, компонент чи аналіз), `405` (POST на сторінку дашборду), `500` (внутрішня помилка).
* Компонент: `projectKey` → проєкт, `projectKey:шлях/до/каталогу` → `DIR`, `projectKey:шлях/файл.py` → `FIL`,
  `projectKey:шлях/файл.py::Клас` → `CLA`.

### 6.2 Маршрути

| Маршрут | Параметри | Відповідь |
|---|---|---|
| `GET /api/system/status` | — | `{"id": …, "version": …, "status": "UP"}` — health check |
| `GET /api/server/version` | — | `{"server": …, "version": …, "api": …}` |
| `GET /api/authentication/validate` | — | `{"valid": true}` або `{"valid": false}` |
| `POST /api/ce/submit` | `projectKey`; тіло — JSON-звіт сканера | `{"taskId", "projectId", "analysisId", "qualityGateStatus"}` |
| `GET /api/ce/task` | `id` | `{"task": {…}}` — статус обробки звіту |
| `GET /api/projects/search` | — | `components[]` з проєктами |
| `GET /api/metrics/search` | — | опис усіх метрик (ключ, назва, домен, тип, напрямок) |
| `GET /api/measures/component` | `component`, `metricKeys`, `additionalFields=metrics,period` | `component.measures[]` |
| `GET /api/measures/component_tree` | `component`, `metricKeys`, `qualifiers=DIR,FIL,CLA`, `s=metric`, `metricSort`, `asc` | `baseComponent`, `components[]`, `paging` |
| `GET /api/measures/search_history` | `component`, `metrics` | `measures[].history[]` по всіх аналізах |
| `GET /api/qualitygates/project_status` | `projectKey` або `analysisId` | `projectStatus.status`, `conditions[]`, `period` |
| `GET /api/project_analyses/search` | `project` | `analyses[]` (ключ, дата, мітка, ревізія) |
| `GET /api/ooaudit/dsm` | `project` | матриця зв'язності класів (`classes[]`, `matrix[i][j]`) |
| `GET /api/ooaudit/analysis` | `id` | повний збережений аналіз (для архіву в git) |
| `GET /api/ooaudit/hotspots` | `project`, `top=10`, `analysisId` | `{"analysisId", "formula", "hotspots": [{"key", "name", "path", "risk", "severity", "wmc", "cbo", "lcom", "findings"}]}` за спаданням `risk` |
| `POST /api/ooaudit/restore` | тіло — аналіз або масив аналізів | `{"restored": N, "total": M}` (ручний імпорт; при старті сервер відновлює архів сам) |

Веб-сторінки (без `/api`): `/projects`, `/dashboard?id=`, `/hotspots?id=`, `/matrix?id=`, `/classes?id=`, `/inheritance?id=`,
`/activity?id=`; параметр `analysis=` відкриває будь-який збережений стан.

### 6.3 Quality Gate «Lab8 OO Design Way»

Умова провалу (`ERROR`), якщо на New Code: `coupling_between_objects > 8`, `cohesion_in_methods > 0.2`, `dit > 2`,
`nmo > 0`; для всього проєкту: `test_errors > 0`, `test_failures > 0`. Аналіз з міткою BASELINE перевіряється повністю.

### 6.4 Контракт фасаду ShopFlow (для QA)

Поведінкові тести (`tests/`) працюють лише через `shopflow.bootstrap`, тому не залежать від внутрішньої структури:

| Функція | Поведінка | Винятки |
|---|---|---|
| `build_application(db_path=":memory:")` | граф об'єктів + демо-дані (4 клієнти, 5 товарів) | — |
| `quote(app, customer, items, ship_to, currency, promo)` | розрахунок без резерву і оплати | `UnknownCustomerError` |
| `place_order(...)` | ціна → перевірка складу → оплата → резерв → збереження → сповіщення; статус `PAID` | `OutOfStockError`, `PaymentDeclinedError` |
| `refund(app, order_id)` | повернення коштів і складу; статус `REFUNDED` | `OrderNotFoundError`; `ValueError`, якщо статус не `PAID` |
| `invoice(app, order_id)`, `sales_report(app, locale)` | документ / CSV-звіт оплачених замовлень | `OrderNotFoundError` |

## 7. Архітектурні рішення

| ADR | Рішення | Статус |
|---|---|---|
| [0001](architecture/adr/0001-local-sonarqube-compatible-metric-server.md) | власний сервер із SonarQube-сумісним Web API замість SonarQube у Docker | Accepted |
| [0002](architecture/adr/0002-protocol-contracts-and-constructor-di.md) | контракти `typing.Protocol` + впровадження через конструктор, композиція замість успадкування | Accepted |

Розгортання, змінні середовища, CI/CD, моніторинг і RTO/RPO — у [ISD](isd.md).
