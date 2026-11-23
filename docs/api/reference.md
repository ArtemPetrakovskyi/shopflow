---
title: Інтерактивна довідка (Swagger UI)
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [api]
---

# Інтерактивна довідка (Swagger UI)

Сторінка **не копіює** специфікацію: Swagger UI рендерить файл [`openapi.yaml`](openapi.yaml) під час перегляду
(плагін `mkdocs-swagger-ui-tag`). Тому версія і формати відповідей тут фізично не можуть розійтися з контрактом,
а перейменування чи видалення файлу контракту зупиняє `mkdocs build --strict`.

**Try it out:** запустіть сервер (`python metric_server.py`), натисніть **Authorize** і введіть токен як *Username*
(пароль порожній), відкрийте операцію → **Try it out** → **Execute**. Сервер дозволяє запити з цього сайту через CORS.

<swagger-ui src="openapi.yaml"/>
