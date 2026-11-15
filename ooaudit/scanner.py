"""Сканер (аналог sonar-scanner): читає sonar-project.properties, будує AST-зріз,
запускає unit-тести, відправляє звіт на сервер через POST /api/ce/submit."""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, Optional

from ooaudit import __version__
from ooaudit.analysis import analyze
from ooaudit.store import now_iso
from ooaudit.util import DEFAULT_TOKEN, git_info, label_from_subject, read_properties, run_unit_tests


class ScannerLog:
    def __init__(self, sink: Callable[[str], None] = print) -> None:
        self.sink = sink

    def __call__(self, msg: str, level: str = "INFO") -> None:
        stamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.sink(f"{stamp} {level:<5} {msg}")


def run_scan(root: Path, overrides: Optional[Dict[str, str]] = None, label: Optional[str] = None,
             run_tests: bool = True, sink: Callable[[str], None] = print) -> dict:
    started = time.time()
    log = ScannerLog(sink)
    props_file = root / "sonar-project.properties"
    props = read_properties(props_file)
    props.update(overrides or {})
    host = props.get("sonar.host.url", "http://localhost:9000").rstrip("/")
    token = props.get("sonar.token") or props.get("sonar.login") or DEFAULT_TOKEN
    key = props.get("sonar.projectKey", root.name)
    sources = props.get("sonar.sources", "src")
    tests_dir = props.get("sonar.tests", "tests")

    log(f"ooaudit-scanner {__version__} (sonar-scanner compatible CLI)")
    log(f"Project root configuration file: {props_file.name}")
    log(f"Analyzing on {host} ({props.get('sonar.projectName', key)})")
    log(f"Source paths: {sources}  |  Test paths: {tests_dir}")
    git = git_info(root)
    if git["revision"]:
        log(f"SCM revision ID '{git['revision']}' on branch '{git['branch']}'")
    label = label or props.get("sonar.analysis.label") or label_from_subject(git["subject"])
    log(f"Analysis label: {label}")

    log("Sensor Python AST Indexer [ooaudit]")
    report = analyze(root, [s.strip() for s in sources.split(",")],
                     [e.strip() for e in props.get("sonar.exclusions", "").split(",") if e.strip()])
    for err in report["parseErrors"]:
        log(f"Unable to parse file: {err}", "WARN")
    log(f"{len(report['files'])} source files indexed, {len(report['classes'])} classes found")
    log("Sensor CK Metrics Sensor (WMC, DIT, NOC, CBO, RFC, LCOM*, LCOM4) [ooaudit]")
    log("Sensor Lorenz-Kidd Inheritance Sensor (PIM, NMO, NMA, NMI, SIX) [ooaudit]")
    log("Sensor MOOD Sensor (MHF, AHF, MIF, AIF, POF, COF) [ooaudit]")
    log("Sensor Coupling Matrix (DSM) Sensor [ooaudit]")

    tests = None
    if run_tests and (root / tests_dir).exists():
        log(f"Sensor Python Unittest Report Sensor -> python -m unittest discover -s {tests_dir}")
        tests = run_unit_tests(root, tests_dir, sources)
        status = "OK" if tests["errors"] + tests["failures"] == 0 else "FAILED"
        log(f"Tests: {tests['tests']} run, {tests['failures']} failures, {tests['errors']} errors -> {status}",
            "INFO" if status == "OK" else "WARN")

    report.update({
        "projectKey": key, "projectName": props.get("sonar.projectName", key),
        "projectVersion": props.get("sonar.projectVersion", "1.0"), "analysisDate": now_iso(),
        "label": label, "revision": git["revision"], "branch": git["branch"], "commitMessage": git["subject"],
        "tests": tests, "scanner": {"name": "ooaudit-scanner", "version": __version__},
    })
    log("Analysis report generated, uploading to server")
    body = json.dumps(report, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(f"{host}/api/ce/submit?projectKey={key}", data=body, method="POST",
                                     headers={"Content-Type": "application/json",
                                              "Authorization": "Basic " + base64.b64encode(f"{token}:".encode()).decode()})
    try:
        with urllib.request.urlopen(request, timeout=30) as resp:
            answer = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        log(f"Fail to reach the metric server at {host}: {exc}", "ERROR")
        log("Start it first:  python metric_server.py   (or simply run main.py)", "ERROR")
        log("EXECUTION FAILURE", "ERROR")
        raise SystemExit(1)
    log(f"Analysis report uploaded in {int((time.time() - started) * 1000)}ms")
    log(f"ANALYSIS SUCCESSFUL, you can find the results at: {host}/dashboard?id={key}")
    log(f"More about the report processing at {host}/api/ce/task?id={answer['taskId']}")
    log(f"Quality Gate status: {'PASSED' if answer['qualityGateStatus'] == 'OK' else 'FAILED'}",
        "INFO" if answer["qualityGateStatus"] == "OK" else "WARN")
    log(f"Analysis total time: {time.time() - started:.3f} s")
    log("EXECUTION SUCCESS")
    answer.update({"report": report, "host": host, "token": token, "projectKey": key, "props": props})
    return answer
