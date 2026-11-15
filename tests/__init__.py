"""Додає ./src до sys.path, щоб тести запускались у PyCharm без додаткових налаштувань."""
import pathlib
import sys

SRC = pathlib.Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
