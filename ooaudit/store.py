"""Сховище аналізів, обчислення мір (measures), New Code та Quality Gate."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# key: (name, domain, type, description, direction, aggregation over classes: max|sum|none)
METRICS: Dict[str, Tuple[str, str, str, str, int, str]] = {
    "ncloc": ("Lines of Code", "Size", "INT", "Non-commenting lines of code", -1, "sum"),
    "classes": ("Classes", "Size", "INT", "Number of classes", -1, "sum"),
    "functions": ("Functions", "Size", "INT", "Functions and methods", -1, "sum"),
    "complexity": ("Cyclomatic Complexity", "Complexity", "INT", "McCabe cyclomatic complexity", -1, "sum"),
    "class_complexity": ("Complexity / Class", "Complexity", "FLOAT",
                         "Average cyclomatic complexity by class (complexity_in_classes / classes)", -1, "none"),
    "wmc": ("Weighted Methods per Class", "OO Design (CK)", "INT",
            "CK WMC = sum of McCabe complexity of class methods (file/project: max over classes)", -1, "max"),
    "coupling_between_objects": ("Coupling Between Objects", "OO Design (CK)", "INT",
                                 "CK CBO = |Ca U Ce|, distinct project classes coupled with the class "
                                 "(file/project: max over classes)", -1, "max"),
    "afferent_couplings": ("Afferent Couplings (Ca)", "OO Design (CK)", "INT",
                           "Classes that depend on this class (max)", -1, "max"),
    "efferent_couplings": ("Efferent Couplings (Ce)", "OO Design (CK)", "INT",
                           "Classes this class depends on (max)", -1, "max"),
    "instability": ("Instability I = Ce/(Ca+Ce)", "OO Design (CK)", "FLOAT",
                    "Martin's instability of a class (max)", 0, "max"),
    "cohesion_in_methods": ("Lack of Cohesion in Methods (LCOM*)", "OO Design (CK)", "FLOAT",
                            "Henderson-Sellers LCOM*, 0 = fully cohesive, ~1 = no cohesion "
                            "(file/project: max over classes)", -1, "max"),
    "lcom4": ("LCOM4", "OO Design (CK)", "INT",
              "Hitz-Montazeri LCOM4, connected components of method graph, 1 = ideal (max)", -1, "max"),
    "rfc": ("Response For a Class", "OO Design (CK)", "INT", "CK RFC = M + R (max over classes)", -1, "max"),
    "dit": ("Depth of Inheritance Tree", "OO Design (CK)", "INT",
            "CK DIT, class without project superclass = 1 (max over classes)", -1, "max"),
    "noc": ("Number of Children", "OO Design (CK)", "INT", "CK NOC, direct subclasses (max)", -1, "max"),
    "pim": ("Public Interface Methods", "Inheritance (Lorenz-Kidd)", "INT",
            "Lorenz-Kidd PIM: public instance methods incl. inherited (max)", -1, "max"),
    "nmo": ("Overridden Methods", "Inheritance (Lorenz-Kidd)", "INT",
            "Lorenz-Kidd NMO: overrides of concrete parent methods (file/project: sum)", -1, "sum"),
    "nma": ("Added Methods", "Inheritance (Lorenz-Kidd)", "INT", "Lorenz-Kidd NMA (max)", 0, "max"),
    "nmi": ("Inherited Methods", "Inheritance (Lorenz-Kidd)", "INT", "Lorenz-Kidd NMI (max)", 0, "max"),
    "six": ("Specialization Index", "Inheritance (Lorenz-Kidd)", "FLOAT",
            "Lorenz-Kidd SIX = NMO*DIT/NM (max)", -1, "max"),
    "mhf": ("Method Hiding Factor", "OO Design (MOOD)", "PERCENT", "MOOD MHF, %", 1, "none"),
    "ahf": ("Attribute Hiding Factor", "OO Design (MOOD)", "PERCENT", "MOOD AHF, %", 1, "none"),
    "mif": ("Method Inheritance Factor", "OO Design (MOOD)", "PERCENT", "MOOD MIF, %", 0, "none"),
    "aif": ("Attribute Inheritance Factor", "OO Design (MOOD)", "PERCENT", "MOOD AIF, %", 0, "none"),
    "pof": ("Polymorphism Factor", "OO Design (MOOD)", "PERCENT", "MOOD POF, %", 0, "none"),
    "cof": ("Coupling Factor", "OO Design (MOOD)", "PERCENT", "MOOD COF, %", -1, "none"),
    "tests": ("Unit Tests", "Coverage", "INT", "Number of unit tests", 1, "none"),
    "test_errors": ("Unit Test Errors", "Coverage", "INT", "Tests that crashed", -1, "none"),
    "test_failures": ("Unit Test Failures", "Coverage", "INT", "Failed assertions", -1, "none"),
    "skipped_tests": ("Skipped Unit Tests", "Coverage", "INT", "Skipped tests", -1, "none"),
    "test_success_density": ("Unit Test Success (%)", "Coverage", "PERCENT", "Passed tests, %", 1, "none"),
    "alert_status": ("Quality Gate Status", "Releasability", "LEVEL", "OK | ERROR", 1, "none"),
    "quality_gate_details": ("Quality Gate Details", "General", "DATA", "Gate conditions (JSON)", 0, "none"),
    "new_classes": ("New/changed classes", "OO Design (CK)", "INT",
                    "Classes added or changed since the reference BASELINE analysis", -1, "none"),
    "new_coupling_between_objects": ("CBO on New Code", "OO Design (CK)", "INT", "max CBO of new classes", -1, "none"),
    "new_cohesion_in_methods": ("LCOM* on New Code", "OO Design (CK)", "FLOAT", "max LCOM* of new classes", -1, "none"),
    "new_wmc": ("WMC on New Code", "OO Design (CK)", "INT", "max WMC of new classes", -1, "none"),
    "new_dit": ("DIT on New Code", "OO Design (CK)", "INT", "max DIT of new classes", -1, "none"),
    "new_nmo": ("Overridden Methods on New Code", "Inheritance (Lorenz-Kidd)", "INT", "sum NMO of new classes", -1, "none"),
}
CLASS_KEYS = ["wmc", "coupling_between_objects", "afferent_couplings", "efferent_couplings", "instability",
              "cohesion_in_methods", "lcom4", "rfc", "dit", "noc", "pim", "nmo", "nma", "nmi", "six"]
MOOD_KEYS = ["mhf", "ahf", "mif", "aif", "pof", "cof"]

GATE_NAME = "Lab8 OO Design Way"
GATE = [  # (metric, comparator, threshold, scope)  scope: design -> overall or new code; tests -> overall
    ("coupling_between_objects", "GT", 8, "design"),
    ("cohesion_in_methods", "GT", 0.2, "design"),
    ("dit", "GT", 2, "design"),
    ("nmo", "GT", 0, "design"),
    ("test_errors", "GT", 0, "tests"),
    ("test_failures", "GT", 0, "tests"),
]


def now_iso() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")


def fmt(metric: str, value) -> str:
    kind = METRICS.get(metric, ("", "", "STRING"))[2]
    if value is None:
        return ""
    if kind == "INT":
        return str(int(value))
    if kind == "FLOAT":
        text = f"{float(value):.3f}".rstrip("0")
        return text + "0" if text.endswith(".") else text
    if kind == "PERCENT":
        return f"{float(value):.1f}"
    return str(value)


class AnalysisStore:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.lock = threading.RLock()
        self.projects: Dict[str, List[dict]] = {}
        self.tasks: Dict[str, dict] = {}
        self._load()

    # ---------------------------------------------------------------- persistence
    def _load(self) -> None:
        root = self.data_dir / "projects"
        if not root.exists():
            return
        for project_dir in root.iterdir():
            items = [json.loads(p.read_text(encoding="utf-8")) for p in project_dir.glob("*.json")]
            self.projects[project_dir.name] = sorted(items, key=lambda a: a["date"])

    def _save(self, analysis: dict) -> None:
        folder = self.data_dir / "projects" / analysis["projectKey"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{analysis['date'][:19].replace(':', '')}_{analysis['key']}.json").write_text(
            json.dumps(analysis, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------------------------------------------------------------- queries
    def analyses(self, project: str) -> List[dict]:
        return self.projects.get(project, [])

    def latest(self, project: str) -> Optional[dict]:
        items = self.analyses(project)
        return items[-1] if items else None

    def get(self, analysis_id: str) -> Optional[dict]:
        for items in self.projects.values():
            for a in items:
                if a["key"] == analysis_id:
                    return a
        return None

    # ---------------------------------------------------------------- ingest
    def restore(self, analysis: dict) -> bool:
        with self.lock:
            if self.get(analysis["key"]):
                return False
            items = self.projects.setdefault(analysis["projectKey"], [])
            items.append(analysis)
            items.sort(key=lambda a: a["date"])
            self._save(analysis)
            return True

    def submit(self, report: dict) -> dict:
        with self.lock:
            project = report["projectKey"]
            history = self.analyses(project)
            analysis = {
                "key": "A" + uuid.uuid4().hex[:19].upper(),
                "projectKey": project,
                "projectName": report.get("projectName", project),
                "date": report.get("analysisDate") or now_iso(),
                "label": report.get("label", "LOCAL"),
                "projectVersion": report.get("projectVersion", "1.0"),
                "revision": report.get("revision"),
                "branch": report.get("branch"),
                "commitMessage": report.get("commitMessage"),
                "report": report,
            }
            analysis["measures"] = build_measures(report)
            analysis["newCode"] = new_code(analysis, history)
            apply_new_code_measures(analysis)
            analysis["qualityGate"] = evaluate_gate(analysis)
            analysis["measures"]["project"]["alert_status"] = analysis["qualityGate"]["status"]
            analysis["measures"]["project"]["quality_gate_details"] = json.dumps(
                {"level": analysis["qualityGate"]["status"], "conditions": analysis["qualityGate"]["conditions"]})
            history.append(analysis)
            self.projects[project] = history
            self._save(analysis)
            task_id = "T" + uuid.uuid4().hex[:19].upper()
            self.tasks[task_id] = {"id": task_id, "type": "REPORT", "componentKey": project,
                                   "status": "SUCCESS", "analysisId": analysis["key"],
                                   "submittedAt": analysis["date"], "executedAt": now_iso(),
                                   "executionTimeMs": 41}
            return {"taskId": task_id, "analysis": analysis}


# -------------------------------------------------------------------- measures
def build_measures(report: dict) -> dict:
    classes = {c["qualname"]: dict(c["metrics"]) for c in report["classes"]}
    files: Dict[str, dict] = {}
    for f in report["files"]:
        own = [c for c in report["classes"] if c["path"] == f["path"]]
        m = {"ncloc": f["ncloc"], "classes": f["classes"], "functions": f["functions"],
             "complexity": f["complexity"], "class_complexity": f["class_complexity"]}
        for key in CLASS_KEYS:
            values = [c["metrics"][key] for c in own]
            agg = METRICS[key][5]
            m[key] = (sum(values) if agg == "sum" else max(values)) if values else 0
        files[f["path"]] = m
    project = {"ncloc": sum(f["ncloc"] for f in report["files"]),
               "classes": len(report["classes"]),
               "functions": sum(f["functions"] for f in report["files"]),
               "complexity": sum(f["complexity"] for f in report["files"])}
    in_classes = sum(c["metrics"]["wmc"] for c in report["classes"])
    project["class_complexity"] = round(in_classes / len(report["classes"]), 1) if report["classes"] else 0
    for key in CLASS_KEYS:
        values = [c["metrics"][key] for c in report["classes"]]
        project[key] = (sum(values) if METRICS[key][5] == "sum" else max(values)) if values else 0
    project.update(report["mood"])
    tests = report.get("tests") or {}
    total = int(tests.get("tests", 0))
    bad = int(tests.get("errors", 0)) + int(tests.get("failures", 0))
    project.update({"tests": total, "test_errors": int(tests.get("errors", 0)),
                    "test_failures": int(tests.get("failures", 0)),
                    "skipped_tests": int(tests.get("skipped", 0)),
                    "test_success_density": round(100.0 * (total - bad) / total, 1) if total else 0.0})
    return {"project": project, "files": files, "classes": classes}


def new_code(analysis: dict, history: List[dict]) -> dict:
    """New Code = класи, додані/змінені після останнього BASELINE-аналізу (режим SPECIFIC_ANALYSIS).
    Сам BASELINE-аналіз оцінюється повністю (overall) — це повний аудит базової лінії."""
    if analysis["label"].upper() == "BASELINE":
        return {"mode": "OVERALL", "reference": None, "classes": []}
    refs = [a for a in history if a["label"].upper() == "BASELINE"]
    if not refs:
        return {"mode": "OVERALL", "reference": None, "classes": []}
    ref = refs[-1]
    old = {c["qualname"]: c["hash"] for c in ref["report"]["classes"]}
    changed = [c["qualname"] for c in analysis["report"]["classes"] if old.get(c["qualname"]) != c["hash"]]
    return {"mode": "SPECIFIC_ANALYSIS", "reference": ref["key"], "referenceDate": ref["date"],
            "referenceRevision": ref.get("revision"), "classes": changed}


def apply_new_code_measures(analysis: dict) -> None:
    project = analysis["measures"]["project"]
    nc = analysis["newCode"]
    if nc["mode"] != "SPECIFIC_ANALYSIS":
        return
    metrics = [analysis["measures"]["classes"][q] for q in nc["classes"]]

    def mx(key: str):
        return max((m[key] for m in metrics), default=0)

    project.update({"new_classes": len(metrics),
                    "new_coupling_between_objects": mx("coupling_between_objects"),
                    "new_cohesion_in_methods": mx("cohesion_in_methods"),
                    "new_wmc": mx("wmc"), "new_dit": mx("dit"),
                    "new_nmo": sum(m["nmo"] for m in metrics)})


def evaluate_gate(analysis: dict) -> dict:
    project = analysis["measures"]["project"]
    use_new = analysis["newCode"]["mode"] == "SPECIFIC_ANALYSIS"
    conditions = []
    for metric, comparator, threshold, scope in GATE:
        key = f"new_{metric}" if (use_new and scope == "design") else metric
        actual = project.get(key, 0)
        failed = actual > threshold if comparator == "GT" else actual < threshold
        conditions.append({"status": "ERROR" if failed else "OK", "metricKey": key,
                           "comparator": comparator, "errorThreshold": fmt(metric, threshold),
                           "actualValue": fmt(metric, actual)})
    status = "ERROR" if any(c["status"] == "ERROR" for c in conditions) else "OK"
    gate = {"status": status, "name": GATE_NAME, "conditions": conditions, "ignoredConditions": False}
    if use_new:
        gate["period"] = {"mode": "SPECIFIC_ANALYSIS", "date": analysis["newCode"]["referenceDate"],
                          "parameter": analysis["newCode"]["reference"]}
    return gate
