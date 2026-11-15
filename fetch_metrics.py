"""Завдання 1: програмний видобуток CK & MOOD метрик через Web API і парсинг JSON у таблиці.

    python fetch_metrics.py                  -> reports/json/latest/*.json
    python fetch_metrics.py --snapshot 01_baseline
"""
import argparse
from pathlib import Path

from ooaudit.client import SonarApi, archive_latest, fetch_all
from ooaudit.util import DEFAULT_TOKEN, force_utf8_stdout, read_properties

ROOT = Path(__file__).resolve().parent


def key_files(props: dict) -> list:
    return [(role, props[k]) for role, k in (("Core Domain", "audit.coreDomain"),
                                             ("Infrastructure", "audit.infrastructure"),
                                             ("Utility/DTO", "audit.dto")) if props.get(k)]


def main() -> None:
    force_utf8_stdout()
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", default="latest")
    args = parser.parse_args()
    props = read_properties(ROOT / "sonar-project.properties")
    api = SonarApi(props.get("sonar.host.url", "http://localhost:9000"), props.get("sonar.token", DEFAULT_TOKEN))
    fetch_all(api, props["sonar.projectKey"], key_files(props), ROOT / "reports" / "json" / args.snapshot)
    print(f"\nRaw JSON responses saved to reports/json/{args.snapshot}/")
    if args.snapshot != "latest":
        archive_latest(api, props["sonar.projectKey"], ROOT, args.snapshot)


if __name__ == "__main__":
    main()
