"""Експлуатаційний інструмент tools/ops.py: специфікація SLO, бюджет помилок, резервні копії (ЛР12)."""
import argparse
import contextlib
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import ops  # noqa: E402


class SloSpecTest(unittest.TestCase):
    def test_error_budget_formula(self):
        # Error Budget = (100% − SLO) × календарний час вікна
        self.assertEqual(ops.budget_minutes(99.5, 30), 216.0)
        self.assertEqual(ops.budget_minutes(99.0, 30), 432.0)

    def test_repository_spec_is_valid(self):
        self.assertEqual(ops.check_spec(ops.load_spec()), [])

    def test_alert_without_runbook_is_rejected(self):
        spec = copy.deepcopy(ops.load_spec())
        spec["alerts"][0]["runbook"] = "runbooks/RB-999.md#trigger-a"
        self.assertTrue(any("не існує" in p for p in ops.check_spec(spec)))

    def test_sla_must_be_more_conservative_than_slo(self):
        spec = copy.deepcopy(ops.load_spec())
        spec["slis"][0]["sla"] = 99.9
        self.assertTrue(any("SLA < SLO" in p for p in ops.check_spec(spec)))

    def test_subset_parser_matches_pyyaml(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML не встановлено (він є в середовищі документації)")
        self.assertEqual(ops.load_spec(), yaml.safe_load(ops.SLO_SPEC.read_text(encoding="utf-8")))


class BackupRoundTripTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        (self.data / "projects" / "demo").mkdir(parents=True)
        (self.data / "projects" / "demo" / "a1.json").write_text(json.dumps({"key": "A1"}), encoding="utf-8")
        (self.data / "access.jsonl").write_text('{"ts":"2026-11-30T07:00:00.000Z"}\n', encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def roundtrip(self, encrypt: bool):
        with contextlib.redirect_stdout(io.StringIO()):
            self._roundtrip(encrypt)

    def _roundtrip(self, encrypt: bool):
        dest, target = self.tmp / "backups", self.tmp / "restored"
        backup = argparse.Namespace(type="full", data=str(self.data), dest=str(dest), no_encrypt=not encrypt)
        ops.cmd_backup(backup)
        (self.data / "projects" / "demo" / "a2.json").write_text(json.dumps({"key": "A2"}), encoding="utf-8")
        ops.cmd_backup(argparse.Namespace(**{**vars(backup), "type": "incr"}))
        chain = ops.chain_for(dest)
        self.assertEqual([m["type"] for m in chain], ["full", "incr"])
        self.assertEqual(sorted(chain[1]["files"]), ["projects/demo/a2.json"])      # incr = лише нове
        ops.cmd_restore(argparse.Namespace(target=str(target), from_=str(dest), at=None, force=False))
        for rel in ("projects/demo/a1.json", "projects/demo/a2.json", "access.jsonl"):
            self.assertEqual((target / rel).read_bytes(), (self.data / rel).read_bytes())

    def test_full_plus_incremental_restore(self):
        self.roundtrip(encrypt=False)

    def test_encrypted_restore(self):
        if not shutil.which("openssl"):
            self.skipTest("openssl відсутній у PATH (є в Git Bash і на CI)")
        os.environ["OOAUDIT_BACKUP_KEY"] = "unit-test-key"
        try:
            self.roundtrip(encrypt=True)
        finally:
            del os.environ["OOAUDIT_BACKUP_KEY"]


if __name__ == "__main__":
    unittest.main()
