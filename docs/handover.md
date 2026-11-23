# Handover Package — ShopFlow + ooaudit

| Поле | Значення |
|---|---|
| Дата | 2026-11-23 |
| Стан репозиторію | коміт `c7e5740` (`docs(maintenance): restore documentation currency, PASS`) |
| Передає | Artem Petrakovskyi — власник коду і документації (Documentation Governance Manager) |
| Приймає | наступний власник / команда супроводу (вписується при передачі) |
| Вердикт | **Always Ready to Handover** (обґрунтування — §5) |

## 1. Реєстр документації

| Документ | Розташування | Тип | Категорія | Власник | Статус | Остання перевірка |
|---|---|---|---|---|---|---|
| README | `README.md` | продукт | експлуатаційна | Artem Petrakovskyi | Active | 2026-11-23 |
| SDD | `docs/sdd.md` | продукт | архітектурна | Artem Petrakovskyi | Active (v1.1) | 2026-11-23 |
| ISD | `docs/isd.md` | продукт | експлуатаційна | Artem Petrakovskyi | Active (v1.1) | 2026-11-23 |
| ADR-0001, ADR-0002 | `docs/architecture/adr/` | продукт | архітектурна | Artem Petrakovskyi | Accepted | 2026-11-23 |
| Docstrings | `src/shopflow/**`, `ooaudit/*.py` | продукт | технічна | Artem Petrakovskyi | Active | 2026-11-23 |
| Тести (виконувана специфікація) | `tests/` | продукт | технічна | Artem Petrakovskyi | Active, 17 тестів | 2026-11-23 |
| Конфігурації запуску | `sonar-project.properties`, `.run/`, `.github/workflows/quality.yml` | продукт | експлуатаційна | Artem Petrakovskyi | Active | 2026-11-23 |
| Приклади API | `curl_requests.ps1` | продукт | технічна | Artem Petrakovskyi | Active | 2026-11-23 |
| Матриця аудиторій | `docs/audience_matrix.md` | процес | експлуатаційна | Artem Petrakovskyi | Active, 5/5 аудиторій | 2026-11-23 |
| Регламент | `docs/maintenance.md` | процес | експлуатаційна | Artem Petrakovskyi | Active | 2026-11-23 |
| Аудит документації | `docs/audit/`, `docs/doc_registry.json`, `tools/doc_audit.py` | процес | експлуатаційна | Artem Petrakovskyi | Active, gate PASS | 2026-11-23 |
| Handover Package | `docs/handover.md` | процес | експлуатаційна | Artem Petrakovskyi | Active | 2026-11-23 |
| Postman-колекція | `postman_collection.json` | продукт | технічна | Artem Petrakovskyi | **Deprecated** (не оновлюється) | — |
| api-requests.http | — | продукт | технічна | — | **Deleted** 2026-11-23 | — |
| Архів аналізів, сирий JSON, логи, звіти ЛР8/ЛР9, git log | `reports/**`, Project Hub | процес | технічна / архітектурна | Artem Petrakovskyi | **Frozen** (історичний запис) | — |

Машинна версія реєстру — `docs/doc_registry.json`; актуальність перевіряє `python tools/doc_audit.py`.

## 2. Онбординг нового власника (≈ 1 година)

1. **Запустити** на чистому клоні: `python main.py` → `Quality Gate: PASSED`, сторінка *Hotspots* (README «Швидкий старт»).
2. **Прочитати будову і рішення**: [SDD](sdd.md) (C4, компоненти, API-контракти) → [ADR-0001](architecture/adr/0001-local-sonarqube-compatible-metric-server.md),
   [ADR-0002](architecture/adr/0002-protocol-contracts-and-constructor-di.md).
3. **Прочитати експлуатацію**: [ISD](isd.md) — середовища, змінні `OOAUDIT_*` / `SONAR_*`, порядок запуску, CI, RTO/RPO;
   виконати перевірку відновлення з ISD §8.
4. **Прийняти регламент**: [maintenance.md](maintenance.md) — вписати себе власником у таблицю §1, прийняти правило
   «зміна коду = зміна документації».
5. **Перша зміна під наглядом**: будь-яка дрібна зміна коду з оновленням документації → три зелені gates
   (`unittest`, `main.py --strict`, `tools/doc_audit.py`) → коміт.

## 3. Декларація Bus Factor

```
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
| Як додати маршрут API? | SDD §3.2, §6 + правило з maintenance.md §2 |
| Як відновити історію аналізів після збою? | ISD §5.3, §8 (RTO < 1 хв) |
| Де секрети і як їх задати? | ISD §3.1: лише `SONAR_TOKEN` у змінній середовища / GitHub Secrets; у документах значень немає |
| Що можна не підтримувати? | §1: Deprecated / Deleted / Frozen |

Ризик лишається, доки немає другого учасника: дія при передачі — призначити резервного власника в maintenance.md §1
і провести з ним крок 5 онбордингу.

## 4. Чекліст передачі (перевірено на чистому клоні, Python 3.12)

| Перевірка | Результат |
|---|---|
| `python -m unittest discover -s tests -t .` | OK, 17 тестів |
| `python main.py --no-serve --no-browser --strict` | `Server restored 6 archived analyses`, `Quality Gate: PASSED`, exit 0 |
| `python tools/doc_audit.py` | `DOCUMENTATION GATE: PASS` (0 прапорців, 0 провалених перевірок) |
| Повний цикл (тести + аудит + документаційний gate) | < 1 с |
| Кожна аудиторія має відповіді | 5 / 5 (docs/audience_matrix.md) |
| Секрети в документації | відсутні |
| Docker / `pip install` | не потрібні |

## 5. Вердикт

**Always Ready to Handover.** Систему можна передати без участі автора: документація покриває всі аудиторії,
актуальна на коміт `c7e5740` (зміна коду `62f2033` задокументована в тому самому циклі), має власника й цикли перегляду,
а її актуальність перевіряється автоматично в CI на кожен push — тому стан «готовий до передачі» підтримується
постійно, а не готується разово перед передачею.
