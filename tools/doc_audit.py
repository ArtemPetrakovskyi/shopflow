"""Аудит актуальності документації (Documentation Decay / Dead Documentation) на основі Git CLI.

    python tools/doc_audit.py                 -> таблиця метрик + перевірки + вердикт PASS/FAIL (код виходу 0/1)
    python tools/doc_audit.py --report docs/audit/doc_audit_report.md

Реєстр документів: docs/doc_registry.json. Метрики для кожного артефакта:
  * Last Updated Age  — git log -1 --format=%cs -- <файл>; > 90 днів підозрілий, > 180 — застарілий;
  * Code-Doc Change Ratio — коміти коду покритих шляхів проти комітів документа;
  * Code-after-Doc   — коміти коду після останнього оновлення документа (правило «зміна коду = зміна документації»);
  * Access Evidence   — споживачі (люди/скрипти) + вхідні посилання (git grep).
Структурні перевірки (Documentation as Code): мертві посилання на неіснуючі класи, покриття модулів і
HTTP-маршрутів у SDD, змінних середовища в ISD, рядки регламенту в maintenance.md, прогалини аудиторій.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "docs" / "doc_registry.json"
LIVING_VERDICTS = {"update"}
WARNING_FLAGS = ("SUSPICIOUS",)                      # > 90 днів — сигнал до перегляду; FAIL дає STALE і прострочений цикл
CLASS_HINT = re.compile(r"\b([A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)*(?:Service|Exporter|Processor|Repository|Renderer|Calculator|"
                        r"Converter|Gateway|Checker|Engine|Ledger|Detector|Store|Sender|Logger))\b")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def existing(paths: list[str]) -> list[str]:
    return [p for p in paths if (ROOT / p).exists() or "*" in p]


def metrics(art: dict, today: date) -> dict:
    paths = existing(art["paths"])
    if not paths:
        return {"last": "—", "age": None, "doc_commits": 0, "code_commits": 0, "after": 0, "refs": 0}
    last = git("log", "-1", "--format=%cs", "--", *paths)
    last_sha = git("log", "-1", "--format=%H", "--", *paths)
    covers = existing(art.get("covers", []))
    doc_commits = len(git("log", "--oneline", "--", *paths).splitlines())
    code_commits = len(git("log", "--oneline", "--", *covers).splitlines()) if covers else 0
    after = len(git("log", "--oneline", f"{last_sha}..HEAD", "--", *covers).splitlines()) if covers and last_sha else 0
    needle = Path(art["paths"][0]).name
    refs = 0
    if "*" not in needle:
        refs = len([f for f in git("grep", "-l", "-F", needle, "--", ".", ":!reports").splitlines()
                    if f not in art["paths"]])
    age = (today - date.fromisoformat(last)).days if last else None
    return {"last": last or "—", "age": age, "doc_commits": doc_commits, "code_commits": code_commits,
            "after": after, "refs": refs}


def flags(art: dict, m: dict) -> list[str]:
    out = []
    living = art["verdict"] in LIVING_VERDICTS
    if m["age"] is not None and living:
        if m["age"] > 180:
            out.append("STALE>180d")
        elif m["age"] > 90:
            out.append("SUSPICIOUS>90d")
    if living and m["after"] > 0:
        out.append(f"DRIFT:{m['after']} code commit(s) after doc")
    if living and m["code_commits"] - m["doc_commits"] > 20:
        out.append("STRUCTURAL-DRIFT>20")
    if not art.get("consumers") and art["verdict"] not in ("delete", "deprecated"):
        out.append("DEAD:no consumer")
    return out


def code_classes() -> set[str]:
    names = set()
    for f in list((ROOT / "src").rglob("*.py")) + list((ROOT / "ooaudit").glob("*.py")) + list((ROOT / "tools").glob("*.py")):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ClassDef):
                names.add(node.name)
    return names


def dangling_references(registry: dict) -> list[str]:
    """Documentation Decay: живий документ згадує клас, якого в коді вже немає."""
    known, issues = code_classes(), []
    for art in registry["artifacts"]:
        if art["verdict"] not in LIVING_VERDICTS or art["kind"] != "product" or art.get("history"):
            continue                                # ADR legitimately describes the system at decision time
        for p in existing(art["paths"]):
            files = [ROOT / p] if "*" not in p else list(ROOT.glob(p))
            for f in files:
                if not f.is_file():
                    continue
                text = f.read_text(encoding="utf-8")
                if f.suffix == ".py":
                    text = "\n".join(ast.get_docstring(n) or "" for n in ast.walk(ast.parse(text))
                                     if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)))
                for name in sorted(set(CLASS_HINT.findall(text)) - known):
                    issues.append(f"{f.relative_to(ROOT).as_posix()}: згадує неіснуючий клас {name}")
    return issues


def structural_checks() -> list[tuple[str, bool, str]]:
    checks = []
    sdd, isd = ROOT / "docs" / "sdd.md", ROOT / "docs" / "isd.md"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    checks.append(("SDD існує (docs/sdd.md)", sdd.exists(), ""))
    checks.append(("ISD існує (docs/isd.md)", isd.exists(), ""))
    adrs = sorted((ROOT / "docs" / "architecture" / "adr").glob("*.md")) if (ROOT / "docs" / "architecture" / "adr").exists() else []
    checks.append(("ADR ≥ 2 (docs/architecture/adr)", len(adrs) >= 2, f"ADR: {len(adrs)}"))
    if sdd.exists():
        text = sdd.read_text(encoding="utf-8")
        modules = sorted({p.name for p in list((ROOT / "src" / "shopflow").rglob("*.py")) + list((ROOT / "ooaudit").glob("*.py"))
                          if p.name != "__init__.py"} | {"main.py", "metric_server.py", "sonar_scanner.py", "fetch_metrics.py"})
        missing = [m for m in modules if m not in text]
        checks.append(("SDD посилається на ISD", "isd.md" in text, ""))
        checks.append(("SDD описує всі модулі", not missing, ", ".join(missing) or f"модулів: {len(modules)}"))
        server = (ROOT / "ooaudit" / "server.py").read_text(encoding="utf-8")
        handlers = re.findall(r"def api_(get|post)_(\w+)\(", server)
        documented = {(v.lower(), r[5:].replace("/", "_")) for v, r in re.findall(r"`(GET|POST) (/api/[\w/]+)", text)}
        undocumented = [f"{v.upper()} → api_{v}_{h}()" for v, h in handlers if (v, h) not in documented]
        checks.append(("SDD описує всі HTTP-маршрути", not undocumented, ", ".join(undocumented) or f"маршрутів: {len(handlers)}"))
    if isd.exists():
        text = isd.read_text(encoding="utf-8")
        env = set()
        for f in [*ROOT.glob("*.py"), *(ROOT / "ooaudit").glob("*.py"), *(ROOT / "src").rglob("*.py")]:
            env |= set(re.findall(r"(?:os\.environ\.get|os\.getenv)\(\s*[\"'](\w+)", f.read_text(encoding="utf-8")))
            env |= set(re.findall(r"os\.environ\[\s*[\"'](\w+)", f.read_text(encoding="utf-8")))
        missing = sorted(v for v in env if v not in text)
        checks.append(("ISD описує всі змінні середовища", not missing, ", ".join(missing) or f"змінних: {len(env)}"))
        missing_r = sorted(v for v in env if v not in readme)
        checks.append(("README описує змінні запуску", not missing_r, ", ".join(missing_r) or "ok"))
    return checks


def maintenance_checks(registry: dict, today: date) -> list[tuple[str, bool, str]]:
    path = ROOT / "docs" / "maintenance.md"
    if not any(a.get("regime") for a in registry["artifacts"]):
        return []                                   # регламент ще не запроваджено (Завдання 3)
    if not path.exists():
        return [("Регламент docs/maintenance.md існує", False, "")]
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip(" `*") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[3]):
            rows[cells[0]] = (cells[1], int(re.sub(r"\D", "", cells[2]) or 0), date.fromisoformat(cells[3]))
    living = [a for a in registry["artifacts"] if a["verdict"] in LIVING_VERDICTS and a.get("regime")]
    missing = [a["name"] for a in living if a["name"] not in rows]
    overdue = [n for n, (_o, cycle, last) in rows.items() if cycle and (today - last).days > cycle]
    return [("Регламент docs/maintenance.md існує", True, f"документів: {len(rows)}"),
            ("Кожен документ паспорта має власника і цикл", not missing, ", ".join(missing) or "ok"),
            ("Немає прострочених переглядів", not overdue, ", ".join(overdue) or "ok")]


def answered(ref: str | None) -> bool:
    """Документ існує, а якщо задано якір (файл#Розділ) — у ньому є заголовок із цим текстом."""
    if not ref:
        return False
    path, _, anchor = ref.partition("#")
    f = ROOT / path
    if not f.exists():
        return False
    return not anchor or any(l.lstrip().startswith("#") and anchor.lower() in l.lower()
                             for l in f.read_text(encoding="utf-8").splitlines())


def audience_checks(registry: dict) -> list[tuple[str, bool, str]]:
    out = []
    for aud in registry.get("audience_matrix", []):
        gaps = [q["q"] for q in aud["questions"] if not answered(q.get("doc"))]
        out.append((f"Аудиторія «{aud['audience']}» покрита", not gaps, "; ".join(gaps) or f"питань: {len(aud['questions'])}"))
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--report")
    ap.add_argument("--today", help="YYYY-MM-DD (за замовчуванням — сьогодні)")
    args = ap.parse_args()
    today = date.fromisoformat(args.today) if args.today else date.today()
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))

    rows, problems, warnings = [], [], []
    print(f"DOCUMENTATION CURRENCY AUDIT · {today} · HEAD {git('rev-parse', '--short', 'HEAD')}")
    print(f"{'Документ':<30}{'Оновлено':<12}{'Вік':>5}{'Doc':>5}{'Code':>6}{'Після':>7}{'Refs':>6}  Вердикт / прапорці")
    for art in registry["artifacts"]:
        m = metrics(art, today)
        f = flags(art, m)
        problems += [f"{art['name']}: {x}" for x in f if not x.startswith(WARNING_FLAGS)]
        warnings += [x for x in f if x.startswith(WARNING_FLAGS)]
        age = "—" if m["age"] is None else f"{m['age']}д"
        print(f"{art['name'][:29]:<30}{m['last']:<12}{age:>5}{m['doc_commits']:>5}{m['code_commits']:>6}{m['after']:>7}"
              f"{m['refs']:>6}  {art['verdict']:<10} {' '.join(f) or 'OK'}")
        rows.append((art, m, f))

    checks = structural_checks() + maintenance_checks(registry, today) + audience_checks(registry)
    for issue in dangling_references(registry):
        checks.append(("Мертве посилання (Decay)", False, issue))
    print("\nСтруктурні перевірки (Documentation as Code):")
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}{' — ' + detail if detail else ''}")
    failed = [c for c in checks if not c[1]] + problems
    verdict = "PASS" if not failed else "FAIL"
    warn = f", попереджень: {len(warnings)}" if warnings else ""
    print(f"\nDOCUMENTATION GATE: {verdict}  (прапорців метрик: {len(problems)}, провалених перевірок: "
          f"{sum(not c[1] for c in checks)}{warn})")

    if args.report:
        lines = [f"# Documentation Currency Audit — {today}", "", f"HEAD `{git('rev-parse', '--short', 'HEAD')}` · **{verdict}**", "",
                 "| Документ | Тип | Категорія | Оновлено | Вік, дн | Коміти doc | Коміти code | Code після doc | Refs | Вердикт | Прапорці |",
                 "|---|---|---|---|---|---|---|---|---|---|---|"]
        for art, m, f in rows:
            lines.append(f"| {art['name']} | {art['kind']} | {art['category']} | {m['last']} | {m['age'] if m['age'] is not None else '—'} | "
                         f"{m['doc_commits']} | {m['code_commits']} | {m['after']} | {m['refs']} | {art['verdict']} | {', '.join(f) or 'OK'} |")
        lines += ["", "| Перевірка | Результат | Деталі |", "|---|---|---|"]
        lines += [f"| {n} | {'PASS' if ok else 'FAIL'} | {d} |" for n, ok, d in checks]
        out = ROOT / args.report
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
