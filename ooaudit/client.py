"""REST-клієнт Web API: програмний видобуток ООП-паспортів (Завдання 1) і їх парсинг у таблиці."""
from __future__ import annotations

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

CK_KEYS = "class_complexity,complexity,wmc,coupling_between_objects,cohesion_in_methods,lcom4,rfc,dit"
MOOD_KEYS = "mhf,ahf,mif,aif,pof,cof,classes,ncloc,coupling_between_objects,cohesion_in_methods,dit,nmo"
TREE_KEYS = "wmc,coupling_between_objects,afferent_couplings,efferent_couplings,cohesion_in_methods,lcom4,rfc,dit,pim,nmo"


class SonarApi:
    def __init__(self, base_url: str, token: str) -> None:
        self.base = base_url.rstrip("/")
        self.auth = "Basic " + base64.b64encode(f"{token}:".encode()).decode()

    def get(self, path: str, **params: object) -> Tuple[str, int, str, dict]:
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None}, safe=":,/")
        url = f"{self.base}{path}" + (f"?{query}" if query else "")
        req = urllib.request.Request(url, headers={"Authorization": self.auth, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8")
                return url, resp.status, raw, json.loads(raw)
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8")
            return url, err.code, raw, json.loads(raw or "{}")

    def post_json(self, path: str, payload: object) -> dict:
        req = urllib.request.Request(f"{self.base}{path}", data=json.dumps(payload).encode("utf-8"), method="POST",
                                     headers={"Authorization": self.auth, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))


def measures_of(component: dict) -> Dict[str, str]:
    out = {}
    for m in component.get("measures", []):
        out[m["metric"]] = m["value"] if "value" in m else m.get("period", {}).get("value", "")
    return out


def table(headers: List[str], rows: List[List[object]], sink: Callable[[str], None]) -> None:
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) if rows else len(str(h))
              for i, h in enumerate(headers)]
    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    sink(line)
    sink("| " + " | ".join(str(h).ljust(w) for h, w in zip(headers, widths)) + " |")
    sink(line.replace("-", "="))
    def numeric(value: object) -> bool:
        try:
            float(str(value))
            return True
        except ValueError:
            return False

    for r in rows:
        sink("| " + " | ".join(str(c).rjust(w) if numeric(c) else str(c).ljust(w)
                               for c, w in zip(r, widths)) + " |")
    sink(line)


def fetch_all(api: SonarApi, project: str, key_files: List[Tuple[str, str]], out_dir: Optional[Path],
              sink: Callable[[str], None] = print) -> dict:
    """Виконує набір REST-запитів, зберігає сирі JSON-відповіді, друкує зведені таблиці та вердикт."""
    saved: Dict[str, dict] = {}

    def call(name: str, path: str, **params: object) -> dict:
        url, status, raw, data = api.get(path, **params)
        sink(f"GET {url}  ->  HTTP {status}")
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        saved[name] = data
        return data

    sink("")
    sink("=== Task 1. Web API requests (SonarQube-compatible) =========================")
    file_rows = []
    for idx, (role, path) in enumerate(key_files, start=1):
        data = call(f"1{idx}_measures_{role.lower().replace('/', '_').replace(' ', '_')}",
                    "/api/measures/component", component=f"{project}:{path}", metricKeys=CK_KEYS)
        if "component" in data:
            m = measures_of(data["component"])
            file_rows.append([role, path.rsplit("/", 1)[-1], m.get("class_complexity"), m.get("wmc"),
                              m.get("coupling_between_objects"), m.get("cohesion_in_methods"), m.get("lcom4"),
                              m.get("rfc"), m.get("dit")])
        else:
            file_rows.append([role, path.rsplit("/", 1)[-1], "n/a", "", "", "", "", "", ""])
    mood = call("21_project_mood", "/api/measures/component", component=project, metricKeys=MOOD_KEYS,
                additionalFields="period")
    tree = call("31_classes_top_cbo", "/api/measures/component_tree", component=project, qualifiers="CLA",
                metricKeys=TREE_KEYS, s="metric", metricSort="coupling_between_objects", asc="false", ps=8)
    dit_tree = call("32_classes_top_dit", "/api/measures/component_tree", component=project, qualifiers="CLA",
                    metricKeys="dit,noc,pim,nmo,wmc,coupling_between_objects", s="metric", metricSort="dit",
                    asc="false", ps=5)
    full_tree = call("33_classes_all", "/api/measures/component_tree", component=project, qualifiers="CLA",
                     metricKeys=TREE_KEYS, ps=500)
    gate = call("41_quality_gate", "/api/qualitygates/project_status", projectKey=project)
    call("51_coupling_matrix", "/api/ooaudit/dsm", project=project)

    sink("")
    sink("=== CK passport of key files (parsed from JSON) =============================")
    table(["Layer", "File", "class_cmplx", "WMC", "CBO", "LCOM*", "LCOM4", "RFC", "DIT"], file_rows, sink)

    pm = measures_of(mood.get("component", {}))
    sink("")
    sink("=== MOOD project coefficients (Abreu) =======================================")
    table(["MHF %", "AHF %", "MIF %", "AIF %", "POF %", "COF %", "classes", "NCLOC"],
          [[pm.get("mhf"), pm.get("ahf"), pm.get("mif"), pm.get("aif"), pm.get("pof"), pm.get("cof"),
            pm.get("classes"), pm.get("ncloc")]], sink)

    def tree_rows(data: dict, keys: List[str]) -> List[List[object]]:
        rows = []
        for comp in data.get("components", []):
            m = measures_of(comp)
            mark = " *" if comp.get("isNewCode") else ""
            rows.append([comp["name"] + mark] + [m.get(k, "") for k in keys])
        return rows

    sink("")
    sink("=== Top classes by CBO (component_tree, qualifiers=CLA) =====================")
    keys = ["wmc", "coupling_between_objects", "efferent_couplings", "afferent_couplings",
            "cohesion_in_methods", "lcom4", "rfc", "dit"]
    table(["Class", "WMC", "CBO", "Ce", "Ca", "LCOM*", "LCOM4", "RFC", "DIT"], tree_rows(tree, keys), sink)

    new_rows = [r for r in tree_rows(full_tree, keys) if r[0].endswith(" *")]
    if new_rows:
        sink("")
        sink("=== New code classes (changed since BASELINE) ===============================")
        table(["Class", "WMC", "CBO", "Ce", "Ca", "LCOM*", "LCOM4", "RFC", "DIT"], new_rows, sink)

    sink("")
    sink("=== Inheritance (Lorenz-Kidd) - deepest classes =============================")
    table(["Class", "DIT", "NOC", "PIM", "NMO", "WMC", "CBO"],
          tree_rows(dit_tree, ["dit", "noc", "pim", "nmo", "wmc", "coupling_between_objects"]), sink)

    status = gate.get("projectStatus", {})
    sink("")
    sink(f"=== Quality Gate: {'PASSED (GREEN)' if status.get('status') == 'OK' else 'FAILED (RED)'} "
         + "=" * 40)
    table(["Condition", "Error if >", "Actual", "Status"],
          [[c["metricKey"], c["errorThreshold"], c["actualValue"], c["status"]] for c in status.get("conditions", [])],
          sink)
    sink("")
    sink("=== Verdict ==================================================================")
    for line in verdict(full_tree, pm):
        sink(" - " + line)
    return saved


def verdict(full_tree: dict, pm: Dict[str, str]) -> List[str]:
    lines = []
    comps = [(c["name"], {k: float(v) for k, v in measures_of(c).items() if v not in ("", None)})
             for c in full_tree.get("components", [])]
    mutants = [(n, m) for n, m in comps if m.get("efferent_couplings", 0) > 15
               or (m.get("coupling_between_objects", 0) > 15 and m.get("cohesion_in_methods", 0) > 0.8)]
    for name, m in mutants:
        lines.append(f"CLASS-MUTANT (God Object): {name} - CBO={m['coupling_between_objects']:.0f} "
                     f"(Ce={m['efferent_couplings']:.0f}), LCOM*={m['cohesion_in_methods']:.2f}, "
                     f"WMC={m['wmc']:.0f}, RFC={m['rfc']:.0f}")
    hubs = [(n, m) for n, m in comps if m.get("coupling_between_objects", 0) > 8
            and m.get("efferent_couplings", 0) <= 2 and (n, m) not in mutants]
    for name, m in hubs:
        lines.append(f"Stable data hub (not a mutant): {name} - CBO={m['coupling_between_objects']:.0f} "
                     f"is afferent (Ca={m['afferent_couplings']:.0f}, Ce={m['efferent_couplings']:.0f}), WMC={m['wmc']:.0f}")
    hell = [(n, m) for n, m in comps if m.get("dit", 1) >= 3 or m.get("pim", 0) > 20]
    for name, m in hell:
        lines.append(f"INHERITANCE HELL: {name} - DIT={m['dit']:.0f}, PIM={m['pim']:.0f}, NMO={m['nmo']:.0f}")
    if not mutants and not hell:
        worst = max(comps, key=lambda c: c[1].get("efferent_couplings", 0), default=("-", {}))
        lines.append(f"No class-mutants: max efferent coupling Ce={worst[1].get('efferent_couplings', 0):.0f} "
                     f"({worst[0]}), no hierarchies with DIT>=3")
    mhf = float(pm.get("mhf") or 0)
    lines.append(f"Encapsulation: MHF={pm.get('mhf')}% "
                 f"({'weak - most methods are public' if mhf < 20 else 'acceptable'}), AHF={pm.get('ahf')}%")
    lines.append(f"Global coupling: COF={pm.get('cof')}% "
                 f"({'low' if float(pm.get('cof') or 0) < 12 else 'high'} share of possible class-to-class links)")
    return lines


def archive_latest(api: SonarApi, project: str, root: Path, snapshot: str,
                   sink: Callable[[str], None] = print) -> Optional[str]:
    """Архівує останній аналіз (повний JSON + лог unit-тестів) у reports/analyses та reports/logs,
    щоб історію Baseline -> FAIL -> PASS можна було відновити з git без сервера."""
    _u, _s, _r, data = api.get("/api/project_analyses/search", project=project)
    if not data.get("analyses"):
        return None
    key = data["analyses"][0]["key"]
    _u, _s, _r, analysis = api.get("/api/ooaudit/analysis", id=key)
    target = root / "reports" / "analyses" / f"{snapshot}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(analysis, ensure_ascii=False, indent=1), encoding="utf-8")
    log = ((analysis.get("report") or {}).get("tests") or {}).get("log")
    if log:
        (root / "reports" / "logs").mkdir(parents=True, exist_ok=True)
        (root / "reports" / "logs" / f"{snapshot}_unittest.log").write_text(log, encoding="utf-8")
    sink(f"Archived analysis {key} -> {target.relative_to(root).as_posix()}")
    return key
