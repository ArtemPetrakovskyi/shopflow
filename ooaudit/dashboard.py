"""Веб-дашборд сервера метрик: Overview, Coupling Matrix, Classes (CK), Inheritance (Lorenz-Kidd), Activity."""
from __future__ import annotations

import math
from html import escape
from typing import Dict, List, Optional

from ooaudit import SERVER_NAME, __version__, hotspots

CSS = """
*{box-sizing:border-box}body{margin:0;font-family:"Segoe UI","Selawik",Inter,system-ui,sans-serif;
font-size:13px;color:#1f2933;background:#f3f4f6}a{color:#2563eb;text-decoration:none}
.nav{display:flex;align-items:center;gap:14px;background:#1e2a3b;color:#fff;height:46px;padding:0 22px}
.nav .brand{font-weight:600;font-size:15px;letter-spacing:.2px}.nav .muted{color:#9fb0c6;font-size:12px}
.nav .sp{flex:1}.nav a{color:#c9d6e8;font-size:12.5px}
.head{background:#fff;border-bottom:1px solid #dfe3e8;padding:14px 22px 0}
.head h1{font-size:19px;margin:0 0 4px;font-weight:600}.meta{color:#5d6b7a;font-size:12px;display:flex;gap:16px;flex-wrap:wrap}
.chip{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;font-weight:600;background:#e8eef7;color:#29476e}
.chip.FAIL{background:#fde7e9;color:#b42332}.chip.PASS{background:#e3f5ea;color:#17703f}.chip.BASELINE{background:#fff1d6;color:#8a5a00}
.tabs{display:flex;gap:2px;margin-top:12px}.tabs a{padding:9px 14px;color:#3b4b5c;border-bottom:3px solid transparent;font-weight:500}
.tabs a.on{color:#1e2a3b;border-bottom-color:#2563eb}
.wrap{padding:18px 22px}.row{display:flex;gap:16px;align-items:stretch;flex-wrap:wrap}
.card{background:#fff;border:1px solid #dfe3e8;border-radius:6px;padding:14px 16px}
.card h2{font-size:14px;margin:0 0 10px;font-weight:600}.sub{color:#6b7785;font-size:12px}
.gate{flex:0 0 430px}.badge{display:inline-flex;align-items:center;gap:8px;font-size:22px;font-weight:600;
padding:8px 16px;border-radius:6px;color:#fff;margin:4px 0 10px}.badge.OK{background:#1f9d55}.badge.ERROR{background:#d02f3a}
table{border-collapse:collapse;width:100%}th,td{padding:5px 8px;border-bottom:1px solid #edf0f3;text-align:left;white-space:nowrap}
th{font-weight:600;color:#4b5867;font-size:12px;background:#fafbfc}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.ok{color:#17703f}.err{color:#b42332;font-weight:600}.warn{color:#b26b00;font-weight:600}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;flex:1}
.tile{background:#fff;border:1px solid #dfe3e8;border-radius:6px;padding:10px 12px}
.tile .v{font-size:22px;font-weight:600;margin-top:2px}.tile .l{color:#5d6b7a;font-size:11.5px}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:middle}
.dsm td{border:1px solid #e6e9ee;padding:0;width:19px;height:19px;text-align:center;font-size:10px}
.dsm th.r{font-weight:500;text-align:right;padding:0 6px;font-size:11px;background:#fff;border:none}
.dsm th.c{writing-mode:vertical-rl;transform:rotate(180deg);font-weight:500;font-size:11px;padding:4px 0;height:150px;
vertical-align:bottom;background:#fff;border:none;width:19px}
.dsm .diag{background:#cfd5dd}.dsm .hot{background:#fdecee}.dsm th.hotl{color:#b42332;font-weight:700}
.legend span{display:inline-flex;align-items:center;margin-right:14px}.sw{width:14px;height:14px;display:inline-block;margin-right:5px;border:1px solid #d5dae0}
.new{display:inline-block;width:6px;height:6px;border-radius:50%;background:#2563eb;margin-left:5px;vertical-align:middle}
.mono{font-family:Consolas,"Cascadia Mono",monospace;font-size:12px}
select{font:inherit;padding:3px 6px;border:1px solid #c9d0d8;border-radius:4px;background:#fff}
"""


def _cls(value: float, warn: float, err: float) -> str:
    return "err" if value > err else ("warn" if value > warn else "ok")


THRESH = {"coupling_between_objects": (8, 15), "efferent_couplings": (8, 15), "cohesion_in_methods": (0.2, 0.8),
          "wmc": (15, 30), "rfc": (30, 50), "dit": (1, 2), "pim": (12, 20), "nmo": (0, 2), "lcom4": (1, 2),
          "six": (0.15, 0.5)}


NA_FOR_INTERFACES = {"cohesion_in_methods", "lcom4"}


def _cell(metrics: dict, key: str, kind: str = "class") -> str:
    if kind == "interface" and key in NA_FOR_INTERFACES:
        return '<td class="n sub">n/a</td>'
    v = metrics[key]
    css = _cls(v, *THRESH[key]) if key in THRESH else ""
    text = f"{v:.2f}" if isinstance(v, float) else str(v)
    return f'<td class="n {css}">{text}</td>'


def _layout(store, project: str, analysis: dict, tab: str, body: str) -> str:
    items = store.analyses(project)
    options = "".join(
        f'<option value="{a["key"]}"{" selected" if a["key"] == analysis["key"] else ""}>'
        f'{a["date"][:16].replace("T", " ")} - {escape(a["label"])} - '
        f'{"Passed" if a["qualityGate"]["status"] == "OK" else "Failed"}</option>' for a in reversed(items))
    tabs = "".join(
        f'<a class="{"on" if t == tab else ""}" href="/{t}?id={project}&analysis={analysis["key"]}">{n}</a>'
        for t, n in [("dashboard", "Overview"), ("hotspots", "Hotspots"), ("matrix", "Coupling Matrix"), ("classes", "Classes (CK)"),
                     ("inheritance", "Inheritance (Lorenz-Kidd)"), ("activity", "Activity")])
    rev = (analysis.get("revision") or "-")[:8]
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{escape(analysis['projectName'])} - {SERVER_NAME}</title>
<style>{CSS}</style></head><body>
<div class="nav"><svg width="22" height="22" viewBox="0 0 24 24"><path d="M12 2l8.7 5v10L12 22l-8.7-5V7z" fill="none" stroke="#7fb2ff" stroke-width="2"/>
<circle cx="12" cy="12" r="3.2" fill="#7fb2ff"/></svg><span class="brand">{SERVER_NAME}</span>
<span class="muted">SonarQube Web API-compatible &middot; v{__version__}</span><span class="sp"></span>
<a href="/projects">Projects</a><a href="/api/system/status">API status</a><span class="muted">localhost:9000</span></div>
<div class="head"><h1>{escape(analysis['projectName'])}</h1>
<div class="meta"><span>Key: <b class="mono">{escape(project)}</b></span><span>Branch: <b>{escape(analysis.get('branch') or 'main')}</b></span>
<span>Revision: <b class="mono">{rev}</b></span><span>Analysis: <b>{analysis['date'][:19].replace('T', ' ')}</b></span>
<span class="chip {escape(analysis['label'])}">{escape(analysis['label'])}</span>
<span>View analysis: <select onchange="location.search='?id={project}&analysis='+this.value">{options}</select></span></div>
<div class="meta" style="margin-top:4px"><span>Commit: <i>{escape(analysis.get('commitMessage') or '-')}</i></span></div>
<div class="tabs">{tabs}</div></div><div class="wrap">{body}</div></body></html>"""


def _gate_card(analysis: dict) -> str:
    gate = analysis["qualityGate"]
    ok = gate["status"] == "OK"
    nc = analysis["newCode"]
    scope = (f'New code since BASELINE {nc["referenceDate"][:16].replace("T", " ")} &middot; '
             f'{len(nc["classes"])} new/changed classes') if nc["mode"] == "SPECIFIC_ANALYSIS" \
        else "Overall code (full audit)"
    rows = "".join(
        f'<tr><td>{escape(c["metricKey"])}</td><td class="n">{"&gt;" if c["comparator"] == "GT" else "&lt;"} '
        f'{c["errorThreshold"]}</td><td class="n {"ok" if c["status"] == "OK" else "err"}">{c["actualValue"]}</td>'
        f'<td class="{"ok" if c["status"] == "OK" else "err"}">{"&#10004; OK" if c["status"] == "OK" else "&#10006; ERROR"}</td></tr>'
        for c in gate["conditions"])
    mark = "&#10004;" if ok else "&#10006;"
    return f"""<div class="card gate"><h2>Quality Gate &middot; {escape(gate['name'])}</h2>
<div class="badge {gate['status']}">{mark} {"Passed" if ok else "Failed"}</div>
<div class="sub" style="margin-bottom:8px">{scope}</div>
<table><tr><th>Condition (metric)</th><th class="n">Error if</th><th class="n">Actual</th><th>Status</th></tr>{rows}</table></div>"""


def _tiles(m: dict) -> str:
    def tile(label: str, value: str, css: str = "") -> str:
        return f'<div class="tile"><div class="l">{label}</div><div class="v {css}">{value}</div></div>'

    tests_ok = m["test_errors"] + m["test_failures"] == 0
    return '<div class="tiles">' + "".join([
        tile("Classes", str(m["classes"])), tile("Lines of code", str(m["ncloc"])),
        tile("Max WMC", str(m["wmc"]), _cls(m["wmc"], 15, 30)),
        tile("Max CBO", str(m["coupling_between_objects"]), _cls(m["coupling_between_objects"], 8, 15)),
        tile("Max LCOM*", f'{m["cohesion_in_methods"]:.2f}', _cls(m["cohesion_in_methods"], 0.2, 0.8)),
        tile("Max RFC", str(m["rfc"]), _cls(m["rfc"], 30, 50)),
        tile("Max DIT", str(m["dit"]), _cls(m["dit"], 1, 2)),
        tile("Overridden (NMO)", str(m["nmo"]), _cls(m["nmo"], 0, 2)),
        tile("MHF", f'{m["mhf"]:.1f}%'), tile("AHF", f'{m["ahf"]:.1f}%'),
        tile("COF", f'{m["cof"]:.1f}%'),
        tile("Unit tests", f'{m["tests"] - m["test_errors"] - m["test_failures"]}/{m["tests"]}',
             "ok" if tests_ok else "err"),
    ]) + "</div>"


def _hotspots(analysis: dict) -> str:
    rows = []
    for c in analysis["report"]["classes"]:
        reasons = hotspots.findings(c["metrics"])
        if reasons:
            rows.append(f'<tr><td><b>{escape(c["name"])}</b><div class="sub mono">{escape(c["path"])}</div></td>'
                        f'<td class="err">{"<br>".join(reasons)}</td></tr>')
    if not rows:
        rows.append('<tr><td colspan="2" class="ok">&#10004; No class-mutants or inheritance anomalies detected</td></tr>')
    return f'<div class="card" style="flex:1"><h2>Design hotspots</h2><table><tr><th>Class</th><th>Finding</th></tr>{"".join(rows)}</table></div>'


def _top_table(analysis: dict, limit: int = 10) -> str:
    new = set(analysis["newCode"]["classes"])
    items = sorted(analysis["report"]["classes"],
                   key=lambda c: (-c["metrics"]["coupling_between_objects"], c["name"]))[:limit]
    rows = "".join(
        f'<tr><td>{escape(c["name"])}{"<span class=new></span>" if c["qualname"] in new else ""}</td>'
        f'<td class="sub">{c["kind"]}</td>' + "".join(_cell(c["metrics"], k, c["kind"]) for k in
        ("wmc", "coupling_between_objects", "afferent_couplings", "efferent_couplings", "cohesion_in_methods",
         "lcom4", "rfc", "dit")) + "</tr>" for c in items)
    return (f'<div class="card" style="flex:1"><h2>Top {limit} classes by CBO</h2><table><tr><th>Class</th><th>Kind</th>'
            '<th class="n">WMC</th><th class="n">CBO</th><th class="n">Ca</th><th class="n">Ce</th><th class="n">LCOM*</th>'
            f'<th class="n">LCOM4</th><th class="n">RFC</th><th class="n">DIT</th></tr>{rows}</table>'
            '<div class="sub" style="margin-top:6px"><span class="new"></span> new/changed since BASELINE</div></div>')


def page_hotspots(analysis: dict) -> str:
    items = hotspots.rank(analysis, top=15)
    peak = max([h["risk"] for h in items] + [1.0])
    css = {"HIGH": "err", "MEDIUM": "warn", "LOW": "ok"}
    rows = "".join(
        f'<tr><td><b>{escape(h["name"])}</b><div class="sub mono">{escape(h["path"])}</div></td>'
        f'<td class="n">{h["risk"]:.1f}</td><td style="width:34%"><div style="background:#e8eef7;border-radius:3px">'
        f'<div style="width:{100 * h["risk"] / peak:.1f}%;height:10px;border-radius:3px;background:'
        f'{"#dc2626" if h["severity"] == "HIGH" else "#d97706" if h["severity"] == "MEDIUM" else "#16a34a"}"></div></div></td>'
        f'<td class="{css[h["severity"]]}">{h["severity"]}</td><td class="n">{h["wmc"]}</td><td class="n">{h["cbo"]}</td>'
        f'<td class="n">{h["lcom"]:.2f}</td><td class="sub">{escape("; ".join(h["findings"])) or "-"}</td></tr>'
        for h in items)
    return (f'<div class="card"><h2>Design hotspots &middot; risk = {escape(hotspots.FORMULA)}</h2>'
            '<div class="sub" style="margin-bottom:8px">HIGH &ge; 300 &middot; MEDIUM &ge; 100 &middot; LOW &lt; 100. '
            'Start refactoring from the top of the list.</div>'
            '<table><tr><th>Class</th><th class="n">Risk</th><th></th><th>Severity</th><th class="n">WMC</th>'
            f'<th class="n">CBO</th><th class="n">LCOM*</th><th>Findings</th></tr>{rows}</table></div>')


def page_dashboard(analysis: dict) -> str:
    m = analysis["measures"]["project"]
    return (f'<div class="row">{_gate_card(analysis)}{_tiles(m)}</div>'
            f'<div class="row" style="margin-top:16px">{_top_table(analysis)}{_hotspots(analysis)}</div>')


def _epicentre(classes: List[dict]) -> Optional[dict]:
    top = max(classes, key=lambda c: c["metrics"]["efferent_couplings"], default=None)
    return top if top and top["metrics"]["efferent_couplings"] > 8 else None


def page_matrix(analysis: dict) -> str:
    by_q = {c["qualname"]: c for c in analysis["report"]["classes"]}
    order = sorted(by_q.values(), key=lambda c: (-c["metrics"]["efferent_couplings"],
                                                  -c["metrics"]["afferent_couplings"], c["name"]))
    epi = _epicentre(order)
    idx = {c["qualname"]: i for i, c in enumerate(order)}
    head = "".join(f'<th class="c{" hotl" if epi and c is epi else ""}">{escape(c["name"])}</th>' for c in order)
    body = []
    for c in order:
        cells = []
        for d in order:
            n = c["refCounts"].get(d["qualname"], 0)
            hot = epi is not None and (c is epi or d is epi)
            if c is d:
                cells.append('<td class="diag"></td>')
            elif n:
                alpha = min(1.0, 0.25 + 0.15 * n)
                color = "208,47,58" if (epi is not None and c is epi) else "37,99,235"
                cells.append(f'<td style="background:rgba({color},{alpha:.2f});color:#fff;font-weight:600">{n}</td>')
            else:
                cells.append(f'<td class="{"hot" if hot else ""}"></td>')
        label = (f'{escape(c["name"])} <span class="sub">Ce={c["metrics"]["efferent_couplings"]} '
                 f'Ca={c["metrics"]["afferent_couplings"]}</span>')
        body.append(f'<tr><th class="r{" hotl" if epi and c is epi else ""}">{label}</th>{"".join(cells)}</tr>')
    verdict = (f'<span class="err">Epicentre of chaos: <b>{escape(epi["name"])}</b> &mdash; '
               f'depends on {epi["metrics"]["efferent_couplings"]} classes (CBO={epi["metrics"]["coupling_between_objects"]}, '
               f'LCOM*={epi["metrics"]["cohesion_in_methods"]:.2f})</span>') if epi else \
        (f'<span class="ok">&#10004; No epicentre: max efferent coupling Ce = '
         f'{max(c["metrics"]["efferent_couplings"] for c in order)} &le; 8</span>')
    graph = _graph_svg(order, epi)
    return f"""<div class="card" style="margin-bottom:16px"><h2>Coupling Matrix (class-level DSM)</h2>
<div class="sub">Row <b>uses</b> column; number = static references (type hints, instantiation, inheritance, calls).
Rows sorted by efferent coupling Ce. {len(order)} classes.</div><div style="margin:8px 0">{verdict}</div>
<div class="legend sub"><span><i class="sw" style="background:rgba(208,47,58,.8)"></i>dependency of epicentre</span>
<span><i class="sw" style="background:rgba(37,99,235,.7)"></i>other dependency</span><span><i class="sw" style="background:#cfd5dd"></i>diagonal</span></div>
<div style="overflow:auto;margin-top:8px"><table class="dsm" style="width:auto"><tr><th></th>{head}</tr>{"".join(body)}</table></div></div>
<div class="card"><h2>Dependency graph</h2><div class="sub">Each edge = class-to-class dependency. Red = edges of the epicentre.</div>{graph}</div>"""


def _graph_svg(order: List[dict], epi: Optional[dict]) -> str:
    centre = epi or order[0]
    ring = [c for c in order if c is not centre]
    ry = 255 + max(0, len(order) - 28) * 9
    w, h, cx, cy, r = 1180, 2 * ry + 130, 590, ry + 65, 255
    pos = {centre["qualname"]: (cx, cy)}
    for i, c in enumerate(ring):
        a = -math.pi / 2 + 2 * math.pi * i / max(len(ring), 1)
        pos[c["qualname"]] = (cx + r * 1.55 * math.cos(a), cy + ry * math.sin(a))
    lines, nodes = [], []
    for c in order:
        for target in c["refCounts"]:
            if target in pos and target != c["qualname"]:
                (x1, y1), (x2, y2) = pos[c["qualname"]], pos[target]
                red = epi is not None and c is epi
                lines.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
                             f'stroke="{"#d02f3a" if red else "#93a4ba"}" stroke-width="{1.6 if red else 0.9}" '
                             f'stroke-opacity="{0.85 if red else 0.55}" marker-end="url(#{"ar" if red else "ag"})"/>')
    for c in order:
        x, y = pos[c["qualname"]]
        is_c = c is centre
        fill = "#d02f3a" if (epi is not None and is_c) else ("#1e2a3b" if is_c else
                                                             {"interface": "#7c5cc4", "dataclass": "#0f8b8d"}.get(c["kind"], "#2563eb"))
        rad = 9 if is_c else 5.5
        anchor = "middle" if is_c else ("start" if x > cx + 5 else ("end" if x < cx - 5 else "middle"))
        dx = 0 if is_c else (9 if anchor == "start" else (-9 if anchor == "end" else 0))
        dy = 24 if is_c else (4 if anchor != "middle" else (-11 if y < cy else 19))
        weight = 700 if is_c else 500
        nodes.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rad}" fill="{fill}"/>'
                     f'<text x="{x + dx:.0f}" y="{y + dy:.0f}" text-anchor="{anchor}" font-size="{12 if is_c else 10.5}" '
                     f'font-weight="{weight}" fill="#1f2933">{escape(c["name"])}</text>')
    defs = ('<defs><marker id="ar" viewBox="0 0 10 10" refX="16" refY="5" markerWidth="5" markerHeight="5" orient="auto">'
            '<path d="M0,0L10,5L0,10z" fill="#d02f3a"/></marker><marker id="ag" viewBox="0 0 10 10" refX="14" refY="5" '
            'markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0L10,5L0,10z" fill="#93a4ba"/></marker></defs>')
    legend = ('<g font-size="11" fill="#4b5867"><circle cx="16" cy="16" r="5" fill="#2563eb"/><text x="26" y="20">class</text>'
              '<circle cx="76" cy="16" r="5" fill="#7c5cc4"/><text x="86" y="20">interface / Protocol</text>'
              '<circle cx="210" cy="16" r="5" fill="#0f8b8d"/><text x="220" y="20">DTO (dataclass)</text></g>')
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{defs}{legend}{"".join(lines)}{"".join(nodes)}</svg>'


def page_classes(analysis: dict) -> str:
    new = set(analysis["newCode"]["classes"])
    keys = ["wmc", "coupling_between_objects", "afferent_couplings", "efferent_couplings", "instability",
            "cohesion_in_methods", "lcom4", "rfc", "dit", "noc", "pim", "nmo", "nma", "six"]
    titles = ["WMC", "CBO", "Ca", "Ce", "I", "LCOM*", "LCOM4", "RFC", "DIT", "NOC", "PIM", "NMO", "NMA", "SIX"]
    rows = "".join(
        f'<tr><td>{escape(c["name"])}{"<span class=new></span>" if c["qualname"] in new else ""}</td>'
        f'<td class="sub mono">{escape(c["path"].replace("src/shopflow/", ""))}</td><td class="sub">{c["kind"]}</td>'
        + "".join(_cell(c["metrics"], k, c["kind"]) for k in keys) + "</tr>"
        for c in sorted(analysis["report"]["classes"], key=lambda c: (c["path"], c["line"])))
    head = "".join(f'<th class="n">{t}</th>' for t in titles)
    return (f'<div class="card"><h2>Chidamber-Kemerer &amp; Lorenz-Kidd metrics per class</h2>'
            f'<table><tr><th>Class</th><th>File</th><th>Kind</th>{head}</tr>{rows}</table>'
            '<div class="sub" style="margin-top:6px">Thresholds: CBO &le; 8 green, &gt; 15 critical; LCOM* &le; 0.2 green, '
            '&gt; 0.8 critical; DIT &ge; 3 critical; PIM &gt; 20 critical. <span class="new"></span> new code</div></div>')


def page_inheritance(analysis: dict) -> str:
    classes = analysis["report"]["classes"]
    by_q = {c["qualname"]: c for c in classes}
    chains = [c for c in classes if c["metrics"]["dit"] >= 2 and any(b in by_q for b in c["bases"])
              and c["kind"] != "interface"]
    blocks = []
    for c in sorted(chains, key=lambda c: -c["metrics"]["dit"]):
        if any(c["qualname"] in o["bases"] for o in chains):
            continue                                   # показуємо лише листки ланцюжків
        chain, cur = [c], c
        while True:
            parents = [by_q[b] for b in cur["bases"] if b in by_q and by_q[b]["kind"] != "interface"]
            if not parents:
                break
            cur = parents[0]
            chain.append(cur)
        rows = "".join(
            f'<tr><td style="padding-left:{8 + 22 * i}px">{"&#8627; " if i else ""}<b>{escape(k["name"])}</b></td>'
            + "".join(_cell(k["metrics"], key) for key in ("dit", "noc", "pim", "nmo", "nma", "nmi", "six"))
            + f'<td class="sub">{escape(", ".join(k["overridden"]) or "-")}</td></tr>'
            for i, k in enumerate(reversed(chain)))
        blocks.append(f'<div class="card" style="margin-bottom:14px"><h2>Hierarchy: {" &rarr; ".join(escape(k["name"]) for k in reversed(chain))}</h2>'
                      '<table><tr><th>Class</th><th class="n">DIT</th><th class="n">NOC</th><th class="n">PIM</th>'
                      '<th class="n">NMO</th><th class="n">NMA</th><th class="n">NMI</th><th class="n">SIX</th>'
                      f'<th>Overridden concrete methods</th></tr>{rows}</table></div>')
    max_dit = max((c["metrics"]["dit"] for c in classes if c["kind"] == "class"
                   and not any(b not in by_q for b in c["bases"])), default=1)
    if not blocks:
        blocks.append(f'<div class="card"><h2>Hierarchies</h2><div class="ok">&#10004; No project inheritance chains. '
                      f'Max DIT of project classes = {max_dit}; total overridden concrete methods NMO = '
                      f'{analysis["measures"]["project"]["nmo"]}. Behaviour is reused via composition.</div></div>')
    note = ('<div class="sub" style="margin-top:4px">Lorenz-Kidd: PIM - public interface size incl. inherited; '
            'NMO - overridden concrete methods; NMA - added; NMI - inherited; SIX = NMO&middot;DIT/NM (&gt; 0.15 = anomaly). '
            'Implementing a Protocol/ABC contract does not increase DIT.</div>')
    return "".join(blocks) + note


def page_activity(store, project: str) -> str:
    items = store.analyses(project)
    rows = []
    for a in reversed(items):
        m = a["measures"]["project"]
        ok = a["qualityGate"]["status"] == "OK"
        rows.append(f'<tr><td>{a["date"][:19].replace("T", " ")}</td><td><span class="chip {escape(a["label"])}">'
                    f'{escape(a["label"])}</span></td><td class="mono">{(a.get("revision") or "-")[:8]}</td>'
                    f'<td style="white-space:normal">{escape(a.get("commitMessage") or "-")}</td>'
                    f'<td class="{"ok" if ok else "err"}"><span class="dot" style="background:{"#1f9d55" if ok else "#d02f3a"}"></span>'
                    f'{"Passed" if ok else "Failed"}</td><td class="n">{m["efferent_couplings"]}</td><td class="n">{m["coupling_between_objects"]}</td>'
                    f'<td class="n">{m["cohesion_in_methods"]:.2f}</td><td class="n">{m["dit"]}</td><td class="n">{m["nmo"]}</td>'
                    f'<td class="n">{m.get("new_coupling_between_objects", "-")}</td>'
                    f'<td class="n">{m["tests"] - m["test_errors"] - m["test_failures"]}/{m["tests"]}</td></tr>')
    chart = _trend_svg(items)
    return (chart + '<div class="card"><h2>Activity (analyses history)</h2><table><tr><th>Date</th><th>Event</th><th>Revision</th>'
            '<th>Commit</th><th>Quality Gate</th><th class="n">max Ce</th><th class="n">max CBO</th><th class="n">max LCOM*</th><th class="n">max DIT</th>'
            '<th class="n">&Sigma;NMO</th><th class="n">CBO new code</th><th class="n">Tests</th></tr>'
            + "".join(rows) + "</table></div>")


def _trend_svg(items: List[dict]) -> str:
    if len(items) < 2:
        return ""
    w, h, left, top, bottom = 1100, 250, 60, 20, 60
    n = len(items)
    xs = [left + 30 + i * (w - left - 110) / (n - 1) for i in range(n)]
    series = [("max efferent coupling Ce", "efferent_couplings", "#d02f3a"),
              ("max WMC", "wmc", "#7c5cc4"), ("max DIT x5", "dit", "#b26b00"), ("NMO", "nmo", "#0f8b8d")]
    vmax = max(max(a["measures"]["project"][k] * (5 if k == "dit" else 1) for a in items) for _n, k, _c in series)
    vmax = max(vmax, 1)

    def y(v: float) -> float:
        return top + (h - top - bottom) * (1 - v / vmax)

    parts = [f'<line x1="{left}" y1="{y(t * vmax / 4):.0f}" x2="{w - 20}" y2="{y(t * vmax / 4):.0f}" stroke="#edf0f3"/>'
             f'<text x="{left - 8}" y="{y(t * vmax / 4) + 4:.0f}" text-anchor="end" font-size="10" fill="#6b7785">'
             f'{t * vmax / 4:.0f}</text>' for t in range(5)]
    for name, key, color in series:
        pts = " ".join(f"{x:.0f},{y(a['measures']['project'][key] * (5 if key == 'dit' else 1)):.0f}" for x, a in zip(xs, items))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2"/>')
        parts += [f'<circle cx="{x:.0f}" cy="{y(a["measures"]["project"][key] * (5 if key == "dit" else 1)):.0f}" r="3.5" fill="{color}"/>'
                  for x, a in zip(xs, items)]
    for x, a in zip(xs, items):
        ok = a["qualityGate"]["status"] == "OK"
        parts.append(f'<rect x="{x - 34:.0f}" y="{h - bottom + 14}" width="68" height="18" rx="9" fill="{"#1f9d55" if ok else "#d02f3a"}"/>'
                     f'<text x="{x:.0f}" y="{h - bottom + 27}" text-anchor="middle" font-size="10.5" fill="#fff" font-weight="600">'
                     f'{escape(a["label"])}</text><text x="{x:.0f}" y="{h - bottom + 46}" text-anchor="middle" font-size="10" '
                     f'fill="#6b7785">{a["date"][11:16]} {(a.get("revision") or "")[:7]}</text>')
    legend = "".join(f'<span><i class="sw" style="background:{c}"></i>{escape(nm)}</span>' for nm, _k, c in series)
    return (f'<div class="card" style="margin-bottom:16px"><h2>Design trend: Baseline &rarr; FAIL &rarr; PASS</h2>'
            f'<div class="legend sub">{legend}</div><svg width="{w}" height="{h}">{"".join(parts)}</svg></div>')


def page_projects(store) -> str:
    cards = []
    for key, items in store.projects.items():
        a = items[-1]
        ok = a["qualityGate"]["status"] == "OK"
        cards.append(f'<div class="card" style="margin-bottom:12px"><a href="/dashboard?id={key}"><b style="font-size:15px">'
                     f'{escape(a["projectName"])}</b></a> <span class="sub mono">{escape(key)}</span>'
                     f'<div class="badge {a["qualityGate"]["status"]}" style="font-size:14px;padding:4px 10px;margin-left:12px">'
                     f'{"Passed" if ok else "Failed"}</div><div class="sub">{len(items)} analyses, last {a["date"][:16]}</div></div>')
    body = "".join(cards) or '<div class="card">No projects yet. Run <span class="mono">python sonar_scanner.py</span>.</div>'
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>Projects - {SERVER_NAME}</title><style>{CSS}</style>'
            f'</head><body><div class="nav"><span class="brand">{SERVER_NAME}</span><span class="muted">v{__version__}</span>'
            f'</div><div class="wrap">{body}</div></body></html>')


def render_page(route: str, params: Dict[str, str], store) -> Optional[str]:
    if route in ("/", ""):
        return None
    if route == "/projects":
        return page_projects(store)
    project = params.get("id", "")
    items = store.analyses(project)
    if not items:
        return page_projects(store)
    analysis = store.get(params["analysis"]) if params.get("analysis") else items[-1]
    analysis = analysis or items[-1]
    tab = route.strip("/")
    pages = {"dashboard": lambda: page_dashboard(analysis), "hotspots": lambda: page_hotspots(analysis),
             "matrix": lambda: page_matrix(analysis),
             "classes": lambda: page_classes(analysis), "inheritance": lambda: page_inheritance(analysis),
             "activity": lambda: page_activity(store, project)}
    if tab not in pages:
        return page_projects(store)
    return _layout(store, project, analysis, tab, pages[tab]())
