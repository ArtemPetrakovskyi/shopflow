---
title: ShopFlow + ooaudit
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [ops]
related: ["[[docs/index]]", "[[CONTRIBUTING]]", "[[sdd]]", "[[isd]]"]   # властивість Obsidian: зв'язки графа знань
---

<!-- --8<-- [start:body] -->
# ShopFlow + ooaudit

[![docs](https://github.com/ArtemPetrakovskyi/shopflow/actions/workflows/docs.yml/badge.svg)](https://github.com/ArtemPetrakovskyi/shopflow/actions/workflows/docs.yml)
[![quality](https://github.com/ArtemPetrakovskyi/shopflow/actions/workflows/quality.yml/badge.svg)](https://github.com/ArtemPetrakovskyi/shopflow/actions/workflows/quality.yml)

Сервіс обробки замовлень **ShopFlow** і платформа **ooaudit**, яка на кожну зміну вимірює якість ООП-дизайну
(CK, MOOD, Лоренц–Кід) і не пропускає зміни, що погіршують зв'язність. Python 3.9+, лише стандартна бібліотека:
**без Docker і без `pip install`**.

## Призначення

**Що робить.** ShopFlow рахує ціну замовлення (валюта, промокод, ПДВ, доставка), резервує склад, проводить оплату
з антифрод-перевіркою, робить повернення, надсилає e-mail і SMS, формує CSV-звіт продажів. ooaudit — «рентген» коду
ShopFlow: SonarQube-сумісний Web API, дашборд, Quality Gate і ризик-рейтинг класів (Hotspots).

**Для кого.** Команда розробки — щоб безпечно змінювати код; власник продукту — щоб бачити, що система лишається
підтримуваною і де зосереджено технічний ризик.

## Швидкий старт

```powershell
git clone https://github.com/ArtemPetrakovskyi/shopflow.git
cd shopflow
python main.py
```

За ~1 с піднімається сервер метрик <http://localhost:9000>, виконується скан із тестами, друкується
`Quality Gate: PASSED` і відкривається сторінка **Hotspots**. У PyCharm: `File → Open…` → конфігурація
**«1. Lab8 - full audit (main.py)»**.

## База знань

Сайт документації: **<https://artempetrakovskyi.github.io/shopflow/>** (джерело — каталог `docs/`, збирається
MkDocs Material у CI і публікується на GitHub Pages).

| Рівень | Питання | Розділ |
|---|---|---|
| 1 · README | що це і як запустити? | цей файл |
| 2 · Developer Docs | як приєднатися до розробки? | [Розробникам](https://artempetrakovskyi.github.io/shopflow/developer/) — `docs/developer/` |
| 3 · API Docs | як інтегруватися? | [API](https://artempetrakovskyi.github.io/shopflow/api/) — `docs/api/` |
| 4 · Architecture Docs | чому система влаштована саме так? | [Архітектура](https://artempetrakovskyi.github.io/shopflow/architecture/) — SDD, ISD, ADR |

## Definition of Done документації

Pull request, що змінює публічну поведінку, не зливається без оновлених `docs/`, `docs/api/openapi.yaml` і
`docs/changelog.md` (чек-лист «docs-or-don't-merge» — у
[CONTRIBUTING](https://artempetrakovskyi.github.io/shopflow/developer/CONTRIBUTING/)). Конвеєр
`.github/workflows/docs.yml` перевіряє:

| Що перевіряється | Інструмент | Умова проходження |
|---|---|---|
| Контракти API | Spectral (`.spectral.yaml`) | 0 errors, 0 warnings |
| Відповідність контракту коду | Schemathesis проти запущеного сервера | 0 failures |
| Розмітка | markdownlint-cli2 (`.markdownlint-cli2.yaml`) | 0 помилок |
| Посилання і навігація | `mkdocs build --strict` | 0 попереджень, інакше Exit Code 1 |
| Актуальність | `review_date` у front matter (`tools/review_audit.py`) | перелік прострочених сторінок у кожному прогоні й щотижня |
| Паспорт проти коду | `tools/doc_audit.py` | `DOCUMENTATION GATE: PASS` |

Власник коду і документації — **Artem Petrakovskyi**. Звірено з кодом (`main.py`, швидкий старт): 2026-11-23.
<!-- --8<-- [end:body] -->
