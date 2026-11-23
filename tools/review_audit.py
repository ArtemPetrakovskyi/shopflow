"""Безперервний аудит актуальності документації за паспортами front matter (owner / status / review_date).

    python tools/review_audit.py                        -> таблиця паспортів + прострочені / застарілі сторінки
    python tools/review_audit.py --today 2027-03-01     -> «що буде» на іншу дату
    python tools/review_audit.py --github               -> + анотації ::warning для GitHub Actions
    python tools/review_audit.py --fail-on-overdue      -> код виходу 1, якщо є прострочені сторінки

Код виходу 1 завжди, якщо паспорт зламаний: немає owner / status / review_date, невідомий статус,
deprecated-сторінка без superseded_by або з посиланням на неіснуючий документ.
Рішення: docs/architecture/adr/0004-document-passport-in-front-matter.md. Лише стандартна бібліотека.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
STATUSES = ("draft", "in-review", "published", "deprecated")
REQUIRED = ("owner", "status", "review_date")
DUE_SOON_DAYS = 30


@dataclass
class Passport:
    path: str
    meta: Dict[str, str]
    problems: List[str] = field(default_factory=list)
    days_left: Optional[int] = None

    @property
    def state(self) -> str:
        if self.problems:
            return "INVALID"
        if self.meta["status"] == "deprecated":
            return "DEPRECATED"
        if self.days_left is not None and self.days_left < 0:
            return "OVERDUE"
        if self.days_left is not None and self.days_left <= DUE_SOON_DAYS:
            return "DUE SOON"
        return "OK"


def front_matter(text: str) -> Optional[Dict[str, str]]:
    """Мінімальний розбір YAML front matter: рядки `ключ: значення` між двома `---` на початку файлу."""
    match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not match:
        return None
    meta = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip() and not key.startswith((" ", "#")):
            meta[key.strip()] = value.split(" #")[0].strip().strip("\"'")
    return meta


def documents() -> List[Path]:
    return [ROOT / "README.md"] + sorted(DOCS.rglob("*.md"))


def inspect(path: Path, today: date) -> Passport:
    rel = path.relative_to(ROOT).as_posix()
    meta = front_matter(path.read_text(encoding="utf-8"))
    if meta is None:
        return Passport(rel, {}, ["немає front matter"])
    passport = Passport(rel, meta)
    passport.problems += [f"немає поля {key}" for key in REQUIRED if not meta.get(key)]
    if meta.get("status") and meta["status"] not in STATUSES:
        passport.problems.append(f"невідомий status: {meta['status']}")
    try:
        passport.days_left = (date.fromisoformat(meta.get("review_date", "")) - today).days
    except ValueError:
        if meta.get("review_date"):
            passport.problems.append(f"review_date не є датою YYYY-MM-DD: {meta['review_date']}")
    if meta.get("status") == "deprecated":
        target = meta.get("superseded_by", "")
        if not target:
            passport.problems.append("deprecated без superseded_by")
        elif not (DOCS / target).exists():
            passport.problems.append(f"superseded_by вказує на неіснуючий документ: {target}")
    return passport


def collect(today: date) -> List[Passport]:
    return [inspect(p, today) for p in documents()]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Аудит review_date паспортів документації")
    ap.add_argument("--today", help="YYYY-MM-DD (за замовчуванням — сьогодні)")
    ap.add_argument("--github", action="store_true", help="анотації ::warning / ::error для GitHub Actions")
    ap.add_argument("--fail-on-overdue", action="store_true")
    args = ap.parse_args()
    today = date.fromisoformat(args.today) if args.today else date.today()
    items = collect(today)

    print(f"REVIEW_DATE AUDIT · {today} · документів: {len(items)}")
    print(f"{'Документ':<62}{'Статус':<12}{'review_date':<13}{'Днів':>6}  Стан")
    for p in items:
        days = "—" if p.days_left is None else str(p.days_left)
        print(f"{p.path[:61]:<62}{p.meta.get('status', '—'):<12}{p.meta.get('review_date', '—'):<13}{days:>6}  {p.state}")

    groups = {state: [p for p in items if p.state == state] for state in ("OVERDUE", "DUE SOON", "DEPRECATED", "INVALID")}
    print(f"\nПрострочені review_date ({len(groups['OVERDUE'])}):")
    for p in groups["OVERDUE"] or []:
        print(f"  - {p.path}: перегляд був потрібен {p.meta['review_date']} ({-p.days_left} дн. тому), власник {p.meta['owner']}")
    if not groups["OVERDUE"]:
        print("  немає")
    print(f"Перегляд протягом {DUE_SOON_DAYS} днів ({len(groups['DUE SOON'])}): "
          + (", ".join(p.path for p in groups["DUE SOON"]) or "немає"))
    print(f"Застарілі сторінки (status: deprecated) ({len(groups['DEPRECATED'])}):")
    for p in groups["DEPRECATED"]:
        print(f"  - {p.path} -> docs/{p.meta['superseded_by']}")
    for p in groups["INVALID"]:
        print(f"ПОМИЛКА ПАСПОРТА {p.path}: {'; '.join(p.problems)}")

    if args.github:
        for p in groups["OVERDUE"]:
            print(f"::warning file={p.path},title=review_date overdue::{p.path}: перегляд прострочено з {p.meta['review_date']}")
        for p in groups["INVALID"]:
            print(f"::error file={p.path},title=Broken document passport::{'; '.join(p.problems)}")

    failed = bool(groups["INVALID"]) or (args.fail_on_overdue and bool(groups["OVERDUE"]))
    print(f"\nREVIEW AUDIT: {'FAIL' if failed else 'PASS'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
