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

## Протокол перевірки дрейфу (2026-11-23)

Перший прогін проти API 1.5.0 (`--max-examples 60 --seed 42`): 307 тестів, **9 унікальних розбіжностей**;
вручну через «Try it out» додатково знайдено `top=abc → 500`.

| # | Що знайдено | Перевірка Schemathesis | Було | Виправлення (API 1.5.1) |
|---|---|---|---|---|
| 1 | `GET /api/project_analyses/search` без обов'язкового `project` | ST201 Schema-violating request accepted | 200, порожній список | 400 `Error` |
| 2 | `TRACE`, `PUT`, `QUERY`… на будь-який маршрут | ST101 Server error, ST204 Wrong response to undeclared method | 501, HTML-сторінка | 405 `Error` + `Allow` |
| 3 | `POST` на GET-маршрут | ST204 | 404 «Unknown url» | 405 `Error` + `Allow` |
| 4 | `GET /api/ooaudit/hotspots?top=abc` (Try it out) | — | 500 `ValueError` | 400; `top` поза 1..100 → 400 |
| 5 | `GET /api/qualitygates/project_status` без параметрів | ST202 після першого виправлення | 404 | `projectKey` обов'язковий у контракті й коді → 400 |

Повторний прогін проти API 1.5.1: **365 тестів, 0 розбіжностей** (фази Examples, Coverage, Fuzzing); контрольний
прогін із 200 прикладами на операцію — 925 тестів, 0 розбіжностей. Модульний тест `tests/test_openapi_contract.py`
додатково звіряє `info.version` з `ooaudit.__version__` і наявність обробника для кожного маршруту контракту.

Після додавання маршруту `GET /api/ooaudit/sli` (API 1.6.0, [RFC-001](../changes/RFC-001.md)) прогін проти шести
операцій: **448 тестів, 0 розбіжностей**.
