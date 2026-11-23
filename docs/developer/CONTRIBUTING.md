---
title: Внесок у проєкт (CONTRIBUTING)
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [developer]
---

# Внесок у проєкт

Як підготувати середовище — [[local-setup|Локальне середовище]]; які правила стилю діють — [[code-standards|Стандарти коду]].

## Потік роботи

1. Гілка від `main`: `feat/<коротко>`, `fix/<коротко>`, `docs/<коротко>`.
2. Зміна коду **разом** із документацією, яку вона зачіпає (таблиця відповідності —
   [[documentation-maintenance|Супровід документації]]).
3. Локально: unit-тести, `python main.py --no-serve --no-browser --strict`, `mkdocs build --strict`.
4. Pull request у `main` з описом «що і чому»; CI має бути зеленим.
5. Рев'ю: зміни в `docs/`, `README.md`, `mkdocs.yml`, контракті API і workflow документації потребують схвалення
   власника з `.github/CODEOWNERS` — без нього PR фізично не зливається.

## Повідомлення комітів

Формат Conventional Commits: `тип(область): опис`. Типи: `feat`, `fix`, `refactor`, `docs`, `ci`, `test`.
Для документації: `docs(kb)` — база знань, `docs(api)` — контракт, `docs(adr)` — архітектурні рішення.

## Архітектурні рішення

Нове значуще рішення — новий ADR у `docs/architecture/adr/` зі статусом `Proposed`; після рев'ю — `Accepted`.
Прийняті ADR не редагуються: якщо рішення змінюється, створюється новий ADR, а старий отримує лише статус
`Superseded by ADR-XXXX` ([журнал рішень](../architecture/adr/index.md)).
