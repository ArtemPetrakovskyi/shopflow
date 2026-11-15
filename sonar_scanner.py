"""Аналог `sonar-scanner`: AST-зріз проєкту + unit-тести -> POST /api/ce/submit.

    python sonar_scanner.py
    python sonar_scanner.py -Dsonar.analysis.label=PASS
"""
import argparse
from pathlib import Path

from ooaudit.scanner import run_scan
from ooaudit.util import force_utf8_stdout

ROOT = Path(__file__).resolve().parent


def main() -> None:
    force_utf8_stdout()
    parser = argparse.ArgumentParser(description="ooaudit scanner (sonar-scanner compatible)")
    parser.add_argument("-D", dest="defines", action="append", default=[], help="sonar property, e.g. -Dkey=value")
    parser.add_argument("--no-tests", action="store_true")
    args = parser.parse_args()
    overrides = dict(d.split("=", 1) for d in args.defines if "=" in d)
    run_scan(ROOT, overrides, label=overrides.get("sonar.analysis.label"), run_tests=not args.no_tests)


if __name__ == "__main__":
    main()
