---
title: Матриця покриття аудиторій
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [architecture]
---

# Матриця покриття аудиторій

Пов'язані документи: [[sdd|SDD]] · [[isd|ISD]] · [[local-setup|Локальне середовище]] · [[CONTRIBUTING|CONTRIBUTING]].

Машинна версія — `docs/doc_registry.json` → `audience_matrix`; перевіряється `python tools/doc_audit.py`
(документ існує і містить розділ, що відповідає на питання). Стан «до» — аудит 2026-11-23 (`docs/archive/lab10-inventory.md`).

| Аудиторія | Ключові питання | Документ (розділ) | Статус до | Статус після |
|---|---|---|---|---|
| Новачок | Як запустити проєкт локально? | README.md → «Швидкий старт» | ❌ лише PyCharm, без вимог | ✅ |
| Новачок | Який шлях онбордингу? | Розробникам → «Онбординг» (`docs/developer/index.md`) | ❌ відсутній | ✅ |
| Розробники | З якими компонентами взаємодіє мій модуль? | docs/architecture/sdd.md → §2 C4, §3 компоненти | ❌ SDD відсутній | ✅ |
| Розробники | Чому прийнято саме такі рішення? | docs/architecture/adr/0001, 0002 | ❌ історія в docstring-ах | ✅ |
| QA | Де описані контракти поведінки (API)? | docs/architecture/sdd.md → «API-контракти» | ❌ неповний перелік у server.py | ✅ |
| QA | Як запустити тести і Quality Gate? | Локальне середовище → «Тести» (`docs/developer/local-setup.md`) | ❌ лише конфігурація PyCharm | ✅ |
| DevOps | Як розгорнути і відкотити реліз? | docs/architecture/isd.md → «Розгортання і відкат» | ❌ відсутнє | ✅ |
| DevOps | Які середовища, змінні та RTO/RPO? | docs/architecture/isd.md → §2–3, «RTO / RPO» | ❌ відсутнє | ✅ |
| Бізнес | Що система робить і для кого? | README.md → «Призначення» | ❌ README описував лабораторну | ✅ |
