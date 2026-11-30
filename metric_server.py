"""Запуск сервера метрик з SonarQube-сумісним Web API (замість Docker-контейнера sonarqube:9000).

    python metric_server.py            -> http://localhost:9000
    python metric_server.py --port 9100
"""
import argparse
from pathlib import Path

from ooaudit import SERVER_NAME, __version__
from ooaudit.server import create_server
from ooaudit.util import DEFAULT_TOKEN, data_dir, default_port, force_utf8_stdout, read_properties

ROOT = Path(__file__).resolve().parent


def main() -> None:
    force_utf8_stdout()
    props = read_properties(ROOT / "sonar-project.properties")
    parser = argparse.ArgumentParser(description=SERVER_NAME)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=default_port())
    parser.add_argument("--data", default=str(data_dir(ROOT)))
    args = parser.parse_args()
    token = props.get("sonar.token", DEFAULT_TOKEN)
    server = create_server(args.host, args.port, Path(args.data), token, archive_dir=ROOT / "reports" / "analyses")
    print(f"{SERVER_NAME} {__version__}  (SonarQube Web API-compatible subset, no Docker required)")
    print(f"  Data directory : {args.data}")
    print(f"  History        : {server.restored} archived analyses restored from reports/analyses")
    print(f"  Access log     : {server.access_log.path}   (SLI: GET /api/ooaudit/sli, docs/slo.yaml)")
    print(f"  Web API        : http://localhost:{args.port}/api/system/status")
    print(f"  Dashboard      : http://localhost:{args.port}/dashboard?id={props.get('sonar.projectKey', '')}")
    print(f"  Auth token     : {token}   (curl -u TOKEN: ...)")
    print("  Status         : UP  -  press Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == "__main__":
    main()
