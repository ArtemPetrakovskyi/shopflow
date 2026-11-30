---
title: Handover Package
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [ops, developer]
---

# Handover Package — ShopFlow + ooaudit

Пов'язані документи: [[sdd|SDD]] · [[isd|ISD]] · [[CONTRIBUTING|CONTRIBUTING]] · [[documentation-maintenance|Супровід документації]].

| Поле | Значення |
|---|---|
| Дата | 2026-11-23 |
| Стан репозиторію | коміт `c7e5740` (`docs(maintenance): restore documentation currency, PASS`); шляхи оновлено при міграції в базу знань MkDocs (ЛР11) |
| Передає | Artem Petrakovskyi — власник коду і документації (Documentation Governance Manager) |
| Приймає | наступний власник / команда супроводу (вписується при передачі) |
| Вердикт | **Always Ready to Handover** (обґрунтування — §5) |

## 1. Реєстр документації

| Документ | Розташування | Тип | Категорія | Власник | Статус | Остання перевірка |
|---|---|---|---|---|---|---|
| README | `README.md` | продукт | експлуатаційна | Artem Petrakovskyi | Active | 2026-11-23 |
| SDD | `docs/architecture/sdd.md` | продукт | архітектурна | Artem Petrakovskyi | Active (v1.1) | 2026-11-23 |
| ISD | `docs/architecture/isd.md` | продукт | експлуатаційна | Artem Petrakovskyi | Active (v1.1) | 2026-11-23 |
| ADR-0001…0006 | `docs/architecture/adr/` | продукт | архітектурна | Artem Petrakovskyi | журнал зі статусами Accepted / Superseded / Proposed | 2026-11-23 |
| Docstrings | `src/shopflow/**`, `ooaudit/*.py` | продукт | технічна | Artem Petrakovskyi | Active | 2026-11-23 |
| Тести (виконувана специфікація) | `tests/` | продукт | технічна | Artem Petrakovskyi | Active, 17 тестів | 2026-11-23 |
| Конфігурації запуску | `sonar-project.properties`, `.run/`, `.github/workflows/quality.yml` | продукт | експлуатаційна | Artem Petrakovskyi | Active | 2026-11-23 |
| Контракт API (SSOT) | `docs/api/openapi.yaml`, `.spectral.yaml` | продукт | технічна | Artem Petrakovskyi | Active, API 1.5.x | 2026-11-23 |
| Приклади API | `curl_requests.ps1` | продукт | технічна | Artem Petrakovskyi | Active | 2026-11-23 |
| Матриця аудиторій | `docs/architecture/audience-matrix.md` | процес | експлуатаційна | Artem Petrakovskyi | Active, 5/5 аудиторій | 2026-11-23 |
| Супровід документації | `docs/developer/documentation-maintenance.md` + front matter кожної сторінки | процес | експлуатаційна | Artem Petrakovskyi | Active | 2026-11-23 |
| Регламент ЛР10 | `docs/developer/maintenance.md` | процес | експлуатаційна | Artem Petrakovskyi | **Deprecated** (→ Супровід документації) | — |
| База знань (сайт) | `mkdocs.yml`, `docs/`, `.github/CODEOWNERS`; <https://artempetrakovskyi.github.io/shopflow/> | продукт | експлуатаційна | Artem Petrakovskyi | Active, знімок `docs-v1.0` | 2026-11-30 |
| Конвеєр документації | `.github/workflows/docs.yml` | продукт | експлуатаційна | Artem Petrakovskyi | Active, зелений | 2026-11-30 |
| Аудит документації | `docs/archive/`, `docs/doc_registry.json`, `tools/doc_audit.py` | процес | експлуатаційна | Artem Petrakovskyi | Active, gate PASS | 2026-11-23 |
| Handover Package | `docs/developer/handover.md` | процес | експлуатаційна | Artem Petrakovskyi | Active | 2026-11-23 |
| Postman-колекція | `postman_collection.json` | продукт | технічна | Artem Petrakovskyi | **Deprecated** (не оновлюється) | — |
| api-requests.http | — | продукт | технічна | — | **Deleted** 2026-11-23 | — |
| Архів аналізів, сирий JSON, логи, звіти ЛР8/ЛР9, git log | `reports/**`, Project Hub | процес | технічна / архітектурна | Artem Petrakovskyi | **Frozen** (історичний запис) | — |

Машинна версія реєстру — `docs/doc_registry.json`; актуальність перевіряє `python tools/doc_audit.py`.

## 2. Онбординг нового власника (≈ 1 година)

1. **Запустити** на чистому клоні: `python main.py` → `Quality Gate: PASSED`, сторінка *Hotspots* (README «Швидкий старт»).
2. **Прочитати будову і рішення**: [SDD](../architecture/sdd.md) (C4, компоненти, API-контракти) → [ADR-0001](../architecture/adr/0001-local-sonarqube-compatible-metric-server.md),
   [ADR-0002](../architecture/adr/0002-protocol-contracts-and-constructor-di.md).
3. **Прочитати експлуатацію**: [ISD](../architecture/isd.md) — середовища, змінні `OOAUDIT_*` / `SONAR_*`, порядок запуску, CI, RTO/RPO;
   виконати перевірку відновлення з ISD §8.
4. **Прийняти регламент**: [Супровід документації](documentation-maintenance.md) — вписати себе `owner` у front matter і `.github/CODEOWNERS`, прийняти правило
   «зміна коду = зміна документації».
5. **Перша зміна під наглядом**: будь-яка дрібна зміна коду з оновленням документації → три зелені gates
   (`unittest`, `main.py --strict`, `tools/doc_audit.py`) → коміт.

## 3. Декларація Bus Factor

```text
$ git shortlog -sn c7e5740
    16  Artem Petrakovskyi
```

**Bus Factor = 1**: усі 16 комітів коду й документації (і всі наступні) — одного автора. Знання, яке раніше існувало лише «в голові»,
винесено в репозиторій:

| Питання, яке задав би наступник | Де відповідь |
|---|---|
| Як запустити і що має вийти? | README «Швидкий старт» |
| Чому без Docker / чому `Protocol` + DI? | ADR-0001, ADR-0002 |
| Де пороги Quality Gate і як їх змінити? | SDD §6.3 (`ooaudit/store.py`, `GATE`) |
| Як додати маршрут API? | SDD §3.2, §6 + правило «зміна коду = зміна документації» |
| Як відновити історію аналізів після збою? | ISD §5.3, §8 (RTO < 1 хв) |
| Де секрети і як їх задати? | ISD §3.1: лише `SONAR_TOKEN` у змінній середовища / GitHub Secrets; у документах значень немає |
| Що можна не підтримувати? | §1: Deprecated / Deleted / Frozen |

Single points of knowledge за компонентами (оцінка ризику втрати знань і план усунення; «темні зони» —
місця, де аудит Завдання 1 знайшов Decay або де документації найменше):

| Компонент | Хто розуміє | Ризик | «Темна зона» | План усунення |
|---|---|---|---|---|
| `ooaudit/analysis.py` — формули CK / MOOD / LCOM\*, відбитки класів | 1 автор | **Високий** | граничні випадки формул (dunder-методи, Protocol як `implements`, агрегація max/sum) описані лише в коді | парне володіння: другий власник проходить код-рев'ю наступної зміни; винести формули й допущення в SDD-додаток «Метрики» |
| `ooaudit/store.py` — New Code, Quality Gate | 1 автор | **Середній** | вибір BASELINE-еталона, міграція хешів архіву (коміт `ccd9936`) | ADR-0003 «New Code від останнього BASELINE» при наступній зміні; тест на сумісність архіву |
| `tools/doc_audit.py` — Documentation gate | 1 автор | **Середній** | правила DRIFT / Decay і їх винятки (ADR як історія) | maintenance.md §2 уже описує правила; другий власник веде наступний повний аудит |
| `ooaudit/server.py`, `hotspots.py`, `dashboard.py` | 1 автор | Низький | — (контракт у SDD §6, приклади в `curl_requests.ps1`) | достатньо регламенту |
| `src/shopflow` (домен) | 1 автор | Низький | — (ADR-0002, SDD §3.1, 17 поведінкових тестів) | достатньо регламенту |
| CI, розгортання, відновлення | 1 автор | Низький | — (ISD §5–8, перевірено на чистому клоні) | достатньо регламенту |

Зв'язок з аудитом Завдання 1: усі знайдені тоді «темні зони» (історія рішень у docstring-ах, відсутні SDD/ISD/ADR,
неповний перелік API) закрито паспортом; лишаються зони високого / середнього ризику з таблиці вище.
Дія при передачі — призначити резервного власника в maintenance.md §1 і провести з ним крок 5 онбордингу.

## 4. Чекліст передачі (перевірено на чистому клоні, Python 3.12)

| Перевірка | Результат |
|---|---|
| `python -m unittest discover -s tests -t .` | OK, 17 тестів |
| `python main.py --no-serve --no-browser --strict` | `Server restored 6 archived analyses`, `Quality Gate: PASSED`, exit 0 |
| `python tools/doc_audit.py` | `DOCUMENTATION GATE: PASS` (0 прапорців, 0 провалених перевірок) |
| Повний цикл (тести + аудит + документаційний gate) | < 1 с |
| Кожна аудиторія має відповіді | 5 / 5 (docs/architecture/audience-matrix.md) |
| Секрети в документації | відсутні |
| Docker / `pip install` | не потрібні |

## 5. Вердикт

**Always Ready to Handover.** Систему можна передати без участі автора: документація покриває всі аудиторії,
актуальна на коміт `c7e5740` (зміна коду `62f2033` задокументована в тому самому циклі), має власника й цикли перегляду,
а її актуальність перевіряється автоматично в CI на кожен push — тому стан «готовий до передачі» підтримується
постійно, а не готується разово перед передачею.
