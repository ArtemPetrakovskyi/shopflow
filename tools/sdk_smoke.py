"""Smoke-тест згенерованого SDK (sdk-client) проти запущеного сервера метрик: та сама модель даних, що й у контракті.

    openapi-generator-cli generate -i docs/api/openapi.yaml -g python -o sdk-client --package-name ooaudit_client
    pip install -e sdk-client
    python tools/sdk_smoke.py              # сервер: python metric_server.py
"""
import os

import ooaudit_client
from ooaudit_client.rest import ApiException

TOKEN = os.environ.get("SONAR_TOKEN", "squ_lab8_7d3f9a2c41e85b06f1c4a9e2d7b30c58")
config = ooaudit_client.Configuration(host="http://localhost:9000", username=TOKEN, password="")

with ooaudit_client.ApiClient(config) as client:
    status = ooaudit_client.SystemApi(client).get_system_status()
    print(f"system/status        -> {status.status}, API version {status.version}")
    gate = ooaudit_client.QualityGatesApi(client).get_quality_gate_status(project_key="shopflow-lab8")
    print(f"quality gate         -> {gate.project_status.status} ({len(gate.project_status.conditions)} conditions)")
    hot = ooaudit_client.OoauditApi(client).get_design_hotspots(project="shopflow-lab8", top=3)
    for h in hot.hotspots:
        print(f"hotspot              -> {h.risk:7.1f} {h.severity:<6} {h.name}")
    try:
        ooaudit_client.MeasuresApi(client).get_component_measures(component="unknown", metric_keys="wmc")
    except ApiException as exc:
        print(f"unknown component    -> HTTP {exc.status} {exc.body}")
