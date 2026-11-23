---
title: Аудит документації ЛР10 — базовий стан
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [archive]
---

# Documentation Currency Audit — 2026-11-23

HEAD `a14a7dd` · **FAIL**

| Документ | Тип | Категорія | Оновлено | Вік, дн | Коміти doc | Коміти code | Code після doc | Refs | Вердикт | Прапорці |
|---|---|---|---|---|---|---|---|---|---|---|
| README.md | product | operational | 2026-11-15 | 8 | 1 | 5 | 0 | 0 | update | OK |
| Docstrings src/shopflow | product | technical | 2026-11-15 | 8 | 5 | 0 | 0 | 0 | update | OK |
| Docstrings ooaudit (API) | product | technical | 2026-11-15 | 8 | 2 | 0 | 0 | 0 | update | OK |
| sonar-project.properties | product | operational | 2026-11-15 | 8 | 4 | 1 | 0 | 5 | update | OK |
| .run/*.run.xml (PyCharm) | product | operational | 2026-11-15 | 8 | 1 | 0 | 0 | 2 | update | OK |
| curl_requests.ps1 | product | technical | 2026-11-15 | 8 | 1 | 2 | 0 | 1 | update | OK |
| api-requests.http | product | technical | 2026-11-15 | 8 | 1 | 2 | 0 | 1 | update | DEAD:no consumer |
| postman_collection.json | product | technical | 2026-11-15 | 8 | 1 | 2 | 0 | 1 | update | DEAD:no consumer |
| tests/ (виконувана специфікація) | product | technical | 2026-11-15 | 8 | 2 | 0 | 0 | 10 | update | OK |
| reports/analyses (архів аналізів) | process | technical | 2026-11-15 | 8 | 1 | 0 | 0 | 7 | deprecated | OK |
| reports/json + reports/logs | process | technical | 2026-11-15 | 8 | 1 | 0 | 0 | 10 | deprecated | OK |
| Звіти ЛР8/ЛР9 (Project Hub, .docx) | process | architectural | — | — | 0 | 0 | 0 | 0 | deprecated | OK |
| Повідомлення комітів (git log) | process | technical | — | — | 0 | 0 | 0 | 0 | deprecated | OK |

| Перевірка | Результат | Деталі |
|---|---|---|
| SDD існує (docs/sdd.md) | FAIL |  |
| ISD існує (docs/isd.md) | FAIL |  |
| ADR ≥ 2 (docs/architecture/adr) | FAIL | 0 шт. |
| Регламент docs/maintenance.md існує | FAIL |  |
| Аудиторія «Новачок» покрита | FAIL | Як запустити проєкт локально?; Який шлях онбордингу? |
| Аудиторія «Розробники» покрита | FAIL | З якими компонентами взаємодіє мій модуль?; Чому прийнято саме такі рішення? |
| Аудиторія «QA» покрита | FAIL | Де описані контракти поведінки (API)?; Як запустити тести і Quality Gate? |
| Аудиторія «DevOps» покрита | FAIL | Як розгорнути і відкотити реліз?; Які середовища, змінні та RTO/RPO? |
| Аудиторія «Бізнес» покрита | FAIL | Що система робить і для кого? |
| Мертве посилання (Decay) | FAIL | src/shopflow/reporting/table_renderer.py: згадує неіснуючий клас BaseReportExporter |
| Мертве посилання (Decay) | FAIL | src/shopflow/reporting/table_renderer.py: згадує неіснуючий клас CsvReportExporter |
| Мертве посилання (Decay) | FAIL | src/shopflow/reporting/sales_report.py: згадує неіснуючий клас BaseReportExporter |
| Мертве посилання (Decay) | FAIL | src/shopflow/reporting/sales_report.py: згадує неіснуючий клас CsvReportExporter |
| Мертве посилання (Decay) | FAIL | src/shopflow/reporting/sales_report.py: згадує неіснуючий клас SalesCsvReportExporter |
| Мертве посилання (Decay) | FAIL | src/shopflow/domain/checkout_service.py: згадує неіснуючий клас OrderProcessor |
