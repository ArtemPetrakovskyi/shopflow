---
title: Довідник коду (autodoc)
owner: Artem Petrakovskyi
status: published
review_date: 2027-05-22
tags: [api, developer]
---

# Довідник коду (autodoc)

Варіативний пункт для API-проєкту: статичний довідник Python-API, згенерований з docstring-ів рідної екосистеми
плагіном `mkdocstrings` (аналог Sphinx autodoc у MkDocs). Сторінки містять лише директиви `::: модуль` — текст
береться з коду під час кожної збірки, тому довідник не може застаріти відносно docstring-ів.

| Сторінка | Модулі |
|---|---|
| [ooaudit](ooaudit.md) | сервер Web API, ризик-рейтинг, сховище аналізів, REST-клієнт, утиліти |
| [ShopFlow](shopflow.md) | фасад `bootstrap`, контракти домену, сервіс оформлення замовлень, звіт продажів |

Мовні правила docstring-ів — [[code-standards|Стандарти коду]]; архітектурний контекст модулів — [[sdd|SDD]] §3.
