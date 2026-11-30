"""Експлуатаційні операції сервера метрик ooaudit (ЛР12): моніторинг, алерти, SLO, резервні копії, restore drill.

    python tools/ops.py probe   [--url http://localhost:9000] [--interval 30] [--count 0]   синтетичні проби + алерт OoauditDown
    python tools/ops.py alerts                                                            стан усіх алертів каталогу (docs/slo.yaml)
    python tools/ops.py slo     [--check] [--window-days 30]                              SLI / SLO / SLA і бюджет помилок
    python tools/ops.py backup  --type full|incr [--dest DIR] [--no-encrypt]              резервна копія сховища (ISD §9)
    python tools/ops.py restore --target DIR [--from DIR] [--at 2026-11-30T08:00:00Z]     відновлення ланцюжка full + incr
    python tools/ops.py drill                                                             тестове відновлення з виміром RTO (ISD §10)

Runbook: docs/runbooks/RB-001.md. Рівень автоматизації — 1 (скриптований): рішення приймає черговий.
Лише стандартна бібліотека Python; шифрування копій — openssl (є в Git for Windows), ключ у OOAUDIT_BACKUP_KEY.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ooaudit.util import DEFAULT_TOKEN, data_dir, default_port, force_utf8_stdout, read_properties  # noqa: E402

try:                                                     # журнал запитів сервера з'являється в API 1.6.0 (RFC-001)
    from ooaudit.telemetry import read_records
except ImportError:                                      # pragma: no cover - checkout до RFC-001
    read_records = None

SLO_SPEC = ROOT / "docs" / "slo.yaml"
RUNBOOK_DIR = ROOT / "docs"
MINUTES_PER_DAY = 1440


# ===================================================================== час і журнали
def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_z(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_z(text: str) -> datetime:
    text = text.replace("Z", "+00:00")
    if "." in text:
        head, tail = text.split(".", 1)
        text = head + tail[tail.index("+"):] if "+" in tail else head
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_jsonl(path: Path, since: datetime | None = None) -> list[dict]:
    out = []
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rec = json.loads(raw)
        except ValueError:
            continue
        if since is None or parse_z(rec["ts"]) >= since:
            out.append(rec)
    return out


def store_dir() -> Path:
    return data_dir(ROOT)


def probe_log_path() -> Path:
    return Path(os.environ.get("OOAUDIT_PROBE_LOG") or store_dir() / "probe.jsonl")


def access_log_file() -> Path:
    return Path(os.environ.get("OOAUDIT_ACCESS_LOG") or store_dir() / "access.jsonl")


def backup_root() -> Path:
    return Path(os.environ.get("OOAUDIT_BACKUP_DIR") or ROOT / ".backups")


# ===================================================================== YAML-підмножина для docs/slo.yaml
def _scalar(text: str):
    text = text.strip()
    if not text:
        return None
    if text[0] in "\"'":
        return text[1:-1].replace('\\"', '"') if text[0] == '"' else text[1:-1].replace("''", "'")
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d*", text):
        return float(text)
    return text


def _strip_comment(line: str) -> str:
    quote = None
    for i, ch in enumerate(line):
        if ch in "\"'" and quote is None:
            quote = ch
        elif ch == quote:
            quote = None
        elif ch == "#" and quote is None and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def load_yaml_subset(text: str):
    """Відображення, списки відображень/скалярів, скаляри в один рядок, коментарі #. Цього достатньо для slo.yaml
    (стандартна бібліотека не має YAML; результат звіряється з PyYAML у tests/test_ops.py)."""
    lines = [(len(raw) - len(raw.lstrip(" ")), raw.strip())
             for raw in (_strip_comment(r) for r in text.splitlines()) if raw.strip()]
    pos = 0

    def block(indent: int):
        nonlocal pos
        if lines[pos][1].startswith("- "):
            items = []
            while pos < len(lines) and lines[pos][0] == indent and lines[pos][1].startswith("- "):
                body = lines[pos][1][2:]
                if ":" in body and not body.startswith(("\"", "'")) and re.match(r"[\w.-]+:( |$)", body):
                    lines[pos] = (indent + 2, body)              # "- key: v" = відображення з відступом +2
                    items.append(block(indent + 2))
                else:
                    items.append(_scalar(body))
                    pos += 1
            return items
        mapping = {}
        while pos < len(lines) and lines[pos][0] == indent and not lines[pos][1].startswith("- "):
            key, _, rest = lines[pos][1].partition(":")
            pos += 1
            if rest.strip():
                mapping[key.strip()] = _scalar(rest)
            elif pos < len(lines) and lines[pos][0] > indent:
                mapping[key.strip()] = block(lines[pos][0])
            elif pos < len(lines) and lines[pos][0] == indent and lines[pos][1].startswith("- "):
                mapping[key.strip()] = block(indent)
            else:
                mapping[key.strip()] = None
        return mapping

    return block(lines[0][0]) if lines else {}


def load_spec(path: Path = SLO_SPEC) -> dict:
    return load_yaml_subset(path.read_text(encoding="utf-8"))


# ===================================================================== SLO / бюджет помилок
def budget_minutes(slo: float, window_days: int) -> float:
    """Error Budget = (100% − SLO) × календарний час вікна."""
    return round((100.0 - slo) / 100.0 * window_days * MINUTES_PER_DAY, 1)


def check_spec(spec: dict) -> list[str]:
    problems = []
    window = spec.get("window_days")
    if not isinstance(window, int) or window <= 0:
        problems.append("window_days має бути додатним цілим")
        window = 30
    ids = set()
    for sli in spec.get("slis") or []:
        sid = sli.get("id", "?")
        ids.add(sid)
        for field in ("id", "definition", "good", "total", "source", "slo", "sla", "error_budget_minutes"):
            if sli.get(field) in (None, ""):
                problems.append(f"SLI {sid}: немає поля {field}")
        slo, sla = sli.get("slo"), sli.get("sla")
        if isinstance(slo, (int, float)) and isinstance(sla, (int, float)):
            if not sla < slo < 100:
                problems.append(f"SLI {sid}: має бути SLA < SLO < 100 (SLA {sla}, SLO {slo})")
            expected = budget_minutes(slo, window)
            if abs(float(sli.get("error_budget_minutes") or 0) - expected) > 0.05:
                problems.append(f"SLI {sid}: error_budget_minutes {sli.get('error_budget_minutes')} ≠ (100−{slo})% × {window} дн = {expected}")
    if len(ids) < 3:
        problems.append(f"потрібно щонайменше 3 SLI, є {len(ids)}")
    levels = [lvl.get("consumed_pct") for lvl in (spec.get("error_budget_policy") or {}).get("levels") or []]
    if not levels or levels != sorted(levels) or 100 not in levels:
        problems.append("error_budget_policy.levels: пороги мають зростати і містити 100 (change freeze)")
    alerts = spec.get("alerts") or []
    if len(alerts) < 3:
        problems.append(f"потрібно щонайменше 3 алерти, є {len(alerts)}")
    for alert in alerts:
        name = alert.get("name", "?")
        for field in ("name", "condition", "severity", "role", "runbook", "rule", "threshold"):
            if alert.get(field) in (None, ""):
                problems.append(f"алерт {name}: немає поля {field}")
        page, _, anchor = str(alert.get("runbook") or "").partition("#")
        target = RUNBOOK_DIR / page
        if not page or not target.exists():
            problems.append(f"алерт {name}: runbook {page or '—'} не існує («алерт без runbook — це шум»)")
            continue
        text = target.read_text(encoding="utf-8")
        if anchor and "{#" + anchor + "}" not in text:
            problems.append(f"алерт {name}: у {page} немає розділу #{anchor}")
        if f"`{name}`" not in text:
            problems.append(f"алерт {name}: відсутній у каталозі алертів {page}")
        if alert.get("sli") and alert["sli"] not in ids:
            problems.append(f"алерт {name}: невідомий SLI {alert['sli']}")
    return problems


def policy_state(spec: dict, consumed_pct: float) -> dict:
    current = None
    for level in (spec.get("error_budget_policy") or {}).get("levels") or []:
        if consumed_pct >= level["consumed_pct"]:
            current = level
    return current or {"state": "NORMAL", "action": ""}


def probe_interval(records: list[dict]) -> float:
    stamps = [parse_z(r["ts"]) for r in records]
    gaps = sorted((b - a).total_seconds() for a, b in zip(stamps, stamps[1:]) if (b - a).total_seconds() > 0)
    return gaps[len(gaps) // 2] if gaps else 30.0


def sli_values(spec: dict, since: datetime) -> dict:
    """Фактичні значення SLI за спостережене вікно: проби (availability) і журнал запитів (latency, analyses)."""
    out = {}
    probes = read_jsonl(probe_log_path(), since)
    interval = probe_interval(probes)
    bad = sum(1 for p in probes if not p["ok"])
    out["availability"] = {"good": len(probes) - bad, "total": len(probes), "bad_minutes": round(bad * interval / 60, 1),
                           "first": probes[0]["ts"] if probes else None, "interval_s": interval}
    records = []
    if read_records is not None:
        for part in (access_log_file().with_name(access_log_file().name + ".1"), access_log_file()):
            records.extend(read_records(part, since))
    api = [r for r in records if r.get("route", "").startswith("/api/") and r.get("method") != "OPTIONS"]
    gets = [r for r in api if r["method"] == "GET"]
    threshold = next((s.get("threshold_ms", 300) for s in spec["slis"] if s["id"] == "latency"), 300)
    submits = [r for r in api if r["method"] == "POST" and r["route"] == "/api/ce/submit"]
    out["latency"] = {"good": sum(1 for r in gets if r["ms"] < threshold), "total": len(gets),
                      "first": gets[0]["ts"] if gets else None}
    out["analysis_success"] = {"good": sum(1 for r in submits if r["status"] == 200), "total": len(submits),
                               "first": submits[0]["ts"] if submits else None}
    out["_errors_5xx"] = {"bad": sum(1 for r in api if r["status"] >= 500), "total": len(api)}
    return out


def cmd_slo(args) -> int:
    spec = load_spec()
    problems = check_spec(spec)
    window = spec["window_days"]
    if args.check:
        print(f"SLO SPEC CHECK · {SLO_SPEC.relative_to(ROOT).as_posix()} · вікно {window} дн = {window * MINUTES_PER_DAY} хв")
        print(f"{'SLI':<18}{'SLO %':>8}{'SLA %':>8}{'Бюджет SLO, хв':>16}{'Бюджет SLA, хв':>16}{'Буфер, хв':>11}")
        for s in spec["slis"]:
            b_slo, b_sla = budget_minutes(s["slo"], window), budget_minutes(s["sla"], window)
            print(f"{s['id']:<18}{s['slo']:>8}{s['sla']:>8}{b_slo:>16}{b_sla:>16}{round(b_sla - b_slo, 1):>11}")
        print(f"Алерти: {len(spec.get('alerts') or [])}, кожен з runbook: "
              + ", ".join(f"{a['name']} → {a['runbook']}" for a in spec.get("alerts") or []))
        for p in problems:
            print(f"  [FAIL] {p}")
        print(f"SLO SPEC: {'PASS' if not problems else 'FAIL'}")
        return 1 if problems else 0
    now = parse_z(args.now) if args.now else utc_now()
    days = args.window_days or window
    since = now - timedelta(days=days)
    values = sli_values(spec, since)
    print(f"SLO REPORT · {iso_z(now)} · вікно {days} дн ({days * MINUTES_PER_DAY} хв), фактичні дані з {probe_log_path().name}, {access_log_file().name}")
    print(f"{'SLI':<18}{'Добрі/всі':>14}{'SLI, %':>10}{'SLO %':>8}{'SLA %':>8}{'Бюджет, хв':>12}{'Витрачено':>11}{'Залишок, хв':>13}  Стан політики")
    worst = 0.0
    for s in spec["slis"]:
        v = values[s["id"]]
        total, good = v["total"], v["good"]
        sli = 100.0 * good / total if total else 100.0
        budget = budget_minutes(s["slo"], days)
        if s["id"] == "availability":                     # часова SLI: погані хвилини проти бюджету в хвилинах
            spent_min = v["bad_minutes"]
            consumed = 100.0 * spent_min / budget if budget else 0.0
        else:                                             # подієва SLI: погані події проти дозволеної частки
            allowed = (100.0 - s["slo"]) / 100.0 * total
            consumed = 100.0 * (total - good) / allowed if allowed else (0.0 if total == good else 100.0)
            spent_min = round(budget * consumed / 100.0, 1)
        worst = max(worst, consumed)
        state = policy_state(spec, consumed)["state"]
        print(f"{s['id']:<18}{f'{good}/{total}':>14}{sli:>10.3f}{s['slo']:>8}{s['sla']:>8}{budget:>12}{consumed:>10.1f}%"
              f"{max(0.0, budget - spent_min):>13.1f}  {state}{'  · SLA порушено' if sli < s['sla'] and total else ''}")
    level = policy_state(spec, worst)
    print(f"Політика бюджету помилок: {level['state']} — {level.get('action', '')}")
    return 0


# ===================================================================== проби й алерти
def probe_once(url: str, timeout: float) -> dict:
    started = time.perf_counter()
    rec = {"ts": iso_z(utc_now()), "url": f"{url}/api/system/status"}
    try:
        with urllib.request.urlopen(rec["url"], timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            rec.update(status=resp.status, ok=resp.status == 200 and body.get("status") == "UP")
    except urllib.error.HTTPError as exc:
        rec.update(status=exc.code, ok=False, error=f"HTTP {exc.code}")
    except (urllib.error.URLError, OSError, ValueError) as exc:
        reason = getattr(exc, "reason", exc)
        rec.update(status=0, ok=False, error=f"{type(reason).__name__}: {reason}"[:120])
    rec["ms"] = round((time.perf_counter() - started) * 1000, 1)
    if (time.perf_counter() - started) > timeout:
        rec["ok"] = False
    return rec


def alert_by_name(spec: dict, name: str) -> dict:
    return next(a for a in spec["alerts"] if a["name"] == name)


def cmd_probe(args) -> int:
    spec = load_spec()
    down = alert_by_name(spec, "OoauditDown")
    log = Path(args.log) if args.log else probe_log_path()
    url = args.url or f"http://localhost:{default_port()}"
    fails, firing, n = 0, False, 0
    print(f"PROBE {url}/api/system/status кожні {args.interval} с, timeout {args.timeout} с → {log}")
    while True:
        rec = probe_once(url, args.timeout)
        append_jsonl(log, rec)
        fails = 0 if rec["ok"] else fails + 1
        stamp = rec["ts"][11:19]
        print(f"{stamp}Z  {'OK  ' if rec['ok'] else 'FAIL'}  {rec.get('status', 0):>3}  {rec['ms']:>7.1f} ms  {rec.get('error', '')}")
        if fails >= int(down["threshold"]) and not firing:
            firing = True
            event = {"ts": rec["ts"], "alert": down["name"], "state": "FIRING", "severity": down["severity"],
                     "runbook": down["runbook"]}
            append_jsonl(log.with_name("alerts.jsonl"), event)
            print(f"{stamp}Z  ALERT FIRING  {down['name']} [{down['severity']}] → {down['role']} → docs/{down['runbook']}")
        if rec["ok"] and firing:
            firing = False
            append_jsonl(log.with_name("alerts.jsonl"), {"ts": rec["ts"], "alert": down["name"], "state": "RESOLVED"})
            print(f"{stamp}Z  ALERT RESOLVED {down['name']}")
        n += 1
        if args.count and n >= args.count:
            return 0
        time.sleep(args.interval)


def latest_backup_time(root: Path) -> datetime | None:
    stamps = [parse_z(json.loads(p.read_text(encoding="utf-8"))["created"]) for p in root.glob("*.manifest.json")]
    return max(stamps) if stamps else None


def evaluate_alerts(spec: dict, now: datetime) -> list[dict]:
    rows = []
    for a in spec["alerts"]:
        rule, thr = a["rule"], float(a["threshold"])
        value, firing = "—", False
        if rule == "probe_consecutive_failures":
            probes = read_jsonl(probe_log_path(), now - timedelta(hours=1))
            streak = 0
            for p in reversed(probes):
                if p["ok"]:
                    break
                streak += 1
            value, firing = f"{streak} невдалих поспіль", streak >= thr
        elif rule == "error_ratio_5xx":
            since = now - timedelta(minutes=int(a.get("window_minutes", 15)))
            recs = [r for part in (access_log_file(),) for r in (read_records(part, since) if read_records else [])
                    if r.get("route", "").startswith("/api/")]
            bad = sum(1 for r in recs if r["status"] >= 500)
            share = bad / len(recs) if recs else 0.0
            value = f"5xx {bad}/{len(recs)} = {share:.1%}"
            firing = len(recs) >= int(a.get("min_requests", 1)) and share > thr
        elif rule == "backup_age_hours":
            last = latest_backup_time(backup_root())
            age = (now - last).total_seconds() / 3600 if last else None
            value = f"{age:.1f} год" if age is not None else "копій немає"
            firing = age is None or age > thr
        elif rule == "burn_rate":
            sli = next(s for s in spec["slis"] if s["id"] == a.get("sli", "availability"))
            probes = read_jsonl(probe_log_path(), now - timedelta(minutes=int(a.get("window_minutes", 60))))
            bad = sum(1 for p in probes if not p["ok"])
            rate = (bad / len(probes)) / ((100 - sli["slo"]) / 100) if probes else 0.0
            value, firing = f"burn {rate:.1f}×", rate > thr
        rows.append({"name": a["name"], "severity": a["severity"], "state": "FIRING" if firing else "OK",
                     "value": value, "runbook": a["runbook"], "role": a["role"]})
    return rows


def cmd_alerts(args) -> int:
    spec = load_spec()
    now = parse_z(args.now) if args.now else utc_now()
    print(f"ALERTS · {iso_z(now)} · каталог: docs/slo.yaml → docs/runbooks/RB-001.md")
    print(f"{'Алерт':<24}{'Серйозність':<13}{'Стан':<8}{'Значення':<26}Runbook")
    rows = evaluate_alerts(spec, now)
    for r in rows:
        print(f"{r['name']:<24}{r['severity']:<13}{r['state']:<8}{r['value']:<26}docs/{r['runbook']}")
    print(f"FIRING: {sum(1 for r in rows if r['state'] == 'FIRING')}")
    return 0


# ===================================================================== резервні копії
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_files(src: Path) -> dict:
    files = {}
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src).as_posix()
        if p.is_file() and not rel.startswith(("quarantine/", "tmp/")) and not p.name.endswith(".tmp"):
            files[rel] = {"size": p.stat().st_size, "sha256": sha256(p)}
    return files


def manifests(root: Path) -> list[dict]:
    items = []
    for p in root.glob("*.manifest.json"):
        m = json.loads(p.read_text(encoding="utf-8"))
        m["_path"] = p
        items.append(m)
    return sorted(items, key=lambda m: (m["created"], m["type"] != "full"))   # full раніше за incr тієї ж секунди


def chain_for(root: Path, at: datetime | None = None) -> list[dict]:
    """Остання повна копія ≤ at + усі інкрементні після неї (ланцюжок відновлення)."""
    items = [m for m in manifests(root) if at is None or parse_z(m["created"]) <= at]
    fulls = [i for i, m in enumerate(items) if m["type"] == "full"]
    if not fulls:
        return []
    start = fulls[-1]
    return [items[start]] + [m for m in items[start + 1:] if m["type"] == "incr"]


def chain_state(chain: list[dict]) -> dict:
    state = {}
    for m in chain:
        state.update(m["files"])
    return state


def openssl(*args: str) -> None:
    exe = shutil.which("openssl")
    if not exe:
        raise SystemExit("openssl не знайдено: шифрування копій обов'язкове (ISD §9). Git for Windows містить openssl у Git Bash")
    if not os.environ.get("OOAUDIT_BACKUP_KEY"):
        raise SystemExit("OOAUDIT_BACKUP_KEY не задано: ключ шифрування копій зберігається в менеджері паролів (ISD §9)")
    subprocess.run([exe, "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-salt", *args,
                    "-pass", "env:OOAUDIT_BACKUP_KEY"], check=True)


def cmd_backup(args) -> int:
    src = Path(args.data) if args.data else store_dir()
    dest = Path(args.dest) if args.dest else backup_root()
    dest.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    now = utc_now()
    current = snapshot_files(src)
    base = None
    if args.type == "incr":
        chain = chain_for(dest)
        if not chain:
            raise SystemExit("інкрементна копія потребує повної: python tools/ops.py backup --type full")
        previous = chain_state(chain)
        base = chain[-1]["name"]
        files = {k: v for k, v in current.items() if previous.get(k, {}).get("sha256") != v["sha256"]}
    else:
        files = current
    name = f"ooaudit-{now.strftime('%Y%m%dT%H%M%SZ')}-{args.type}"
    archive = dest / f"{name}.tar.gz"
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for rel in files:
            tar.add(src / rel, arcname=f"data/{rel}")
    archive.write_bytes(buf.getvalue())
    encrypted = not args.no_encrypt
    if encrypted:
        openssl("-in", str(archive), "-out", str(archive) + ".enc")
        archive.unlink()
        archive = Path(str(archive) + ".enc")
    manifest = {"name": name, "type": args.type, "base": base, "created": iso_z(now), "source": str(src),
                "archive": archive.name, "archive_sha256": sha256(archive), "encrypted": encrypted,
                "bytes": archive.stat().st_size, "files": files}
    (dest / f"{name}.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    analyses = sum(1 for k in files if k.startswith("projects/"))
    print(f"BACKUP {args.type.upper()} {archive.name}: файлів {len(files)} (аналізів {analyses}), "
          f"{archive.stat().st_size / 1024:.1f} КБ, {'AES-256' if encrypted else 'без шифрування'}, "
          f"sha256 {manifest['archive_sha256'][:16]}…, {time.perf_counter() - started:.2f} с")
    return 0


def extract_chain(chain: list[dict], root: Path, target: Path) -> int:
    target.mkdir(parents=True, exist_ok=True)
    for m in chain:
        archive = root / m["archive"]
        if sha256(archive) != m["archive_sha256"]:
            raise SystemExit(f"контрольна сума {archive.name} не збігається: копія пошкоджена")
        plain = archive
        if m["encrypted"]:
            plain = Path(tempfile.mkdtemp(prefix="ooaudit-dec-")) / archive.name[:-4]
            openssl("-d", "-in", str(archive), "-out", str(plain))
        with tarfile.open(plain, "r:gz") as tar:
            for member in tar.getmembers():
                if not member.isfile() or not member.name.startswith("data/") or ".." in member.name:
                    continue
                out = target / member.name[5:]
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(tar.extractfile(member).read())
        if plain is not archive:
            shutil.rmtree(plain.parent, ignore_errors=True)
    state = chain_state(chain)
    bad = [rel for rel, meta in state.items() if not (target / rel).exists() or sha256(target / rel) != meta["sha256"]]
    if bad:
        raise SystemExit(f"після відновлення не збігаються файли: {', '.join(bad[:5])}")
    return len(state)


def cmd_restore(args) -> int:
    root = Path(args.from_) if args.from_ else backup_root()
    chain = chain_for(root, parse_z(args.at) if args.at else None)
    if not chain:
        raise SystemExit(f"у {root} немає повної копії")
    target = Path(args.target)
    if target.exists() and any(target.iterdir()) and not args.force:
        raise SystemExit(f"{target} не порожній: відновлюйте в порожній каталог або додайте --force")
    started = time.perf_counter()
    count = extract_chain(chain, root, target)
    print(f"RESTORE {' + '.join(m['name'] for m in chain)} → {target}: файлів {count}, "
          f"контрольні суми збігаються, {time.perf_counter() - started:.2f} с")
    return 0


def api_get(base: str, path: str, token: str) -> tuple[int, dict]:
    req = urllib.request.Request(base + path)
    import base64
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{token}:".encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, {}


def cmd_drill(args) -> int:
    from ooaudit.server import create_server
    root = Path(args.from_) if args.from_ else backup_root()
    chain = chain_for(root)
    if not chain:
        raise SystemExit(f"у {root} немає повної копії: спершу python tools/ops.py backup --type full")
    token = read_properties(ROOT / "sonar-project.properties").get("sonar.token", DEFAULT_TOKEN)
    t0 = time.perf_counter()
    work = Path(tempfile.mkdtemp(prefix="ooaudit-drill-"))
    count = extract_chain(chain, root, work)
    t_restore = time.perf_counter()
    try:
        server = create_server("127.0.0.1", 0, work, token, quiet=True, archive_dir=None,
                               access_log=work / "drill-access.jsonl")
    except TypeError:                                    # сервер < 1.6.0 (після відкату релізу): журналу запитів немає
        server = create_server("127.0.0.1", 0, work, token, quiet=True, archive_dir=None)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    up = False
    for _ in range(100):
        if probe_once(base, 1.0)["ok"]:
            up = True
            break
        time.sleep(0.05)
    t_up = time.perf_counter()
    state = chain_state(chain)
    expected: dict[str, int] = {}
    for rel in state:
        if rel.startswith("projects/") and rel.endswith(".json"):
            expected[rel.split("/")[1]] = expected.get(rel.split("/")[1], 0) + 1
    checks = [("сервер піднявся на відновлених даних (GET /api/system/status = UP)", up, base)]
    for project, n in sorted(expected.items()):
        status, data = api_get(base, f"/api/project_analyses/search?project={project}", token)
        got = len(data.get("analyses", [])) if status == 200 else 0
        checks.append((f"{project}: аналізів у API = у копії", status == 200 and got == n, f"{got} / {n}"))
        status, data = api_get(base, f"/api/qualitygates/project_status?projectKey={project}", token)
        checks.append((f"{project}: Quality Gate обчислюється", status == 200, data.get("projectStatus", {}).get("status", status)))
    live = store_dir() / "projects"
    live_n = sum(1 for _ in live.rglob("*.json")) if live.exists() else 0
    t_end = time.perf_counter()
    server.shutdown()
    server.server_close()
    shutil.rmtree(work, ignore_errors=True)
    lag = (utc_now() - parse_z(chain[-1]["created"])).total_seconds() / 60
    ok = all(c[1] for c in checks)
    print(f"RESTORE DRILL · {iso_z(utc_now())} · ланцюжок: {' + '.join(m['name'] for m in chain)}")
    for name, passed, detail in checks:
        print(f"  [{'PASS' if passed else 'FAIL'}] {name}: {detail}")
    print(f"  файлів відновлено: {count}; аналізів у копії: {sum(expected.values())}; у робочому сховищі зараз: {live_n}")
    print(f"  час: розшифрування+розпакування {t_restore - t0:.2f} с · старт сервера {t_up - t_restore:.2f} с · "
          f"перевірка {t_end - t_up:.2f} с · RTO (технічна частина) {t_end - t0:.2f} с")
    print(f"  вік копії (фактичний RPO на момент drill): {lag:.1f} хв")
    print(f"RESTORE DRILL: {'PASS' if ok else 'FAIL'}")
    report = {"ts": iso_z(utc_now()), "chain": [m["name"] for m in chain], "files": count,
              "analyses": sum(expected.values()), "live_analyses": live_n, "checks": [list(c) for c in checks],
              "seconds": {"restore": round(t_restore - t0, 2), "start": round(t_up - t_restore, 2),
                          "verify": round(t_end - t_up, 2), "total": round(t_end - t0, 2)},
              "backup_age_minutes": round(lag, 1), "result": "PASS" if ok else "FAIL"}
    out = ROOT / "reports" / "ops" / f"restore-drill-{utc_now().strftime('%Y%m%dT%H%M%SZ')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if ok else 1


# ===================================================================== CLI
def main() -> int:
    force_utf8_stdout()
    parser = argparse.ArgumentParser(description="ooaudit operations: probe, alerts, SLO, backup, restore, drill")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--url")
    p.add_argument("--interval", type=float, default=30.0)
    p.add_argument("--timeout", type=float, default=2.0)
    p.add_argument("--count", type=int, default=0, help="0 = безкінечно")
    p.add_argument("--log")
    p = sub.add_parser("alerts")
    p.add_argument("--now")
    p = sub.add_parser("slo")
    p.add_argument("--check", action="store_true", help="перевірити специфікацію docs/slo.yaml (CI)")
    p.add_argument("--window-days", type=int)
    p.add_argument("--now")
    p = sub.add_parser("backup")
    p.add_argument("--type", choices=["full", "incr"], required=True)
    p.add_argument("--data")
    p.add_argument("--dest")
    p.add_argument("--no-encrypt", action="store_true", help="лише для dev; політика ISD §9 вимагає шифрування")
    p = sub.add_parser("restore")
    p.add_argument("--target", required=True)
    p.add_argument("--from", dest="from_")
    p.add_argument("--at")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("drill")
    p.add_argument("--from", dest="from_")
    args = parser.parse_args()
    return {"probe": cmd_probe, "alerts": cmd_alerts, "slo": cmd_slo, "backup": cmd_backup,
            "restore": cmd_restore, "drill": cmd_drill}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
