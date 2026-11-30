---
title: Клієнтський SDK
owner: Artem Petrakovskyi
status: published
review_date: 2027-02-21
tags: [api, developer]
---

# Клієнтський SDK (Python)

SDK генерується з контракту [[0007-api-first-openapi-contract|API-first]] — у репозиторії не зберігається
(`sdk-client/` у `.gitignore`), бо його єдине джерело — `docs/api/openapi.yaml`.

```powershell
pip install openapi-generator-cli          # обгортка з вбудованим openapi-generator.jar (потрібна Java 11+)
openapi-generator-cli generate -i docs/api/openapi.yaml -g python -o sdk-client `
    --package-name ooaudit_client --additional-properties=projectName=ooaudit-client,packageVersion=1.6.0
pip install -e sdk-client
python tools/sdk_smoke.py                   # виклики через SDK проти запущеного сервера
```

Результат генерації (OpenAPI Generator 7.27.0): пакет `ooaudit_client` — 5 класів API за тегами контракту
(`SystemApi`, `QualityGatesApi`, `MeasuresApi`, `AnalysesApi`, `OoauditApi`), 18 моделей pydantic зі схем
`components.schemas`, документація `sdk-client/docs/*.md` і тести-заготовки.

```python
import ooaudit_client

config = ooaudit_client.Configuration(host="http://localhost:9000", username=TOKEN, password="")
with ooaudit_client.ApiClient(config) as client:
    hot = ooaudit_client.OoauditApi(client).get_design_hotspots(project="shopflow-lab8", top=3)
    print([(h.name, h.risk, h.severity) for h in hot.hotspots])
```

Імена методів і параметрів беруться з `operationId` і `parameters` контракту: зміна контракту без перегенерації SDK
одразу видна як помилка типів у клієнтському коді.
