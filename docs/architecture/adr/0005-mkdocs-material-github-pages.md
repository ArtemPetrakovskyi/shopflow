---
title: ADR-0005. MkDocs Material + GitHub Pages як платформа бази знань
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [architecture, adr, ops]
---

# ADR-0005. База знань — MkDocs Material із публікацією на GitHub Pages

| Поле | Значення |
|---|---|
| Номер | 0005 |
| Статус | **Accepted** |
| Дата рішення | 2026-11-23 |
| Автор / власник | Artem Petrakovskyi |
| Зачіпає | `mkdocs.yml`, `docs/`, `requirements-docs.txt`, `.github/workflows/docs.yml`, [ISD](../isd.md) §6 |

## Контекст

Після ЛР10 документація — Markdown у репозиторії, який читають лише на GitHub. Потрібні навігація за пірамідою
(README → Developer → API → Architecture), пошук, рендеринг C4-діаграм Mermaid, інтерактивна довідка API, дата
останньої зміни кожної сторінки з Git і збірка, що падає на дефектах документації.

## Розглянуті альтернативи

| # | Варіант | Переваги | Недоліки |
|---|---|---|---|
| 1 | Лишити Markdown на GitHub | нуль інструментів | немає навігації, пошуку, strict-контролю |
| 2 | Sphinx + Read the Docs | autodoc «з коробки» | reStructuredText, окремий хостинг |
| 3 | Docusaurus | React-екосистема | Node-стек, чужий для Python-проєкту |
| 4 | **MkDocs Material + GitHub Pages** | Markdown, `--strict`, плагіни mermaid2 / git-revision-date / swagger-ui-tag / mkdocstrings, безкоштовний хостинг | Python-залежності лише для документації |

## Рішення

MkDocs Material, мова `uk`, плагіни `search`, `tags`, `roamlinks`, `mermaid2` (Mermaid 11 вендорено в
`docs/assets/javascripts` — збірка не залежить від CDN), `git-revision-date-localized`, `swagger-ui-tag`,
`mkdocstrings`. Збірка `mkdocs build --strict` у GitHub Actions; публікація — GitHub Pages
(<https://artempetrakovskyi.github.io/shopflow/>).

## Наслідки

* **+** Дефект документації (мертве посилання, сторінка поза nav) зупиняє доставку — Exit Code 1.
* **+** Wikilinks з Obsidian і теги front matter працюють і в графі знань, і на сайті.
* **−** Залежності документації (`requirements-docs.txt`) окремі від stdlib-коду; версії зафіксовано.
