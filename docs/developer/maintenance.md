---
title: Регламент підтримки документації (ЛР10)
owner: Artem Petrakovskyi
status: deprecated
superseded_by: developer/documentation-maintenance.md
review_date: 2027-05-22
tags: [developer, archive]
---

!!! warning "Сторінка застаріла (deprecated)"
    **Актуальний документ: [Супровід документації](documentation-maintenance.md).**
    Таблиця регламенту нижче була джерелом дат перегляду в ЛР10. З ЛР11 власник, статус і дата перегляду
    зберігаються у front matter кожного документа ([ADR-0004](../architecture/adr/0004-document-passport-in-front-matter.md)),
    а прострочені сторінки перелічує конвеєр документації. Сторінку збережено як історичний запис.

# Регламент підтримки документації

Власник регламенту — Documentation Governance Manager **Artem Petrakovskyi**. Регламент виконується автоматично:
`python tools/doc_audit.py` (локально, конфігурація PyCharm «7. Documentation audit», і в CI на кожен push / PR)
читає таблицю нижче й валить збірку, якщо перегляд прострочено.

## 1. Реєстр регламенту

| Документ | Власник | Цикл перегляду | Остання перевірка | Категорія | Позачерговий перегляд, якщо змінюється |
|---|---|---|---|---|---|
| README.md | Artem Petrakovskyi | 90 днів | 2026-11-23 | експлуатаційна | точки входу (`main.py`, `metric_server.py`, …), змінні, `.run/` |
| docs/sdd.md (SDD) | Artem Petrakovskyi | 180 днів | 2026-11-23 | архітектурна | `src/shopflow/**`, `ooaudit/**`: модулі, класи, маршрути API, модель даних |
| docs/isd.md (ISD) | Artem Petrakovskyi | 90 днів | 2026-11-23 | експлуатаційна | порядок запуску, змінні середовища, сховища, CI/CD, бекап |
| ADR-0001 metric server | Artem Petrakovskyi | 180 днів | 2026-11-23 | архітектурна | рішення переглядається → новий ADR, цей отримує `Superseded` |
| ADR-0002 Protocol + DI | Artem Petrakovskyi | 180 днів | 2026-11-23 | архітектурна | правило залежностей домену |
| Docstrings src/shopflow | Artem Petrakovskyi | 180 днів | 2026-11-23 | технічна | разом із кодом класу (той самий коміт) |
| Docstrings ooaudit (API) | Artem Petrakovskyi | 180 днів | 2026-11-23 | технічна | разом із кодом модуля |
| sonar-project.properties | Artem Petrakovskyi | 90 днів | 2026-11-23 | експлуатаційна | ключові файли архітектури, параметри сканера |
| `.run/*.run.xml (PyCharm)` | Artem Petrakovskyi | 90 днів | 2026-11-23 | експлуатаційна | нові точки входу / параметри |
| curl_requests.ps1 | Artem Petrakovskyi | 90 днів | 2026-11-23 | технічна | маршрути Web API |
| tests/ (виконувана специфікація) | Artem Petrakovskyi | 180 днів | 2026-11-23 | технічна | поведінка фасаду `shopflow.bootstrap` |
| docs/audience_matrix.md | Artem Petrakovskyi | 90 днів | 2026-11-23 | експлуатаційна | нова аудиторія / нове питання |
| .github/workflows/quality.yml (CI) | Artem Petrakovskyi | 90 днів | 2026-11-23 | експлуатаційна | стадії і gates конвеєра |
| Аудит документації (docs/audit) | Artem Petrakovskyi | 90 днів | 2026-11-23 | експлуатаційна (процес) | кожен повний аудит |
| docs/maintenance.md (регламент) | Artem Petrakovskyi | 180 днів | 2026-11-23 | експлуатаційна (процес) | новий документ у реєстрі, зміна циклів |
| docs/handover.md (Handover Package) | Artem Petrakovskyi | 90 днів | 2026-11-23 | експлуатаційна (процес) | зміна власника, нового документа, Bus Factor |

Заморожені артефакти (документація процесу, не переглядаються й не редагуються): `reports/analyses`,
`reports/json`, `reports/logs`, звіти ЛР8 / ЛР9, повідомлення комітів. `postman_collection.json` — **deprecated**;
`api-requests.http` — видалено 2026-11-23.

## 2. Правило «зміна коду = зміна документації»

Коміт (PR), що змінює код, вважається завершеним (Definition of Done), лише якщо **в ньому ж** оновлено документи,
які описують змінене:

| Зміна в коді | Оновити в тому самому коміті |
|---|---|
| новий / перейменований / видалений модуль чи клас у `src/shopflow`, `ooaudit` | SDD §3 (компоненти), docstring модуля |
| новий або змінений маршрут Web API (`ooaudit/server.py`) | SDD «API-контракти», `curl_requests.ps1` |
| нова змінна середовища або параметр запуску | ISD §3, README «Конфігурація» |
| зміна порядку запуску, сховища, відновлення (`main.py`, `metric_server.py`, `store.py`) | ISD §4–5, §8; SDD §4 (послідовність) |
| нова видима користувачу можливість | README «Призначення» / «Швидкий старт» |
| стадія або gate CI (`.github/workflows`) | ISD §6, README «Тести» |
| архітектурне рішення | новий ADR (`Proposed → Accepted`); старий лише отримує статус `Superseded by …` |

Якщо зміна не впливає на зміст документа, автор однаково звіряє його з кодом і оновлює рядок «Звірено з кодом»
(шапка SDD / ISD, розділ «Власник» у README) — свідома перевірка замість мовчання.

Контроль — Documentation gate у CI: прапорець `DRIFT` (коміт коду після останнього оновлення документа), відсутні
в SDD / ISD / README модулі, маршрути чи змінні, мертві посилання на класи, прогалини аудиторій, прострочений перегляд.

## 3. Цикли перегляду

* **Експлуатаційна** документація (README, ISD, конфігурації запуску, CI) — **кожні 90 днів**: найшвидше
  розходиться з реальністю (порти, змінні, порядок запуску).
* **Архітектурна** (SDD, ADR) — **кожні 180 днів**: змінюється разом з архітектурою, але рідше.
* **Технічна** (docstrings, тести, приклади API) — разом із кодом; повний перегляд кожні 180 днів.

Процедура перегляду: `python tools/doc_audit.py` → прочитати документ поряд із кодом (для README — пройти
«Швидкий старт» на чистому клоні, для ISD — процедуру відновлення §8) → виправити → оновити дату в таблиці §1
і рядок «Звірено з кодом» → коміт `docs(maintenance): review <документ>`.

Прострочений перегляд → Documentation gate = FAIL. Перевірити наперед: `python tools/doc_audit.py --today 2027-03-01`.

## 4. Журнал переглядів

| Дата | Документ | Причина | Коміт |
|---|---|---|---|
| 2026-11-23 | усі документи паспорта | первинне створення / інвентаризація | `af04727`, `4b2147b`, `c73ce56` |
| 2026-11-23 | README.md, docs/sdd.md (SDD), docs/isd.md (ISD), curl_requests.ps1, docstrings `main.py` / `server.py` | позачерговий: `DRIFT` після коду Hotspots, `OOAUDIT_*`, автовідновлення історії сервером (`62f2033`) | `docs(maintenance): restore documentation currency, PASS` |
| 2026-11-23 | docs/handover.md (Handover Package) | створення пакета передачі, вердикт Always Ready to Handover | `docs(handover): …` |
| 2026-11-23 | ADR-0001 metric server | відкат правки з `c7e5740`: ADR не переписуються заднім числом (лише статус `Superseded`) | `docs(architecture): …` |
| 2026-11-23 | docs/sdd.md (SDD), docs/handover.md | позачерговий: «Взаємодіє з» і посилання на ISD для кожного компонента; Bus Factor за компонентами | `docs(architecture): …` |
