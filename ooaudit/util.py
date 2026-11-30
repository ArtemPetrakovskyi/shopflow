"""Допоміжні функції: sonar-project.properties, git-метадані, запуск unittest."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional

DEFAULT_TOKEN = "squ_lab8_7d3f9a2c41e85b06f1c4a9e2d7b30c58"


def read_properties(path: Path) -> Dict[str, str]:
    """Мінімальний парсер .properties (key=value, коментарі # та !)."""
    props: Dict[str, str] = {}
    if not path.exists():
        return props
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line[0] in "#!" or "=" not in line:
            continue
        key, value = line.split("=", 1)
        props[key.strip()] = value.strip()
    # стандартні змінні sonar-scanner мають пріоритет над файлом (CI: значення з GitHub Secrets)
    if os.environ.get("SONAR_HOST_URL"):
        props["sonar.host.url"] = os.environ["SONAR_HOST_URL"]
    if os.environ.get("SONAR_TOKEN"):
        props["sonar.token"] = os.environ["SONAR_TOKEN"]
    return props


def default_port() -> int:
    """Порт сервера метрик: OOAUDIT_PORT або 9000."""
    return int(os.environ.get("OOAUDIT_PORT", "9000"))


def data_dir(root: Path) -> Path:
    """Каталог runtime-сховища аналізів: OOAUDIT_DATA_DIR або <root>/.metric-server."""
    return Path(os.environ.get("OOAUDIT_DATA_DIR") or root / ".metric-server")


def access_log_path(data: Path) -> Path:
    """Журнал запитів сервера (RFC-001): OOAUDIT_ACCESS_LOG або <data_dir>/access.jsonl."""
    return Path(os.environ.get("OOAUDIT_ACCESS_LOG") or data / "access.jsonl")


DEFAULT_CORS_ORIGINS = "http://127.0.0.1:8000,http://localhost:8000,https://artempetrakovskyi.github.io"


def cors_origins() -> set:
    """Origins, яким дозволено викликати Web API з браузера (Swagger UI «Try it out»): OOAUDIT_CORS_ORIGINS через кому."""
    raw = os.environ.get("OOAUDIT_CORS_ORIGINS") or DEFAULT_CORS_ORIGINS
    return {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}


def force_utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def git_info(root: Path) -> Dict[str, Optional[str]]:
    """SHA, гілка і тема HEAD-коміту (через git CLI, а якщо його нема — з файлів .git)."""
    info: Dict[str, Optional[str]] = {"revision": None, "branch": None, "subject": None}
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%H%n%s"], cwd=root, capture_output=True,
                             text=True, encoding="utf-8", timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            sha, _, subject = out.stdout.strip().partition("\n")
            info["revision"], info["subject"] = sha, subject
            br = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root,
                                capture_output=True, text=True, timeout=10)
            info["branch"] = br.stdout.strip() or None
            return info
    except (OSError, subprocess.SubprocessError):
        pass
    head = root / ".git" / "HEAD"
    if head.exists():
        ref = head.read_text().strip()
        if ref.startswith("ref:"):
            ref_path = root / ".git" / ref[4:].strip()
            info["branch"] = ref.rsplit("/", 1)[-1]
            if ref_path.exists():
                info["revision"] = ref_path.read_text().strip()
        else:
            info["revision"] = ref
    return info


def label_from_subject(subject: Optional[str]) -> str:
    if not subject:
        return "LOCAL"
    upper = subject.upper()
    for label in ("FAIL", "PASS"):
        if re.search(rf"\b{label}\b", upper):
            return label
    if "BASELINE" in upper:
        return "BASELINE"
    return "LOCAL"


def normalize_paths(log: str, root: Path) -> str:
    """Робить шляхи у traceback відносними до кореня проєкту і з '/' (однаково на Windows/Linux)."""
    prefix = str(root.resolve()) + os.sep
    log = log.replace(prefix, "")
    return re.sub(r'File "([^"]+)"', lambda m: 'File "' + m.group(1).replace("\\", "/") + '"', log)


def run_unit_tests(root: Path, tests_dir: str, sources: str) -> Dict[str, object]:
    """Запускає `python -m unittest discover` в окремому процесі та парсить підсумок."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(root / s) for s in sources.split(",")] +
                                        [env.get("PYTHONPATH", "")])
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [sys.executable, "-m", "unittest", "discover", "-s", tests_dir, "-t", ".", "-v"]
    try:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=env, timeout=300)
        log = (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return {"tests": 0, "failures": 0, "errors": 1, "skipped": 0, "log": "timeout"}
    log = normalize_paths(log, root)
    ran = re.search(r"Ran (\d+) tests?", log)
    failures = re.search(r"failures=(\d+)", log)
    errors = re.search(r"errors=(\d+)", log)
    skipped = re.search(r"skipped=(\d+)", log)
    result = {
        "tests": int(ran.group(1)) if ran else 0,
        "failures": int(failures.group(1)) if failures else 0,
        "errors": int(errors.group(1)) if errors else (0 if ran else 1),
        "skipped": int(skipped.group(1)) if skipped else 0,
        "log": log,
    }
    return result
