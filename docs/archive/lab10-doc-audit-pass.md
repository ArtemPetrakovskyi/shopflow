---
title: Аудит документації ЛР10 — PASS
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [archive]
---

# Documentation Currency Audit — 2026-11-23

HEAD `c7e5740` · **PASS**

| Документ | Тип | Категорія | Оновлено | Вік, дн | Коміти doc | Коміти code | Code після doc | Refs | Вердикт | Прапорці |
|---|---|---|---|---|---|---|---|---|---|---|
| README.md | product | operational | 2026-11-23 | 0 | 4 | 8 | 0 | 9 | update | OK |
| docs/sdd.md (SDD) | product | architectural | 2026-11-23 | 0 | 3 | 11 | 0 | 16 | update | OK |
| docs/isd.md (ISD) | product | operational | 2026-11-23 | 0 | 3 | 8 | 0 | 12 | update | OK |
| ADR-0001 metric server | product | architectural | 2026-11-23 | 0 | 2 | 0 | 0 | 4 | update | OK |
| ADR-0002 Protocol + DI | product | architectural | 2026-11-23 | 0 | 1 | 0 | 0 | 3 | update | OK |
| Docstrings src/shopflow | product | technical | 2026-11-23 | 0 | 6 | 0 | 0 | 0 | update | OK |
| Docstrings ooaudit (API) | product | technical | 2026-11-23 | 0 | 6 | 0 | 0 | 0 | update | OK |
| sonar-project.properties | product | operational | 2026-11-23 | 0 | 5 | 1 | 0 | 15 | update | OK |
| .run/*.run.xml (PyCharm) | product | operational | 2026-11-23 | 0 | 2 | 0 | 0 | 9 | update | OK |
| curl_requests.ps1 | product | technical | 2026-11-23 | 0 | 3 | 5 | 0 | 7 | update | OK |
| api-requests.http | product | technical | — | — | 0 | 0 | 0 | 0 | delete | OK |
| postman_collection.json | product | technical | 2026-11-23 | 0 | 2 | 5 | 2 | 6 | deprecated | OK |
| tests/ (виконувана специфікація) | product | technical | 2026-11-23 | 0 | 4 | 0 | 0 | 18 | update | OK |
| reports/analyses (архів аналізів) | process | technical | 2026-11-23 | 0 | 2 | 0 | 0 | 15 | deprecated | OK |
| reports/json + reports/logs | process | technical | 2026-11-15 | 8 | 1 | 0 | 0 | 19 | deprecated | OK |
| Звіти ЛР8/ЛР9 (Project Hub, .docx) | process | architectural | — | — | 0 | 0 | 0 | 0 | deprecated | OK |
| Повідомлення комітів (git log) | process | technical | — | — | 0 | 0 | 0 | 0 | deprecated | OK |
| docs/audience_matrix.md | process | operational | 2026-11-23 | 0 | 1 | 0 | 0 | 4 | update | OK |
| .github/workflows/quality.yml (CI) | product | operational | 2026-11-23 | 0 | 1 | 0 | 0 | 5 | update | OK |
| Аудит документації (docs/audit) | process | operational | 2026-11-23 | 0 | 2 | 0 | 0 | 32 | update | OK |
| docs/maintenance.md (регламент) | process | operational | 2026-11-23 | 0 | 2 | 0 | 0 | 7 | update | OK |

| Перевірка | Результат | Деталі |
|---|---|---|
| SDD існує (docs/sdd.md) | PASS |  |
| ISD існує (docs/isd.md) | PASS |  |
| ADR ≥ 2 (docs/architecture/adr) | PASS | ADR: 2 |
| SDD посилається на ISD | PASS |  |
| SDD описує всі модулі | PASS | модулів: 33 |
| SDD описує всі HTTP-маршрути | PASS | маршрутів: 16 |
| ISD описує всі змінні середовища | PASS | змінних: 4 |
| README описує змінні запуску | PASS | ok |
| Регламент docs/maintenance.md існує | PASS | документів: 15 |
| Кожен документ паспорта має власника і цикл | PASS | ok |
| Немає прострочених переглядів | PASS | ok |
| Аудиторія «Новачок» покрита | PASS | питань: 2 |
| Аудиторія «Розробники» покрита | PASS | питань: 2 |
| Аудиторія «QA» покрита | PASS | питань: 2 |
| Аудиторія «DevOps» покрита | PASS | питань: 2 |
| Аудиторія «Бізнес» покрита | PASS | питань: 1 |
