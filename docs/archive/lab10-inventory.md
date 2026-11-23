---
title: Інвентаризація документації (ЛР10)
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [archive]
---

# Інвентаризаційний аудит документації ShopFlow (2026-11-23)

Ролі: Documentation Governance Manager — Artem Petrakovskyi. Інструмент: Git CLI + `tools/doc_audit.py`
(машинний реєстр — `docs/doc_registry.json`). Об'єкт: репозиторій `shopflow-lab8` (сервіс ShopFlow + платформа метрик ooaudit).

## 1. Інвентаризаційний реєстр

| Назва документа | Розташування | Тип | Категорія | Цільова аудиторія | Не покриває | Власник |
|---|---|---|---|---|---|---|
| README.md | корінь | продукт | експлуатаційна | розробники, новачок | бізнес, DevOps, QA | Artem Petrakovskyi |
| Docstrings `src/shopflow` | код домену | продукт | технічна | розробники | QA, бізнес | Artem Petrakovskyi |
| Docstrings `ooaudit` (опис API) | `ooaudit/*.py` | продукт | технічна | розробники, QA | DevOps, бізнес | Artem Petrakovskyi |
| sonar-project.properties | корінь | продукт | експлуатаційна | DevOps, розробники | бізнес, QA | Artem Petrakovskyi |
| PyCharm Run Configurations | `.run/*.run.xml` | продукт | експлуатаційна | новачок, розробники | DevOps, бізнес | Artem Petrakovskyi |
| curl_requests.ps1 | корінь | продукт | технічна | QA, розробники | бізнес | Artem Petrakovskyi |
| api-requests.http | корінь | продукт | технічна | QA | усі інші | Artem Petrakovskyi |
| postman_collection.json | корінь | продукт | технічна | QA | усі інші | Artem Petrakovskyi |
| tests/ (виконувана специфікація) | `tests/` | продукт | технічна | QA, розробники | бізнес, DevOps | Artem Petrakovskyi |
| Архів аналізів | `reports/analyses` | процес | технічна | QA, бізнес (викладач) | DevOps | Artem Petrakovskyi |
| Сирі JSON + логи тестів | `reports/json`, `reports/logs` | процес | технічна | бізнес (викладач), QA | розробники, DevOps | Artem Petrakovskyi |
| Звіти ЛР8/ЛР9 | Project Hub (.docx) | процес | архітектурна | бізнес (викладач) | розробники, DevOps, QA | Artem Petrakovskyi |
| Повідомлення комітів | `git log` | процес | технічна | розробники | бізнес, QA, DevOps | Artem Petrakovskyi |
| Описи задач трекера | — | процес | — | — | усі | — (трекер не ведеться; задачі — в умовах ЛР) |
| **Відсутні:** SDD, ISD, ADR, опис CI/CD і відкату | — | — | архітектурна / експлуатаційна | — | розробники, QA, DevOps, бізнес | — |

## 2. Лог метрик актуальності (Git CLI, Git Bash)

```
$ git log -1 --format=%cs -- README.md                                    -> 2026-11-15 (вік 8 днів)
$ git log -1 --format=%cs -- curl_requests.ps1 api-requests.http postman_collection.json -> 2026-11-15
$ git log --oneline -- src/shopflow/domain | wc -l                         -> 2
$ git log --oneline -- src/shopflow/reporting | wc -l                      -> 3
$ git log --oneline -- ooaudit | wc -l                                     -> 2
$ git log --oneline -- README.md | wc -l                                   -> 1
$ git log --oneline -- docs | wc -l                                        -> 0
$ git grep -l -F api-requests.http -- . ':!reports'                       -> README.md (лише згадка)
$ git grep -n -E "OrderProcessor|SalesCsvReportExporter" -- src           -> 3 збіги у docstrings
```

Повна таблиця метрик для кожного артефакта: `docs/audit/doc_audit_baseline.md` (`python tools/doc_audit.py`).
Висновок: за **Last Updated Age** документи «свіжі» (8 днів < 90), за **Code-Doc Change Ratio** поріг 20 не досягнуто
(5 комітів коду entry-point'ів на 1 коміт README; 2 коміти домену на 0 архітектурних документів). Тож вікові
метрики самі по собі гниття не виявляють, а **структурні перевірки** (мертві посилання, прогалини аудиторій) — виявляють.

## 3. Діагноз антипатернів

**Documentation Decay** (документ описує неіснуючу систему):
1. `src/shopflow/domain/checkout_service.py` — docstring посилається на клас `OrderProcessor`, видалений у коміті `cffe07d`.
2. `src/shopflow/reporting/sales_report.py`, `table_renderer.py` — згадують `SalesCsvReportExporter`, `CsvReportExporter`,
   `BaseReportExporter`, видалені в `3537aed`; історія рішень змішана з описом поточної поведінки.
3. `ooaudit/server.py` — перелік ендпоінтів не згадує підтримку каталогів (`qualifier=DIR`), додану в `a14a7dd`.
4. `README.md` — описує лабораторну роботу («ЛР №8 — …»), а не систему: немає призначення, швидкого старту поза PyCharm,
   розгортання та відкату; `sonar-project.properties` посилається на «ЛР №6», якої в репозиторії немає.

**Dead Documentation** (документ без споживача):
1. `api-requests.http` — потребує HTTP-клієнта PyCharm Professional; жодного разу не виконувався (усі запити ЛР8 зроблено
   через `curl.exe` і `fetch_metrics.py`); дублює `curl_requests.ps1`.
2. `postman_collection.json` — не імпортувався й не запускався; дублює `curl_requests.ps1`.

## 4. Матриця вердиктів

| Артефакт | Вердикт | Обґрунтування / дія (Завдання 2) |
|---|---|---|
| README.md | **оновити** | призначення, швидкий старт, онбординг, тести; прибрати лабораторний контекст |
| Docstrings `src/shopflow` | **оновити** | прибрати посилання на видалені класи; історію рішень перенести в ADR |
| Docstrings `ooaudit` | **оновити** | повний перелік API — у SDD, docstring посилається на SDD |
| sonar-project.properties | **оновити** | прибрати посилання на неіснуючу «ЛР №6» |
| `.run/*.run.xml`, curl_requests.ps1, tests/ | **оновити** (підтримувати) | живі експлуатаційні/технічні документи — під регламент |
| api-requests.http | **видалити** | Dead Documentation, дубль |
| postman_collection.json | **deprecated** | Dead Documentation; лишається лише для відтворення ЛР8 |
| reports/**, звіти ЛР8/ЛР9, повідомлення комітів | **deprecated** (заморожений архів) | документація процесу: історичний запис, не редагується |
| SDD, ISD, ADR (відсутні) | **створити** | Завдання 2 |
