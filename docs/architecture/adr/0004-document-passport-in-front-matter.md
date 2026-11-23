---
title: ADR-0004. Паспорт документа у front matter
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [architecture, adr]
---

# ADR-0004. Паспорт документа (owner / status / review_date) — у front matter самого документа

| Поле | Значення |
|---|---|
| Номер | 0004 |
| Статус | **Accepted** (замінює [ADR-0003](0003-review-cycles-in-maintenance-table.md)) |
| Дата рішення | 2026-11-23 |
| Автор / власник | Artem Petrakovskyi |
| Зачіпає | усі `*.md` у `docs/` і `README.md`, `tools/review_audit.py`, `tools/doc_audit.py`, [Супровід документації](../../developer/documentation-maintenance.md) |

## Контекст

[[0003-review-cycles-in-maintenance-table|ADR-0003]] тримав дати перегляду в окремій таблиці. Під час міграції
в MkDocs (ЛР11) кожна сторінка отримує власний YAML-паспорт, а сайт уміє показувати статус сторінки. Дві копії дати
(таблиця + сторінка) суперечать принципу Single Source of Truth.

## Розглянуті альтернативи

| # | Варіант | Чому ні / так |
|---|---|---|
| 1 | Лишити таблицю `maintenance.md` | дата відокремлена від документа, дублюється з front matter |
| 2 | Генерувати таблицю з front matter | зберігає дві форми, але джерело одне — можливо пізніше як звіт |
| 3 | **Front matter кожного документа — єдине джерело; таблицю позначити deprecated** | дата змінюється в тому самому коміті, що й документ |

## Рішення

Кожен Markdown-документ має front matter `owner`, `status` (`draft / in-review / published / deprecated`),
`review_date`, `tags`. `tools/review_audit.py` у CI порівнює `review_date` з поточною датою і перелічує прострочені
сторінки; застарілі сторінки отримують `status: deprecated` і `superseded_by`. `docs/developer/maintenance.md`
переведено у `deprecated`.

## Наслідки

* **+** Одне джерело істини для паспорта; рев'ю документа і його дати — в одному pull request.
* **+** Той самий паспорт читають MkDocs (статус, теги), Obsidian (властивості, теги графа) і CI.
* **−** Загальний огляд регламенту тепер — звіт скрипта, а не готова таблиця.
