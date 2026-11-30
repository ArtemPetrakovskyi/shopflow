"""Журнал запитів сервера (access log, JSONL) і обчислення SLI з нього — RFC-001, ЛР12.

Кожен оброблений HTTP-запит = один рядок JSON:
    {"ts": "2026-11-30T07:12:03.123Z", "method": "GET", "route": "/api/measures/component", "status": 200, "ms": 3.21}

Журнал — джерело серверних SLI зі специфікації docs/slo.yaml (latency, analysis_success) і
маршруту GET /api/ooaudit/sli. Рядок запиту (query) не пишеться: у ньому можуть бути ключі проєктів і токени.
Запис ніколи не ламає обробку запиту: помилка диска лише рахується в AccessLog.write_errors.
"""
from __future__ import annotations

import json
import math
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Iterator, Optional

LATENCY_THRESHOLD_MS = 300.0          # поріг SLI latency (docs/slo.yaml, sli: latency)
ROTATE_BYTES = 10 * 1024 * 1024       # 10 МБ -> access.jsonl.1 (одна попередня частина)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_z(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


def parse_ts(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)


class AccessLog:
    """Потокобезпечний append-only журнал запитів з ротацією за розміром."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()
        self.write_errors = 0

    def write(self, method: str, route: str, status: int, ms: float, moment: Optional[datetime] = None) -> None:
        line = json.dumps({"ts": iso_z(moment or utc_now()), "method": method, "route": route,
                           "status": int(status), "ms": round(ms, 2)}, separators=(",", ":")) + "\n"
        with self.lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if self.path.exists() and self.path.stat().st_size > ROTATE_BYTES:
                    os.replace(self.path, self.path.with_name(self.path.name + ".1"))
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(line)
            except OSError:
                self.write_errors += 1

    def records(self, since: datetime) -> Iterator[dict]:
        for part in (self.path.with_name(self.path.name + ".1"), self.path):
            yield from read_records(part, since)


def read_records(path: Path, since: datetime) -> Iterator[dict]:
    if not path.exists():
        return
    with path.open(encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            try:
                rec = json.loads(raw)
                if parse_ts(rec["ts"]) >= since:
                    yield rec
            except (ValueError, KeyError):
                continue                       # обірваний рядок (диск, ротація) не зриває обчислення SLI


def percentile(values: list, q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(q * len(ordered)))
    return round(ordered[rank - 1], 2)


def ratio(good: int, total: int) -> float:
    """Частка «добрих» подій; немає подій = немає порушень (1.0)."""
    return round(good / total, 5) if total else 1.0


def sli_summary(records: Iterable[dict], window_minutes: int, now: Optional[datetime] = None) -> dict:
    """SLI за вікно з визначеннями docs/slo.yaml:
    availability     — частка запитів /api/* без 5xx (серверна доступність; синтетичні проби — tools/ops.py probe);
    latency          — частка GET /api/* з часом обробки < 300 мс, плюс p95;
    analysis_success — частка POST /api/ce/submit з відповіддю 200.
    """
    now = now or utc_now()
    api = [r for r in records if r.get("route", "").startswith("/api/") and r.get("method") != "OPTIONS"]
    gets = [r for r in api if r["method"] == "GET"]
    submits = [r for r in api if r["method"] == "POST" and r["route"] == "/api/ce/submit"]
    ok = sum(1 for r in api if r["status"] < 500)
    fast = sum(1 for r in gets if r["ms"] < LATENCY_THRESHOLD_MS)
    done = sum(1 for r in submits if r["status"] == 200)
    return {
        "windowMinutes": window_minutes,
        "from": iso_z(now - timedelta(minutes=window_minutes)),
        "to": iso_z(now),
        "requests": len(api),
        "availability": {"good": ok, "total": len(api), "ratio": ratio(ok, len(api))},
        "latency": {"thresholdMs": LATENCY_THRESHOLD_MS, "good": fast, "total": len(gets), "ratio": ratio(fast, len(gets)),
                    "p95Ms": percentile([r["ms"] for r in gets], 0.95)},
        "analyses": {"good": done, "total": len(submits), "ratio": ratio(done, len(submits))},
    }
