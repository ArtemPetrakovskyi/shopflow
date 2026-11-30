"""ooaudit — платформа контролю ООП-дизайну: AST-аналізатор CK / MOOD / Lorenz-Kidd метрик,
сервер з SonarQube-сумісним Web API (порт :9000) та REST-клієнт. Архітектура: docs/architecture/sdd.md.

Лише стандартна бібліотека Python (3.9+): без Docker, без pip install.
"""

__version__ = "1.6.0"          # = info.version контракту docs/api/openapi.yaml (SemVer)
SERVER_NAME = "CK-MOOD Metric Server"
