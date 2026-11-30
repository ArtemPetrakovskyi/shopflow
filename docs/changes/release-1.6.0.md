---
title: Release Checklist 1.6.0 (go / no-go)
owner: Artem Petrakovskyi
status: in-review
review_date: 2027-02-28
tags: [ops, change]
---

# Release Checklist 1.6.0 (go / no-go)

Реліз: API **1.6.0** за [RFC-001](RFC-001.md), рішення [CCB-2026-11-30](CCB-2026-11-30.md) — погоджено з умовами.
Вікно: 2026-11-30, 08:00–08:30 UTC, стенд prod. Рішення «go» ухвалюється, лише якщо всі критерії мають статус «так».

| № | Критерій go / no-go | Доказ | Статус |
|---|---|---|---|
| 1 | Тести зелені: `quality` (unit + `main.py --strict`) і `docs` (markdownlint, Spectral, SLO spec, strict build, Schemathesis) на релізному коміті (У1) | посилання на прогони GitHub Actions | очікує |
| 2 | Регресійний тест «збій запису журналу не змінює відповідь» (У2) | `tests/test_telemetry.py` | очікує |
| 3 | Міграції перевірені на test-стенді: оновлення 1.5.1 → 1.6.0 і відкат (У3) | протокол репетиції | очікує |
| 4 | Повна резервна копія prod перед розгортанням (У3) | ім'я копії, sha256 | очікує |
| 5 | Документація і CHANGELOG оновлені — DoD «docs-or-don't-merge» (ЛР11) | changelog [1.6.0], openapi.yaml, SDD, ISD, ADR-0008 | очікує |
| 6 | Моніторинг і алерти налаштовані | `python tools/ops.py alerts` → `FIRING: 0`; проби працюють | очікує |
| 7 | Runbook відкату під руками | [RFC-001 §6](RFC-001.md#rollback), ISD §8.1–8.2 | очікує |
| 8 | Комунікація підготовлена (У4) | текст у `#ooaudit-status` | очікує |
| 9 | Бюджет помилок дозволяє зміну | `python tools/ops.py slo` → NORMAL | очікує |
