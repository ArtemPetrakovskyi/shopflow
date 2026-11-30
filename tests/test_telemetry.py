"""Журнал запитів і SLI сервера метрик (RFC-001, API 1.6.0): регресійний набір з Impact Analysis, рівень 6."""
import base64
import json
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ooaudit import telemetry
from ooaudit.server import create_server
from ooaudit.telemetry import AccessLog, sli_summary

TOKEN = "unit-test-token"


class ServerCase(unittest.TestCase):
    access_log = None

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.server = create_server("127.0.0.1", 0, self.tmp / "data", TOKEN, quiet=True,
                                    access_log=self.access_log or self.tmp / "data" / "access.jsonl")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def get(self, path, auth=True):
        req = urllib.request.Request(self.base + path)
        if auth:
            req.add_header("Authorization", "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode())
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode())

    def lines(self, expected: int = 0):
        """Рядок журналу дописується після відправлення відповіді, тому чекаємо, поки потік сервера його запише."""
        path = self.server.access_log.path
        for _ in range(100):
            rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
            if len(rows) >= expected:
                return rows
            time.sleep(0.02)
        return rows


class AccessLogTest(ServerCase):
    def test_every_request_is_logged_without_query_string(self):
        self.get("/api/system/status?token=SECRET-VALUE", auth=False)
        self.get("/api/ooaudit/hotspots?project=unknown")
        rows = self.lines(expected=2)
        self.assertCountEqual([(r["method"], r["route"], r["status"]) for r in rows],       # потоки пишуть у довільному порядку
                              [("GET", "/api/system/status", 200), ("GET", "/api/ooaudit/hotspots", 404)])
        self.assertNotIn("SECRET-VALUE", self.server.access_log.path.read_text(encoding="utf-8"))
        self.assertTrue(all(r["ts"].endswith("Z") and r["ms"] >= 0 for r in rows))

    def test_sli_route(self):
        for _ in range(3):
            self.get("/api/system/status", auth=False)
        self.lines(expected=3)
        status, sli = self.get("/api/ooaudit/sli?windowMinutes=5")
        self.assertEqual(status, 200)
        self.assertEqual(sli["windowMinutes"], 5)
        self.assertEqual(sli["availability"], {"good": 3, "total": 3, "ratio": 1.0})
        self.assertEqual(sli["latency"]["thresholdMs"], 300.0)
        self.assertEqual(sli["analyses"]["total"], 0)

    def test_sli_route_validates_window(self):
        for raw in ("0", "43201", "abc"):
            self.assertEqual(self.get(f"/api/ooaudit/sli?windowMinutes={raw}")[0], 400)
        self.assertEqual(self.get("/api/ooaudit/sli", auth=False)[0], 401)


class BrokenDiskTest(ServerCase):
    """Умова CCB У2: збій запису журналу не змінює відповідь клієнту."""

    def setUp(self):
        blocker = Path(tempfile.mkdtemp()) / "not-a-dir"
        blocker.write_text("file in place of a directory", encoding="utf-8")
        self.access_log = blocker / "access.jsonl"          # батьківський «каталог» — файл: OSError на кожен запис
        super().setUp()

    def test_log_failure_does_not_change_response(self):
        status, body = self.get("/api/system/status", auth=False)
        self.assertEqual((status, body["status"]), (200, "UP"))
        for _ in range(100):                                     # спроба запису — після відправлення відповіді
            if self.server.access_log.write_errors:
                break
            time.sleep(0.02)
        self.assertGreaterEqual(self.server.access_log.write_errors, 1)


class RotationAndFormulaTest(unittest.TestCase):
    def test_rotation_keeps_previous_part_readable(self):
        tmp = Path(tempfile.mkdtemp())
        old = telemetry.ROTATE_BYTES
        telemetry.ROTATE_BYTES = 300
        try:
            log = AccessLog(tmp / "access.jsonl")
            for i in range(10):
                log.write("GET", "/api/system/status", 200, float(i))
            self.assertTrue((tmp / "access.jsonl.1").exists())
            since = datetime.now(timezone.utc) - timedelta(minutes=1)
            rows = list(log.records(since))                      # попередня частина + поточна, по порядку
            self.assertGreaterEqual(len(rows), 3)
            self.assertEqual(rows[-1]["ms"], 9.0)
            self.assertEqual([r["ms"] for r in rows], sorted(r["ms"] for r in rows))
        finally:
            telemetry.ROTATE_BYTES = old
            shutil.rmtree(tmp, ignore_errors=True)

    def test_sli_formulas(self):
        recs = ([{"method": "GET", "route": "/api/measures/component", "status": 200, "ms": 5.0}] * 18
                + [{"method": "GET", "route": "/api/measures/component", "status": 500, "ms": 450.0}]
                + [{"method": "POST", "route": "/api/ce/submit", "status": 200, "ms": 80.0},
                   {"method": "POST", "route": "/api/ce/submit", "status": 500, "ms": 12.0},
                   {"method": "GET", "route": "/dashboard", "status": 200, "ms": 999.0}])
        sli = sli_summary(recs, 60)
        self.assertEqual(sli["requests"], 21)                              # /dashboard — не /api/*
        self.assertEqual((sli["availability"]["good"], sli["availability"]["total"]), (19, 21))
        self.assertEqual((sli["latency"]["good"], sli["latency"]["total"]), (18, 19))
        self.assertEqual(sli["latency"]["p95Ms"], 450.0)
        self.assertEqual((sli["analyses"]["good"], sli["analyses"]["total"], sli["analyses"]["ratio"]), (1, 2, 0.5))
        self.assertEqual(sli_summary([], 60)["availability"]["ratio"], 1.0)


if __name__ == "__main__":
    unittest.main()
