---
title: Історія змін
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-28
tags: [developer]
---

# Історія змін

Формат — [Keep a Changelog](https://keepachangelog.com/uk/1.1.0/), версії — [SemVer](https://semver.org/lang/uk/).
Версія API = `info.version` контракту OpenAPI = `ooaudit.__version__`. Кожен pull request, що змінює публічну
поведінку, додає рядок у розділ «Unreleased» ([[CONTRIBUTING|CONTRIBUTING]]).

## [Unreleased]

_Поки порожньо._

## [1.6.0] — 2026-11-30

Зміна за [RFC-001](changes/RFC-001.md), рішення [CCB-2026-11-30](changes/CCB-2026-11-30.md) — погоджено з умовами.

### Added

- Журнал запитів сервера `access.jsonl` (час UTC, метод, маршрут без query-рядка, статус, тривалість у мс), змінна
  `OOAUDIT_ACCESS_LOG`, ротація після 10 МБ; збій запису не змінює відповідь клієнту
  ([ADR-0008](architecture/adr/0008-request-log-as-sli-source.md)).
- Маршрут `GET /api/ooaudit/sli?windowMinutes=` — SLI за вікно: `availability`, `latency` (частка < 300 мс, p95),
  `analyses`; схеми `SliResponse`, `SliRatio`, `SliLatency` у контракті.
- Конвеєр документації `.github/workflows/docs.yml`: markdownlint → Spectral → аудит `review_date` → doc_audit →
  `mkdocs build --strict` → contract-тест Schemathesis → деплой на GitHub Pages; щотижневий прогін за розкладом.
- Чек-лист «docs-or-don't-merge» у CONTRIBUTING, таблиця Definition of Done у README.
- Експлуатаційний пакет (ЛР12): runbook [RB-001](runbooks/RB-001.md) з каталогом із 4 алертів, контракт рівня послуг
  `docs/slo.yaml` (3 SLI, SLO, SLA, бюджет помилок і політика витрачання), розділи ISD §8–10 (розгортання,
  оновлення з міграціями, порядок відновлення, RTO 30 хв / RPO 1 год, політика резервного копіювання 3-2-1, restore drill).
- `tools/ops.py`: синтетичні проби, стан алертів, звіт SLO, зашифровані повні й інкрементні копії, відновлення
  ланцюжка зі звіркою sha256, restore drill з виміром RTO; стадія `SLO spec check` у конвеєрі `docs`.

### Changed

- Documentation gate (`doc_audit.py`) перенесено з конвеєра `quality` в `docs`.
- Дії GitHub Actions оновлено до версій на Node 24 (checkout v5, setup-python v6, setup-node v5,
  upload-pages-artifact v5, deploy-pages v5): прибрано попередження про застарілий Node 20.

### Fixed

- Мертве посилання `api/migration-v2.md` на сторінці «Рівень 3 · API» (краш-тест «не збирається — не їде»):
  strict-збірка зупинила деплой, посилання замінено на політику версій.

### Міграції

- Немає: формат сховища аналізів не змінюється, з'являється лише новий файл журналу. Відкат на 1.5.1 — без дій із
  даними (1.5.1 ігнорує `access.jsonl`), ISD §8.2.

## [1.5.1] — 2026-11-23

### Fixed

Розбіжності контракту і коду, знайдені contract-тестом Schemathesis і перевіркою «Try it out»:

- `GET /api/ooaudit/hotspots?top=abc` повертав **500** (`int("abc")`) → тепер **400**; `top` поза 1..100 → 400;
  без `project` → 400.
- `GET /api/project_analyses/search` без `project` повертав **200** з порожнім списком → тепер **400**.
- `GET /api/qualitygates/project_status` без параметрів повертав **404** → тепер **400**; `projectKey` обов'язковий,
  `analysisId` має належати проєкту.
- Методи, не описані в контракті (PUT, DELETE, TRACE, QUERY, POST на GET-маршрут), повертали **501 HTML** або 404 →
  тепер **405** у форматі `Error` із заголовком `Allow`.

## [1.5.0] — 2026-11-23

### Added

- API-first контракт `docs/api/openapi.yaml` (OpenAPI 3.0.3) для 5 маршрутів, зокрема `GET /api/ooaudit/hotspots`;
  правила Spectral `.spectral.yaml`; інтерактивна довідка Swagger UI; Python SDK через OpenAPI Generator;
  довідник коду з docstring-ів (mkdocstrings); ADR-0007.
- CORS для браузерних клієнтів (`OOAUDIT_CORS_ORIGINS`), preflight `OPTIONS`.
- `GET /api/system/status` повертає версію API 1.5.0 (= `info.version` контракту).

- База знань Documentation as Code: піраміда README → Developer → API → Architecture на MkDocs Material,
  паспорти front matter (`owner`, `status`, `review_date`), `.github/CODEOWNERS`, граф знань Obsidian.
- ADR-0003…0006; ADR-0003 замінено ADR-0004 (паспорт у front matter).
- `tools/review_audit.py` — аудит `review_date` за паспортами.

### Deprecated

- `docs/developer/maintenance.md` (таблиця регламенту ЛР10) → [Супровід документації](developer/documentation-maintenance.md).

## [1.4.2] — 2026-11-23

### Added

- `GET /api/ooaudit/hotspots`, сторінка Hotspots, змінні `OOAUDIT_PORT` / `OOAUDIT_DATA_DIR`; сервер сам відновлює
  історію аналізів при старті (ЛР10).
- Архітектурний паспорт SDD / ISD / ADR-0001, ADR-0002, Documentation gate `tools/doc_audit.py` (ЛР10).

### Fixed

- Відбитки класів для New Code не залежать від версії Python (3.11–3.13).

## [1.4.0] — 2026-11-15

### Added

- Сервер метрик CK / MOOD / Лоренц–Кід із SonarQube-сумісним Web API, сканер, дашборд, Quality Gate (ЛР8).
