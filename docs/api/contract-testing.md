---
title: Контроль контракту
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [api, ops]
---

# Контроль контракту

Два рівні перевірки: **якість** самого контракту (Spectral) і **відповідність** контракту живому коду (Schemathesis).
Обидва працюють у конвеєрі документації; правило супроводу — [[documentation-maintenance|Супровід документації]].

## Spectral — якість контракту

Набір правил — `.spectral.yaml` (основа `spectral:oas`). Поріг: **0 errors**, у CI зупиняють і попередження.

| Правило | Що вимагає | Рівень |
|---|---|---|
| `operation-description`, `operation-description-not-empty` | кожна операція має description ≥ 20 символів | error |
| `schema-has-example` | кожна схема `components.schemas` має `example` | error |
| `error-responses-use-shared-error` | кожна відповідь 4xx / 5xx — `$ref` на спільні `components.responses` | error |
| `shared-error-responses-use-error-schema` | спільні відповіді про помилки мають схему `Error` | error |
| `every-operation-has-5xx` | кожна операція документує 500 | error |
| `semver-info-version` | `info.version` — SemVer | error |
| `oas3-valid-media-example`, `oas3-valid-schema-example` | приклади відповідають схемам | error |
| `info-license`, `license-url` | вимкнено: навчальний репозиторій без ліцензії, власник — `info.contact` | off |

```powershell
npm install -g @stoplight/spectral-cli
spectral lint docs/api/openapi.yaml --fail-severity=warn
```

## Schemathesis — дрейф між контрактом і кодом

Schemathesis генерує запити з контракту (приклади, граничні й невалідні значення, недекларовані методи) і перевіряє
відповіді запущеного сервера: статус-коди, схеми, типи вмісту, відмову на невалідні дані, автентифікацію.

```powershell
python metric_server.py                                    # термінал 1
schemathesis run docs/api/openapi.yaml --url http://localhost:9000 --auth "TOKEN:" --checks all
```

Розбіжність між задокументованим і фактичним форматом — **дефект документації або коду**; кожен знайдений випадок
фіксується тут і в [історії змін](../changelog.md).
