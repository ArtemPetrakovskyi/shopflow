---
title: Стандарти коду
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [developer]
---

# Стандарти коду

Стандарти успадковано з ЛР№1 (статичний аналіз SonarQube у GitHub Actions на кожен push і pull request,
Quality Gate для нового коду) і посилено метриками ООП-дизайну з ЛР№8. Чому для метрик використовується власний
сервер, а не SonarQube, — [[0001-local-sonarqube-compatible-metric-server|ADR-0001]].

## Стиль Python

* PEP 8, довжина рядка до 120 символів; `from __future__ import annotations` у кожному модулі.
* Анотації типів для публічних функцій і методів; публічні класи й модулі мають docstring українською —
  з них генерується [Довідник коду](../reference/index.md).
* Лише стандартна бібліотека в `src/` і `ooaudit/` (нова залежність = новий ADR).
* Домен залежить тільки від контрактів `typing.Protocol` і DTO; конкретні класи зв'язує `bootstrap.py`
  ([[0002-protocol-contracts-and-constructor-di|ADR-0002]]).

## Quality Gates коду

| Gate | Умова провалу | Де |
|---|---|---|
| Unit-тести | хоча б один failure / error | `quality.yml`, «5. Unit tests» |
| ООП-дизайн (New Code) | CBO > 8, LCOM\* > 0.2, DIT > 2, NMO > 0 | `main.py --strict`, `quality.yml` |
| Паспорт проти коду | модуль, маршрут чи змінна не описані в SDD / ISD | `tools/doc_audit.py` |

## Коміти

[Conventional Commits](https://www.conventionalcommits.org/): `feat(api): …`, `fix(ooaudit): …`, `docs(kb): …`,
`ci(docs): …`; мітки `BASELINE` / `FAIL` / `PASS` у темі коміту використовує сканер ooaudit для історії аналізів.
