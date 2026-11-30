"""HTTP-сервер з підмножиною SonarQube Web API (порт :9000) + веб-дашборд.

Реалізовані ендпоінти (формат відповідей як у SonarQube Web API):
  GET  /api/system/status
  GET  /api/server/version
  GET  /api/authentication/validate
  POST /api/ce/submit                    (приймає звіт сканера)
  GET  /api/ce/task?id=
  GET  /api/projects/search
  GET  /api/metrics/search
  GET  /api/measures/component?component=&metricKeys=[&additionalFields=metrics,period]
  GET  /api/measures/component_tree?component=&metricKeys=&qualifiers=DIR,FIL,CLA[&s=metric&metricSort=&asc=]
  GET  /api/measures/search_history?component=&metrics=
  GET  /api/qualitygates/project_status?projectKey=|analysisId=
  GET  /api/project_analyses/search?project=
Розширення ooaudit (не входять у SonarQube):
  GET  /api/ooaudit/dsm?project=          — матриця зв'язності (Coupling Matrix)
  GET  /api/ooaudit/analysis?id=          — повний збережений аналіз (для архіву в git)
  GET  /api/ooaudit/hotspots?project=&top= — ризик-рейтинг класів, risk = WMC * CBO * (1 + LCOM*)
  POST /api/ooaudit/restore               — імпорт архівних аналізів (при старті сервер робить це сам)
  GET  /api/ooaudit/sli?windowMinutes=    — SLI за вікно з журналу запитів (RFC-001, docs/slo.yaml)
Машинний контракт (OpenAPI 3.0, джерело істини для довідки, SDK і contract-тестів): docs/api/openapi.yaml;
огляд маршрутів — docs/architecture/sdd.md, розділ «API-контракти». CORS (Swagger UI «Try it out») — OOAUDIT_CORS_ORIGINS.
Журнал запитів (джерело SLI, RFC-001): OOAUDIT_ACCESS_LOG або <data_dir>/access.jsonl — ooaudit/telemetry.py.
"""
from __future__ import annotations

import base64
import json
import sys
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from ooaudit import SERVER_NAME, __version__
from ooaudit import dashboard, hotspots
from ooaudit.store import CLASS_KEYS, METRICS, AnalysisStore, fmt
from ooaudit.telemetry import AccessLog, sli_summary, utc_now
from ooaudit.util import access_log_path, cors_origins

BEST = {"coupling_between_objects": 0, "cohesion_in_methods": 0, "lcom4": 1, "dit": 1, "nmo": 0,
        "test_errors": 0, "test_failures": 0, "new_coupling_between_objects": 0,
        "new_cohesion_in_methods": 0, "new_dit": 1, "new_nmo": 0}
PUBLIC_PREFIXES = ("/api/system/status", "/api/server/version", "/api/authentication/validate")


class ApiError(Exception):
    def __init__(self, status: int, msg: str) -> None:
        super().__init__(msg)
        self.status, self.msg = status, msg


# -------------------------------------------------------------------- component helpers
def component_key(project: str, path: Optional[str] = None, cls: Optional[str] = None) -> str:
    if path is None:
        return project
    return f"{project}:{path}" + (f"::{cls}" if cls else "")


def resolve_component(analysis: dict, key: str) -> Tuple[str, dict, dict]:
    """-> (qualifier, component json without measures, measures dict)."""
    project = analysis["projectKey"]
    report, measures = analysis["report"], analysis["measures"]
    if key == project:
        return "TRK", {"key": key, "name": analysis["projectName"], "qualifier": "TRK"}, measures["project"]
    if not key.startswith(project + ":"):
        raise ApiError(404, f"Component key '{key}' not found")
    rest = key[len(project) + 1:]
    if "::" in rest:
        path, cls_name = rest.split("::", 1)
        for c in report["classes"]:
            if c["path"] == path and c["name"] == cls_name:
                comp = {"key": key, "name": cls_name, "qualifier": "CLA", "path": path,
                        "language": "py", "line": c["line"]}
                return "CLA", comp, measures["classes"][c["qualname"]]
        raise ApiError(404, f"Component key '{key}' not found")
    if rest in measures["files"]:
        comp = {"key": key, "name": rest.rsplit("/", 1)[-1], "qualifier": "FIL", "path": rest, "language": "py"}
        return "FIL", comp, measures["files"][rest]
    inside = [m for p, m in measures["files"].items() if p.startswith(rest.rstrip("/") + "/")]
    if inside:                                   # каталог (qualifier DIR): агрегація по файлах
        values: Dict[str, float] = {}
        for k in ("ncloc", "classes", "functions", "complexity") + tuple(CLASS_KEYS):
            vals = [m[k] for m in inside if k in m]
            values[k] = sum(vals) if METRICS[k][5] in ("sum",) else max(vals)
        comp = {"key": key, "name": rest.rstrip("/"), "qualifier": "DIR", "path": rest.rstrip("/")}
        return "DIR", comp, values
    raise ApiError(404, f"Component key '{key}' not found")


def measure_list(values: dict, keys: List[str]) -> List[dict]:
    out = []
    for k in keys:
        if k not in values:
            continue
        item: Dict[str, object] = {"metric": k}
        if k.startswith("new_"):
            item["period"] = {"index": 1, "value": fmt(k, values[k])}
            if k in BEST:
                item["period"]["bestValue"] = values[k] == BEST[k]
        else:
            item["value"] = fmt(k, values[k])
            if k in BEST:
                item["bestValue"] = values[k] == BEST[k]
        out.append(item)
    return out


def metric_definition(key: str) -> dict:
    name, domain, kind, desc, direction, _agg = METRICS[key]
    return {"key": key, "name": name, "description": desc, "domain": domain, "type": kind,
            "higherValuesAreBetter": direction > 0, "qualitative": direction != 0, "hidden": False}


# -------------------------------------------------------------------- request handler
class Handler(BaseHTTPRequestHandler):
    server_version = f"ooaudit/{__version__}"
    store: AnalysisStore = None          # type: ignore[assignment]
    access_log: Optional[AccessLog] = None
    token: str = ""
    quiet: bool = False
    _t0: Optional[float] = None
    _code: int = 0

    # ---- журнал запитів (RFC-001): час від розбору запиту до кінця відповіді
    def parse_request(self) -> bool:
        self._t0 = time.perf_counter()
        return super().parse_request()

    def handle_one_request(self) -> None:
        self._t0, self._code = None, 0
        super().handle_one_request()
        if self._t0 is not None and self._code and self.access_log is not None:
            ms = (time.perf_counter() - self._t0) * 1000.0
            self.access_log.write(self.command or "-", urlparse(getattr(self, "path", "") or "-").path, self._code, ms)

    # ---- plumbing
    def log_message(self, fmt_: str, *args) -> None:  # noqa: N802 - stdlib name
        if self.quiet:
            return
        stamp = datetime.now().strftime("%Y.%m.%d %H:%M:%S")
        sys.stderr.write(f"{stamp} INFO  web[http] {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}\n")

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: object, status: int = 200) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                   "application/json;charset=utf-8")

    def _authorized(self) -> bool:
        header = self.headers.get("Authorization", "")
        if header.startswith("Basic "):
            try:
                user = base64.b64decode(header[6:]).decode("utf-8").split(":", 1)[0]
            except (ValueError, UnicodeDecodeError):
                return False
            return user == self.token
        if header.startswith("Bearer "):
            return header[7:].strip() == self.token
        return False

    def _params(self) -> Dict[str, str]:
        return {k: v[-1] for k, v in parse_qs(urlparse(self.path).query).items()}

    def _analysis(self, project: str, params: Dict[str, str]) -> dict:
        if params.get("analysisId"):
            found = self.store.get(params["analysisId"])
            if not found:
                raise ApiError(404, f"Analysis '{params['analysisId']}' not found")
            return found
        latest = self.store.latest(project)
        if latest is None:
            raise ApiError(404, f"Component key '{project}' not found")
        return latest

    # ---- verbs
    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def _method_not_allowed(self, allow: str = "GET, POST, OPTIONS") -> None:
        """Недекларований у контракті метод -> 405 у форматі Error + Allow (знайдено Schemathesis: було 501 HTML)."""
        body = json.dumps({"errors": [{"msg": f"Method {self.command} is not allowed"}]}).encode("utf-8")
        self.send_response(405)
        self.send_header("Allow", allow)
        self.send_header("Content-Type", "application/json;charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def __getattr__(self, name: str):
        """Будь-який інший метод (PUT, DELETE, TRACE, QUERY…) -> 405, а не 501 з HTML."""
        if name.startswith("do_"):
            return self._method_not_allowed
        raise AttributeError(name)

    def _dispatch(self, verb: str) -> None:
        route = urlparse(self.path).path.rstrip("/") or "/"
        params = self._params()
        try:
            if route.startswith("/api/"):
                if not route.startswith(PUBLIC_PREFIXES) and not self._authorized():
                    self._json({"errors": [{"msg": "Authentication is required"}]}, 401)
                    return
                name = route[5:].replace("/", "_")
                handler = getattr(self, f"api_{verb.lower()}_" + name, None)
                allowed = [v.upper() for v in ("get", "post") if hasattr(self, f"api_{v}_{name}")]
                if handler is None and allowed:                  # маршрут є, метод — ні: 405 + Allow (RFC 9110)
                    self._method_not_allowed(", ".join(allowed + ["OPTIONS"]))
                    return
                if handler is None:
                    raise ApiError(404, f"Unknown url : {route}")
                self._json(handler(params))
            elif verb == "GET":
                html = dashboard.render_page(route, params, self.store)
                if html is None:
                    self._send(302, b"", "text/plain")
                    return
                self._send(200, html.encode("utf-8"), "text/html;charset=utf-8")
            else:
                raise ApiError(405, "Method not allowed")
        except ApiError as err:
            self._json({"errors": [{"msg": err.msg}]}, err.status)
        except Exception as exc:  # pragma: no cover - захист сервера від падіння
            self._json({"errors": [{"msg": f"{type(exc).__name__}: {exc}"}]}, 500)

    def send_response(self, code: int, message: Optional[str] = None) -> None:
        self._code = code
        super().send_response(code, message)
        if code == 302:
            self.send_header("Location", "/projects")
        origin = (self.headers.get("Origin") or "").rstrip("/")
        if origin and origin in cors_origins():          # CORS для Swagger UI на сайті документації
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def do_OPTIONS(self) -> None:  # noqa: N802 - CORS preflight (Authorization header -> preflight)
        self.send_response(204)
        if (self.headers.get("Origin") or "").rstrip("/") in cors_origins():
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---- API: system
    def api_get_system_status(self, _p: dict) -> dict:
        return {"id": "OOAUDIT-LAB8", "version": __version__, "status": "UP"}

    def api_get_server_version(self, _p: dict) -> dict:
        return {"server": SERVER_NAME, "version": __version__, "api": "SonarQube Web API subset"}

    def api_get_authentication_validate(self, _p: dict) -> dict:
        return {"valid": self._authorized()}

    # ---- API: compute engine
    def api_post_ce_submit(self, params: dict) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        report = json.loads(self.rfile.read(length).decode("utf-8"))
        report.setdefault("projectKey", params.get("projectKey"))
        if not report.get("projectKey"):
            raise ApiError(400, "The 'projectKey' parameter is missing")
        result = self.store.submit(report)
        analysis = result["analysis"]
        return {"taskId": result["taskId"], "projectId": analysis["projectKey"],
                "analysisId": analysis["key"], "qualityGateStatus": analysis["qualityGate"]["status"]}

    def api_get_ce_task(self, params: dict) -> dict:
        task = self.store.tasks.get(params.get("id", ""))
        if not task:
            raise ApiError(404, f"No activity found for task '{params.get('id')}'")
        return {"task": task}

    # ---- API: projects & metrics
    def api_get_projects_search(self, _p: dict) -> dict:
        comps = [{"key": k, "name": v[-1]["projectName"], "qualifier": "TRK",
                  "lastAnalysisDate": v[-1]["date"], "revision": v[-1].get("revision")}
                 for k, v in self.store.projects.items() if v]
        return {"paging": {"pageIndex": 1, "pageSize": 100, "total": len(comps)}, "components": comps}

    def api_get_metrics_search(self, _p: dict) -> dict:
        items = [metric_definition(k) for k in METRICS]
        return {"metrics": items, "total": len(items), "p": 1, "ps": len(items)}

    # ---- API: measures
    def _keys(self, params: dict, name: str = "metricKeys") -> List[str]:
        keys = [k.strip() for k in params.get(name, "").split(",") if k.strip()]
        if not keys:
            raise ApiError(400, f"The '{name}' parameter is missing")
        unknown = [k for k in keys if k not in METRICS]
        if unknown:
            raise ApiError(404, f"The following metric keys are not found: {', '.join(unknown)}")
        return keys

    def api_get_measures_component(self, params: dict) -> dict:
        key = params.get("component")
        if not key:
            raise ApiError(400, "The 'component' parameter is missing")
        keys = self._keys(params)
        analysis = self._analysis(key.split(":")[0], params)
        _q, comp, values = resolve_component(analysis, key)
        comp["measures"] = measure_list(values, keys)
        out: Dict[str, object] = {"component": comp}
        extra = params.get("additionalFields", "")
        if "metrics" in extra:
            out["metrics"] = [metric_definition(k) for k in keys]
        if "period" in extra and analysis["newCode"]["mode"] == "SPECIFIC_ANALYSIS":
            out["period"] = {"mode": "SPECIFIC_ANALYSIS", "date": analysis["newCode"]["referenceDate"],
                             "parameter": analysis["newCode"]["reference"]}
        return out

    def api_get_measures_component_tree(self, params: dict) -> dict:
        key = params.get("component")
        if not key:
            raise ApiError(400, "The 'component' parameter is missing")
        keys = self._keys(params)
        analysis = self._analysis(key.split(":")[0], params)
        _q, base, base_values = resolve_component(analysis, key)
        base["measures"] = measure_list(base_values, keys)
        quals = [q.strip() for q in params.get("qualifiers", "FIL,CLA").split(",")]
        project = analysis["projectKey"]
        rows = []
        prefix = base.get("path", "")
        if base["qualifier"] == "DIR":
            prefix += "/"
        new_classes = set(analysis["newCode"]["classes"])
        if "FIL" in quals:
            for path, values in analysis["measures"]["files"].items():
                if path.startswith(prefix):
                    rows.append(({"key": component_key(project, path), "name": path.rsplit("/", 1)[-1],
                                  "qualifier": "FIL", "path": path, "language": "py"}, values))
        if "CLA" in quals:
            for c in analysis["report"]["classes"]:
                if c["path"].startswith(prefix):
                    comp = {"key": component_key(project, c["path"], c["name"]), "name": c["name"],
                            "qualifier": "CLA", "path": c["path"], "language": "py"}
                    if analysis["newCode"]["mode"] == "SPECIFIC_ANALYSIS":
                        comp["isNewCode"] = c["qualname"] in new_classes
                    rows.append((comp, analysis["measures"]["classes"][c["qualname"]]))
        query = params.get("q", "").lower()
        if query:
            rows = [r for r in rows if query in r[0]["name"].lower()]
        sort, asc = params.get("s", "name"), params.get("asc", "true") != "false"
        if sort == "metric" and params.get("metricSort"):
            metric = params["metricSort"]
            rows.sort(key=lambda r: (r[1].get(metric, 0), r[0]["name"]), reverse=not asc)
        else:
            rows.sort(key=lambda r: r[0].get("path", "") + r[0]["name"], reverse=not asc)
        page, size = int(params.get("p", 1)), int(params.get("ps", 100))
        chunk = rows[(page - 1) * size: page * size]
        comps = []
        for comp, values in chunk:
            comp["measures"] = measure_list(values, keys)
            comps.append(comp)
        return {"paging": {"pageIndex": page, "pageSize": size, "total": len(rows)},
                "baseComponent": base, "components": comps}

    def api_get_measures_search_history(self, params: dict) -> dict:
        key = params.get("component", "")
        keys = self._keys(params, "metrics")
        project = key.split(":")[0]
        history = []
        for k in keys:
            points = []
            for analysis in self.store.analyses(project):
                try:
                    _q, _c, values = resolve_component(analysis, key)
                except ApiError:
                    continue
                if k in values:
                    points.append({"date": analysis["date"], "value": fmt(k, values[k])})
            history.append({"metric": k, "history": points})
        if not self.store.analyses(project):
            raise ApiError(404, f"Component key '{key}' not found")
        return {"paging": {"pageIndex": 1, "pageSize": 100, "total": len(history)}, "measures": history}

    # ---- API: quality gate & activity
    def api_get_qualitygates_project_status(self, params: dict) -> dict:
        project = params.get("projectKey", "")
        if not project:                                   # було: 404 замість 400
            raise ApiError(400, "The 'projectKey' parameter is missing")
        analysis = self._analysis(project, params)
        if analysis["projectKey"] != project:
            raise ApiError(404, f"Analysis '{params.get('analysisId')}' not found in project '{project}'")
        gate = analysis["qualityGate"]
        status = {"status": gate["status"], "conditions": gate["conditions"],
                  "ignoredConditions": gate["ignoredConditions"]}
        if "period" in gate:
            status["period"] = gate["period"]
        return {"projectStatus": status}

    def api_get_project_analyses_search(self, params: dict) -> dict:
        project = params.get("project", "")
        if not project:                                   # було: 200 з порожнім списком
            raise ApiError(400, "The 'project' parameter is missing")
        items = []
        for a in reversed(self.store.analyses(project)):
            events = [{"key": f"E{a['key'][1:9]}", "category": "OTHER", "name": a["label"]},
                      {"key": f"Q{a['key'][1:9]}", "category": "QUALITY_GATE",
                       "name": "Passed" if a["qualityGate"]["status"] == "OK" else "Failed"}]
            items.append({"key": a["key"], "date": a["date"], "events": events,
                          "projectVersion": a["projectVersion"], "revision": a.get("revision"),
                          "detectedCI": None, "manualNewCodePeriodBaseline": a["label"] == "BASELINE"})
        return {"paging": {"pageIndex": 1, "pageSize": 100, "total": len(items)}, "analyses": items}

    # ---- API: extensions
    def api_get_ooaudit_dsm(self, params: dict) -> dict:
        analysis = self._analysis(params.get("project", ""), params)
        dsm = analysis["report"]["dsm"]
        by_q = {c["qualname"]: c for c in analysis["report"]["classes"]}
        classes = [{"key": component_key(analysis["projectKey"], by_q[q]["path"], by_q[q]["name"]),
                    "name": by_q[q]["name"],
                    "cbo": analysis["measures"]["classes"][q]["coupling_between_objects"]} for q in dsm["classes"]]
        return {"analysisId": analysis["key"], "classes": classes, "matrix": dsm["matrix"],
                "legend": "matrix[i][j] = number of static references from class i to class j"}

    def api_get_ooaudit_analysis(self, params: dict) -> dict:
        found = self.store.get(params.get("id", ""))
        if not found:
            raise ApiError(404, f"Analysis '{params.get('id')}' not found")
        return found

    def api_get_ooaudit_hotspots(self, params: dict) -> dict:
        project = params.get("project", "")
        if not project:
            raise ApiError(400, "The 'project' parameter is missing")
        raw_top = params.get("top", "10")
        if not raw_top.isdigit() or not 1 <= int(raw_top) <= 100:   # було: int("abc") -> 500
            raise ApiError(400, f"Value of parameter 'top' ({raw_top}) must be an integer between 1 and 100")
        top = int(raw_top)
        analysis = self._analysis(project, params)
        return {"analysisId": analysis["key"], "formula": hotspots.FORMULA,
                "hotspots": hotspots.rank(analysis, top)}

    def api_get_ooaudit_sli(self, params: dict) -> dict:
        raw = params.get("windowMinutes", "60")
        if not raw.isdigit() or not 1 <= int(raw) <= 43200:
            raise ApiError(400, f"Value of parameter 'windowMinutes' ({raw}) must be an integer between 1 and 43200")
        window = int(raw)
        now = utc_now()
        records = self.access_log.records(now - timedelta(minutes=window)) if self.access_log else []
        return sli_summary(records, window, now)

    def api_post_ooaudit_restore(self, _p: dict) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        items = payload if isinstance(payload, list) else [payload]
        restored = sum(1 for a in items if self.store.restore(a))
        return {"restored": restored, "total": len(items)}


# -------------------------------------------------------------------- bootstrap
def restore_archive(store: AnalysisStore, archive_dir: Optional[Path]) -> int:
    """Порожнє сховище при старті наповнюється архівом аналізів із git (reports/analyses)."""
    if archive_dir is None or not archive_dir.exists() or any(store.projects.values()):
        return 0
    return sum(1 for f in sorted(archive_dir.glob("*.json"))
               if store.restore(json.loads(f.read_text(encoding="utf-8"))))


def create_server(host: str, port: int, data_dir: Path, token: str, quiet: bool = False,
                  archive_dir: Optional[Path] = None, access_log: Optional[Path] = None) -> ThreadingHTTPServer:
    store = AnalysisStore(data_dir)
    restored = restore_archive(store, archive_dir)
    log = AccessLog(access_log or access_log_path(data_dir))
    handler = type("BoundHandler", (Handler,), {"store": store, "token": token, "quiet": quiet, "access_log": log})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    server.restored = restored
    server.access_log = log
    return server


def start_in_background(host: str, port: int, data_dir: Path, token: str, quiet: bool = True,
                        archive_dir: Optional[Path] = None) -> ThreadingHTTPServer:
    server = create_server(host, port, data_dir, token, quiet, archive_dir)
    threading.Thread(target=server.serve_forever, name="metric-server", daemon=True).start()
    return server
