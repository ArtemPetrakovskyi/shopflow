"""Design hotspots: ризик-рейтинг класів за метриками CK і правила антипатернів дизайну.

risk = WMC × CBO × (1 + LCOM*) — складний, сильно зв'язаний і незгуртований клас найдорожче змінювати.
"""
from __future__ import annotations

from typing import Dict, List

FORMULA = "WMC * CBO * (1 + LCOM*)"
SEVERITY = ((300.0, "HIGH"), (100.0, "MEDIUM"), (0.0, "LOW"))


def findings(metrics: Dict[str, float]) -> List[str]:
    """Антипатерни класу: God Object, Inheritance Hell, крихкий базовий клас."""
    out = []
    if metrics["efferent_couplings"] > 15 or (metrics["coupling_between_objects"] > 15
                                               and metrics["cohesion_in_methods"] > 0.8):
        out.append(f'God Object suspect: Ce={metrics["efferent_couplings"]}, LCOM*={metrics["cohesion_in_methods"]:.2f}')
    if metrics["dit"] >= 3:
        out.append(f'Inheritance Hell: DIT={metrics["dit"]}, PIM={metrics["pim"]}, NMO={metrics["nmo"]}')
    elif metrics["nmo"] >= 3:
        out.append(f'Fragile base: NMO={metrics["nmo"]}')
    return out


def risk(metrics: Dict[str, float]) -> float:
    return round(metrics["wmc"] * metrics["coupling_between_objects"] * (1 + metrics["cohesion_in_methods"]), 1)


def severity(score: float) -> str:
    return next(name for limit, name in SEVERITY if score >= limit)


def rank(analysis: dict, top: int = 10) -> List[dict]:
    """Класи аналізу, впорядковані за спаданням ризику (інтерфейси та DTO без методів мають risk = 0)."""
    items = []
    for c in analysis["report"]["classes"]:
        m = c["metrics"]
        score = risk(m)
        items.append({"key": f'{analysis["projectKey"]}:{c["path"]}::{c["name"]}', "name": c["name"],
                      "path": c["path"], "risk": score, "severity": severity(score), "wmc": m["wmc"],
                      "cbo": m["coupling_between_objects"], "lcom": m["cohesion_in_methods"],
                      "findings": findings(m)})
    items.sort(key=lambda h: (-h["risk"], h["name"]))
    return items[:top]
