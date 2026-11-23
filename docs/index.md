---
title: Головна
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [ops]
hide: [navigation]
---

--8<-- "README.md:body"

## Як влаштована база знань

Документація живе в репозиторії поряд із кодом (Documentation as Code): кожна зміна проходить рев'ю власника
(`.github/CODEOWNERS`), лінтинг і strict-збірку. Чотири рівні піраміди відповідають на питання різних аудиторій;
факт описується **один раз** на своєму рівні, інші рівні на нього посилаються (Single Source of Truth).

```mermaid
flowchart TB
  L1["Рівень 1 · README<br/>що це і як запустити? — 5 хв"]
  L2["Рівень 2 · Developer Docs<br/>як приєднатися до розробки?"]
  L3["Рівень 3 · API Docs<br/>як інтегруватися? — openapi.yaml"]
  L4["Рівень 4 · Architecture Docs<br/>чому влаштовано саме так? — SDD, ISD, ADR"]
  L1 --> L2 --> L3 --> L4
```

| Рівень | Розділ | Аудиторія | Головні документи |
|---|---|---|---|
| 1 | ця сторінка (= `README.md`) | новачок, бізнес | призначення, швидкий старт |
| 2 | [Розробникам](developer/index.md) | розробники, QA | [CONTRIBUTING](developer/CONTRIBUTING.md), [Локальне середовище](developer/local-setup.md), [Стандарти коду](developer/code-standards.md) |
| 3 | [API](api/index.md) | інтегратори, QA | OpenAPI-контракт, Swagger UI, SDK |
| 4 | [Архітектура](architecture/index.md) | розробники, DevOps, архітектор | [SDD](architecture/sdd.md), [ISD](architecture/isd.md), [ADR](architecture/adr/index.md) |

Паспорт кожної сторінки — front matter (`owner`, `status`, `review_date`); дата останньої зміни внизу сторінки
береться з Git автоматично. Правила супроводу — [[documentation-maintenance|Супровід документації]];
вхід для нового учасника — [[CONTRIBUTING|CONTRIBUTING]], архітектурний паспорт — [[sdd|SDD]] і [[isd|ISD]].
