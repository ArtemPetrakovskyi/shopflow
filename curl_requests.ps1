# Приклади запитів до Web API (PowerShell, Windows 10/11). Спочатку: python metric_server.py.
# Контракт (джерело істини): docs/api/openapi.yaml, API 1.6.0. Звірено з контрактом: 2026-11-30.
$Token = "squ_lab8_7d3f9a2c41e85b06f1c4a9e2d7b30c58"
$Base  = "http://localhost:9000"
$Keys  = "class_complexity,wmc,coupling_between_objects,lcom4,cohesion_in_methods,rfc,dit"

# 1) curl.exe (вбудований у Windows 10/11; саме curl.exe, бо `curl` у PowerShell = Invoke-WebRequest)
curl.exe -s -u "${Token}:" "$Base/api/measures/component?component=shopflow-lab8:src/shopflow/domain/checkout_service.py&metricKeys=$Keys"
curl.exe -s -u "${Token}:" "$Base/api/measures/component?component=shopflow-lab8&metricKeys=mhf,ahf,mif,aif,pof,cof"
curl.exe -s -u "${Token}:" "$Base/api/qualitygates/project_status?projectKey=shopflow-lab8"
curl.exe -s -u "${Token}:" "$Base/api/ooaudit/hotspots?project=shopflow-lab8&top=5"
curl.exe -s -u "${Token}:" "$Base/api/ooaudit/sli?windowMinutes=60"          # SLI за годину (API 1.6.0, RFC-001)

# 2) Invoke-RestMethod (Basic-автентифікація токеном як логіном і порожнім паролем)
$Auth = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("${Token}:"))
$H = @{ Authorization = "Basic $Auth" }
$r = Invoke-RestMethod -Headers $H -Uri "$Base/api/measures/component_tree?component=shopflow-lab8&qualifiers=CLA&metricKeys=wmc,coupling_between_objects,cohesion_in_methods,dit,nmo&s=metric&metricSort=coupling_between_objects&asc=false&ps=10"
$r.components | ForEach-Object {
    $m = @{}; $_.measures | ForEach-Object { $m[$_.metric] = $_.value }
    [pscustomobject]@{ Class = $_.name; WMC = $m.wmc; CBO = $m.coupling_between_objects; LCOM = $m.cohesion_in_methods; DIT = $m.dit; NMO = $m.nmo }
} | Format-Table -AutoSize
