"""Контракт docs/api/openapi.yaml проти коду (без зовнішніх бібліотек): версія і наявність маршрутів.

Глибшу перевірку форматів відповідей робить Schemathesis проти запущеного сервера (docs/api/contract-testing.md).
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ooaudit import __version__  # noqa: E402
from ooaudit.server import Handler  # noqa: E402

SPEC = (ROOT / "docs" / "api" / "openapi.yaml").read_text(encoding="utf-8")


class OpenApiContractTest(unittest.TestCase):
    def test_info_version_matches_code(self) -> None:
        version = re.search(r"^info:\n(?:  .*\n)*?  version: ([\d.]+)$", SPEC, re.M).group(1)
        self.assertEqual(version, __version__, "info.version контракту = ooaudit.__version__")

    def test_every_documented_route_is_implemented(self) -> None:
        for path, verbs in re.findall(r"^  (/api/[\w/]+):\n((?:    .*\n|\n)+?)(?=^  \S|^\S|\Z)", SPEC, re.M):
            for verb in re.findall(r"^    (get|post):$", verbs, re.M):
                handler = f"api_{verb}_" + path[5:].replace("/", "_")
                self.assertTrue(hasattr(Handler, handler), f"{verb.upper()} {path} задокументовано, але не реалізовано")

    def test_contract_covers_at_least_five_routes(self) -> None:
        self.assertGreaterEqual(len(re.findall(r"^  /api/", SPEC, re.M)), 5)


if __name__ == "__main__":
    unittest.main()
