---
title: Аудит документації ЛР10 — FAIL
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [archive]
---

# Documentation Currency Audit — 2026-11-23

HEAD `62f2033` · **FAIL**

| Документ | Тип | Категорія | Оновлено | Вік, дн | Коміти doc | Коміти code | Code після doc | Refs | Вердикт | Прапорці |
|---|---|---|---|---|---|---|---|---|---|---|
| README.md | product | operational | 2026-11-23 | 0 | 3 | 7 | 1 | 8 | update | DRIFT:1 code commit(s) after doc |
| docs/sdd.md (SDD) | product | architectural | 2026-11-23 | 0 | 2 | 10 | 1 | 15 | update | DRIFT:1 code commit(s) after doc |
| docs/isd.md (ISD) | product | operational | 2026-11-23 | 0 | 2 | 7 | 1 | 11 | update | DRIFT:1 code commit(s) after doc |
| ADR-0001 metric server | product | architectural | 2026-11-23 | 0 | 1 | 0 | 0 | 4 | update | OK |
| ADR-0002 Protocol + DI | product | architectural | 2026-11-23 | 0 | 1 | 0 | 0 | 3 | update | OK |
| Docstrings src/shopflow | product | technical | 2026-11-23 | 0 | 6 | 0 | 0 | 0 | update | OK |
| Docstrings ooaudit (API) | product | technical | 2026-11-23 | 0 | 5 | 0 | 0 | 0 | update | OK |
| sonar-project.properties | product | operational | 2026-11-23 | 0 | 5 | 1 | 0 | 14 | update | OK |
| .run/*.run.xml (PyCharm) | product | operational | 2026-11-23 | 0 | 2 | 0 | 0 | 8 | update | OK |
| curl_requests.ps1 | product | technical | 2026-11-23 | 0 | 2 | 4 | 1 | 6 | update | DRIFT:1 code commit(s) after doc |
| api-requests.http | product | technical | — | — | 0 | 0 | 0 | 0 | delete | OK |
| postman_collection.json | product | technical | 2026-11-23 | 0 | 2 | 4 | 1 | 5 | deprecated | OK |
| tests/ (виконувана специфікація) | product | technical | 2026-11-23 | 0 | 4 | 0 | 0 | 17 | update | OK |
| reports/analyses (архів аналізів) | process | technical | 2026-11-23 | 0 | 2 | 0 | 0 | 14 | deprecated | OK |
| reports/json + reports/logs | process | technical | 2026-11-15 | 8 | 1 | 0 | 0 | 18 | deprecated | OK |
| Звіти ЛР8/ЛР9 (Project Hub, .docx) | process | architectural | — | — | 0 | 0 | 0 | 0 | deprecated | OK |
| Повідомлення комітів (git log) | process | technical | — | — | 0 | 0 | 0 | 0 | deprecated | OK |
| docs/audience_matrix.md | process | operational | 2026-11-23 | 0 | 1 | 0 | 0 | 3 | update | OK |
| .github/workflows/quality.yml (CI) | product | operational | 2026-11-23 | 0 | 1 | 0 | 0 | 4 | update | OK |
| Аудит документації (docs/audit) | process | operational | 2026-11-23 | 0 | 1 | 0 | 0 | 30 | update | OK |
| docs/maintenance.md (регламент) | process | operational | 2026-11-23 | 0 | 1 | 0 | 0 | 6 | update | OK |

| Перевірка | Результат | Деталі |
|---|---|---|
| SDD існує (docs/sdd.md) | PASS |  |
| ISD існує (docs/isd.md) | PASS |  |
| ADR ≥ 2 (docs/architecture/adr) | PASS | ADR: 2 |
| SDD посилається на ISD | PASS |  |
| SDD описує всі модулі | FAIL | hotspots.py |
| SDD описує всі HTTP-маршрути | FAIL | GET ooaudit_hotspots |
| ISD описує всі змінні середовища | FAIL | OOAUDIT_DATA_DIR, OOAUDIT_PORT |
| README описує змінні запуску | FAIL | OOAUDIT_DATA_DIR, OOAUDIT_PORT |
| Регламент docs/maintenance.md існує | PASS | документів: 15 |
| Кожен документ паспорта має власника і цикл | PASS | ok |
| Немає прострочених переглядів | PASS | ok |
| Аудиторія «Новачок» покрита | PASS | питань: 2 |
| Аудиторія «Розробники» покрита | PASS | питань: 2 |
| Аудиторія «QA» покрита | PASS | питань: 2 |
| Аудиторія «DevOps» покрита | PASS | питань: 2 |
| Аудиторія «Бізнес» покрита | PASS | питань: 1 |
