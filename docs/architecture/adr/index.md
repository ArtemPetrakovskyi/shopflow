---
title: Журнал архітектурних рішень (ADR)
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [architecture, adr]
---

# Журнал архітектурних рішень (ADR)

Канон: наскрізна нумерація `ADR-0001…`, статуси **Proposed → Accepted → Superseded**, повна незмінюваність —
прийнятий запис не редагується; нове рішення = новий запис, а старий отримує лише статус `Superseded by ADR-XXXX`.
Як подати нове рішення — [[CONTRIBUTING|CONTRIBUTING]]. Рішення стосуються компонентів, описаних у [[sdd|SDD]]
та [[isd|ISD]].

| № | Рішення | Статус | Дата | Зв'язок |
|---|---|---|---|---|
| [ADR-0001](0001-local-sonarqube-compatible-metric-server.md) | власний сервер із SonarQube-сумісним Web API замість SonarQube у Docker | Accepted | 2026-11-15 | — |
| [ADR-0002](0002-protocol-contracts-and-constructor-di.md) | контракти `typing.Protocol` + DI, композиція замість успадкування | Accepted | 2026-11-15 | — |
| [ADR-0003](0003-review-cycles-in-maintenance-table.md) | цикли перегляду документації — таблиця в `maintenance.md` | **Superseded** | 2026-11-23 | замінено ADR-0004 |
| [ADR-0004](0004-document-passport-in-front-matter.md) | паспорт документа у front matter (owner / status / review_date) | Accepted | 2026-11-23 | замінює ADR-0003 |
| [ADR-0005](0005-mkdocs-material-github-pages.md) | база знань — MkDocs Material + GitHub Pages | Accepted | 2026-11-23 | — |
| [ADR-0006](0006-versioned-site-with-mike.md) | кілька версій сайту через `mike` | **Proposed** | 2026-11-23 | — |
| [ADR-0007](0007-api-first-openapi-contract.md) | API-first: `openapi.yaml` — єдине джерело довідки, SDK і contract-тестів | Accepted | 2026-11-23 | — |
| [ADR-0008](0008-request-log-as-sli-source.md) | журнал запитів JSONL як джерело серверних SLI (RFC-001) | Accepted | 2026-11-30 | — |

Під час міграції бази знань у `docs/architecture/adr/` (ЛР11) в ADR-0001/0002 змінено лише відносні шляхи посилань
і додано front matter; текст рішень не змінювався.
