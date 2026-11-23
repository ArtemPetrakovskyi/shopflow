"""Ризик-рейтинг класів (ooaudit.hotspots): формула, рівні і правила антипатернів."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ooaudit import hotspots  # noqa: E402

BASE = {"wmc": 0, "coupling_between_objects": 0, "cohesion_in_methods": 0.0, "efferent_couplings": 0,
        "dit": 1, "pim": 0, "nmo": 0}


class HotspotsTest(unittest.TestCase):
    def test_god_object_is_high_risk(self) -> None:
        m = dict(BASE, wmc=39, coupling_between_objects=20, cohesion_in_methods=0.92, efferent_couplings=19)
        self.assertEqual(hotspots.risk(m), 1497.6)
        self.assertEqual(hotspots.severity(hotspots.risk(m)), "HIGH")
        self.assertTrue(hotspots.findings(m)[0].startswith("God Object suspect"))

    def test_dto_without_methods_has_zero_risk(self) -> None:
        m = dict(BASE, coupling_between_objects=15)
        self.assertEqual(hotspots.risk(m), 0.0)
        self.assertEqual(hotspots.severity(0.0), "LOW")

    def test_rank_orders_by_risk(self) -> None:
        analysis = {"projectKey": "p", "report": {"classes": [
            {"name": "A", "path": "a.py", "metrics": dict(BASE, wmc=2, coupling_between_objects=2)},
            {"name": "B", "path": "b.py", "metrics": dict(BASE, wmc=10, coupling_between_objects=12)}]}}
        self.assertEqual([h["name"] for h in hotspots.rank(analysis)], ["B", "A"])
        self.assertEqual(hotspots.rank(analysis, top=1)[0]["severity"], "MEDIUM")


if __name__ == "__main__":
    unittest.main()
