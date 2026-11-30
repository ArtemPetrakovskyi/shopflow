---
title: Рівень 3 · API
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-28
tags: [api]
---

# Рівень 3 · API

**Питання рівня:** як інтегруватися з ooaudit? Підхід — **API-first**: спершу машинно-читний контракт
[`openapi.yaml`](openapi.yaml) (OpenAPI 3.0.3, версія API за SemVer), з нього — усе інше
([[0007-api-first-openapi-contract|ADR-0007]]):

```mermaid
flowchart LR
  C["docs/api/openapi.yaml<br/>єдине джерело істини"] --> UI["Swagger UI<br/>(рендер на сайті)"]
  C --> SDK["Python SDK<br/>OpenAPI Generator"]
  C --> L["Spectral<br/>лінтинг контракту"]
  C --> T["Schemathesis<br/>contract-тест живого API"]
  T -. дрейф .-> CODE["ooaudit/server.py"]
```

| Документ | Для чого |
|---|---|
| [Інтерактивна довідка (Swagger UI)](reference.md) | переглянути маршрути, схеми й виконати «Try it out» проти локального сервера |
| [Клієнтський SDK](sdk.md) | згенерувати і використати Python-клієнт |
| [Контроль контракту](contract-testing.md) | правила Spectral, contract-тест Schemathesis, знайдені розбіжності |
| [Довідник коду (autodoc)](../reference/index.md) | Python-API пакетів `ooaudit` і `shopflow`, згенерований з docstring-ів |

## Основне для інтеграції

* **Базова адреса:** `http://localhost:9000` (порт — `--port` або `OOAUDIT_PORT`).
* **Автентифікація:** HTTP Basic, токен як ім'я користувача, пароль порожній (`curl -u TOKEN: …`). Публічний лише
  `GET /api/system/status`.
* **Помилки:** одна схема `Error` для всіх маршрутів — `{"errors": [{"msg": "…"}]}`, коди 400 / 401 / 404 / 500.
* **Браузерні клієнти:** CORS дозволено для origins зі змінної `OOAUDIT_CORS_ORIGINS` (за замовчуванням — локальний
  `mkdocs serve` і сайт документації на GitHub Pages).
* **Версія:** `info.version` контракту = `GET /api/system/status → version` = `ooaudit.__version__`; несумісна зміна
  = новий MAJOR і запис у [історії змін](../changelog.md).

Контракт охоплює шість маршрутів, якими користуються інтегратори й експлуатація (з API 1.6.0 — `GET /api/ooaudit/sli`,
SLI сервера за вікно, [RFC-001](../changes/RFC-001.md)); повний перелік 17 маршрутів — у [[sdd|SDD]], розділ «API-контракти».
Політика версій API — SemVer у [історії змін](../changelog.md); довідка для кількох версій API одночасно —
пропозиція [[0006-versioned-site-with-mike|ADR-0006]].
