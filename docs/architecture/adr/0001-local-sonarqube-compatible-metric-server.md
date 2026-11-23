---
title: ADR-0001. Власний сервер метрик із SonarQube-сумісним Web API
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [architecture, adr]
---

# ADR-0001. Власний сервер метрик із SonarQube-сумісним Web API замість SonarQube у Docker

| Поле | Значення |
|---|---|
| Номер | 0001 |
| Статус | **Accepted** |
| Дата рішення | 2026-11-15 (коміт `50cfb6e`) |
| Записано | 2026-11-23, ретроспективно під час аудиту документації |
| Автор / власник | Artem Petrakovskyi |
| Зачіпає | `ooaudit/*`, `metric_server.py`, `sonar_scanner.py`, `main.py`; [SDD §2–3](../sdd.md), [ISD §1, §5](../isd.md) |

## Контекст

Для контролю ООП-дизайну ShopFlow потрібні метрики CK (WMC, CBO, RFC, LCOM, DIT, NOC), MOOD (MHF, AHF, MIF, AIF,
POF, COF) і Лоренца–Кіда, отримані через REST (`api/measures/component`, `api/qualitygates/project_status`),
та Quality Gate на New Code. Обмеження:

* SonarQube не рахує CBO / RFC / LCOM / DIT для Python, а метрику `class_complexity` прибрано з сервера;
* Docker Desktop на Windows 11 потребує WSL2 / віртуалізації та ~2 ГБ RAM на контейнер SonarQube;
* розробник і перевіряльник мають запускати аудит у PyCharm «в один клік», без мережі та встановлення пакетів.

## Розглянуті альтернативи

| # | Варіант | Переваги | Недоліки |
|---|---|---|---|
| 1 | SonarQube Community у Docker + сторонні плагіни | «справжній» продукт | CK-метрик для Python немає; Docker, WSL2, плагіни не підтримуються в нових версіях |
| 2 | SonarCloud | без локальної інфраструктури | потрібні мережа, акаунт, публічний репозиторій; ті самі відсутні метрики |
| 3 | Скрипти radon / pylint без сервера | просто | немає Web API, історії аналізів, Quality Gate і дашборда; зовнішні залежності |
| 4 | **Власний сервер на stdlib із підмножиною SonarQube Web API** | ті самі URL і JSON, що в SonarQube; CK/MOOD/LK; без Docker і pip | треба самим підтримувати сумісність і коректність метрик |

## Рішення

Обрано варіант 4: пакет `ooaudit` (AST-аналізатор + `http.server` на порту 9000) реалізує підмножину
SonarQube Web API з тим самим форматом відповідей, токен-автентифікацією і Quality Gate «Lab8 OO Design Way».
Сканер повторює CLI `sonar-scanner` (`sonar-project.properties`, `-Dkey=value`, змінні `SONAR_HOST_URL` / `SONAR_TOKEN`).

## Наслідки

* **+** Запуск без Docker і залежностей: `python main.py` на Python 3.9+; CI — один job на `ubuntu-latest`.
* **+** Запити `curl` / Postman / клієнти SonarQube працюють без змін; можливий перехід на справжній SonarQube.
* **+** Історія аналізів архівується в git (`reports/analyses`) і відновлюється за < 1 с (RTO, [ISD §8](../isd.md)).
* **−** Це не SonarQube: лише 15 маршрутів (перелік — [SDD §6](../sdd.md)), без багатокористувацького доступу.
* **−** Коректність метрик — відповідальність команди (покривається тестами та звіркою з еталонними прикладами).
* **−** Сумісність з новими версіями Python треба перевіряти (див. коміт `fix(ooaudit): Python-version-independent class fingerprints`).
