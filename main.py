"""Конвеєр аудиту ООП-дизайну «в один клік» (Run 'main' у PyCharm). Порядок запуску: docs/architecture/isd.md.

Що відбувається:
  1. піднімається сервер метрик із SonarQube-сумісним Web API на http://localhost:9000 (OOAUDIT_PORT)
     (якщо він ще не запущений окремо через metric_server.py);
  2. сервер сам відновлює історію аналізів із reports/analyses, якщо його сховище порожнє;
  3. сканер робить свіжий AST-зріз src/ + запускає unit-тести і відправляє звіт (POST /api/ce/submit);
  4. REST-клієнт витягує CK / MOOD / Lorenz-Kidd метрики через GET /api/measures/*,
     зберігає сирі JSON у reports/json/latest/ і друкує зведені таблиці та вердикт;
  5. друкується топ-5 design hotspots і відкривається сторінка Hotspots дашборда
     (а також Overview, Coupling Matrix, Classes, Inheritance, Activity).

Параметри:  --no-browser  --no-serve  --no-tests  --strict (CI)  --label PASS  --snapshot NAME  --port 9000
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
import webbrowser
from pathlib import Path

from ooaudit.client import SonarApi, archive_latest, fetch_all
from ooaudit.scanner import run_scan
from ooaudit.server import start_in_background
from ooaudit.util import DEFAULT_TOKEN, data_dir, default_port, force_utf8_stdout, read_properties

ROOT = Path(__file__).resolve().parent


def server_is_up(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/system/status", timeout=2) as resp:
            return json.loads(resp.read().decode()).get("status") == "UP"
    except Exception:  # noqa: BLE001 - будь-яка помилка = сервер недоступний
        return False


def print_hotspots(api: SonarApi, project: str, top: int = 5) -> None:
    _u, status, _raw, data = api.get("/api/ooaudit/hotspots", project=project, top=top)
    if status != 200:
        return
    print(f"\n=== Top {top} design hotspots, risk = {data['formula']} ===")
    for h in data["hotspots"]:
        print(f"  {h['risk']:>8.1f}  {h['severity']:<6}  {h['name']:<24} WMC={h['wmc']:<3} CBO={h['cbo']:<3} "
              f"LCOM*={h['lcom']:.2f}  {'; '.join(h['findings'])}")


def main() -> None:
    force_utf8_stdout()
    parser = argparse.ArgumentParser(description="ShopFlow OO-design audit pipeline (CK & MOOD)")
    parser.add_argument("--port", type=int, default=default_port())
    parser.add_argument("--label", help="BASELINE | FAIL | PASS (default: from git commit message)")
    parser.add_argument("--snapshot", help="archive results into reports/json/<NAME> and reports/analyses")
    parser.add_argument("--no-serve", action="store_true", help="exit after the report instead of serving")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-tests", action="store_true")
    parser.add_argument("--strict", action="store_true", help="exit code 1 if the Quality Gate fails (CI)")
    args = parser.parse_args()

    props = read_properties(ROOT / "sonar-project.properties")
    project = props["sonar.projectKey"]
    token = props.get("sonar.token", DEFAULT_TOKEN)
    base = f"http://localhost:{args.port}"
    props["sonar.host.url"] = base

    own_server = None
    if server_is_up(base):
        print(f"[main] Metric server already running at {base}")
    else:
        try:
            own_server = start_in_background("127.0.0.1", args.port, data_dir(ROOT), token,
                                             archive_dir=ROOT / "reports" / "analyses")
        except OSError as exc:
            raise SystemExit(f"[main] Port {args.port} is busy ({exc}). Run: python main.py --port 9100")
        for _ in range(50):
            if server_is_up(base):
                break
            time.sleep(0.1)
        print(f"[main] Metric server started at {base} (SonarQube Web API-compatible, no Docker)")
        if own_server.restored:
            print(f"[main] Server restored {own_server.restored} archived analyses (Baseline/FAIL/PASS history)")

    api = SonarApi(base, token)

    print("[main] Running scanner (sonar-scanner equivalent)...")
    print()
    result = run_scan(ROOT, {"sonar.host.url": base}, label=args.label, run_tests=not args.no_tests)

    out_dir = ROOT / "reports" / "json" / (args.snapshot or "latest")
    key_files = [(role, props[k]) for role, k in (("Core Domain", "audit.coreDomain"),
                                                   ("Infrastructure", "audit.infrastructure"),
                                                   ("Utility/DTO", "audit.dto")) if props.get(k)]
    fetch_all(api, project, key_files, out_dir)

    if args.snapshot:
        archive_latest(api, project, ROOT, args.snapshot)
    print_hotspots(api, project)

    dashboard = f"{base}/hotspots?id={project}"
    print()
    print(f"[main] Raw JSON responses saved to: {out_dir.relative_to(ROOT)}")
    print(f"[main] Hotspots:        {dashboard}")
    print(f"[main] Overview:        {base}/dashboard?id={project}")
    print(f"[main] Coupling Matrix: {base}/matrix?id={project}")
    if args.strict and result["qualityGateStatus"] != "OK":
        print("[main] Quality Gate FAILED -> exit code 1 (--strict)")
        raise SystemExit(1)
    if args.no_serve or own_server is None:
        return
    if not args.no_browser:
        webbrowser.open(dashboard)
    print("[main] Server keeps running for the dashboard - press Ctrl+C (or Stop in PyCharm) to exit.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        own_server.shutdown()
        print("\n[main] Stopped.")


if __name__ == "__main__":
    main()
