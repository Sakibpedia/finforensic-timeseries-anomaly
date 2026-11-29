"""Synthetic scenario generator for testing rules and training reviewers."""

from __future__ import annotations

from datetime import date, timedelta
import random


def generate_transactions(n: int = 200, seed: int = 2026, scenario: str = "mixed") -> list[dict]:
    """Generate deterministic synthetic rows including known suspicious patterns."""
    rng = random.Random(seed)
    start = date(2026, 1, 1)
    rows = []
    for i in range(n):
        day = start + timedelta(days=i % 28)
        rows.append({
            "date": day.isoformat(),
            "account": f"ACC{rng.randint(1, 12):03d}",
            "name": f"Entity {rng.randint(1, 20):02d}",
            "payee": f"Payee {rng.randint(1, 15):02d}",
            "amount": f"{rng.uniform(20, 4000):.2f}",
            "description": "ordinary payment",
            "from": f"ACC{rng.randint(1, 12):03d}",
            "to": f"ACC{rng.randint(1, 12):03d}",
        })
    if scenario in ("mixed", "structuring"):
        for i in range(4):
            rows.append({"date": "2026-02-03", "account": "ACC999", "name": "Structuring Demo",
                         "payee": "Structuring Demo", "amount": "9500", "description": "cash deposit",
                         "from": "ACC999", "to": "ACC999"})
    if scenario in ("mixed", "layering"):
        rows.append({"date": "2026-02-04", "account": "A", "name": "Layer A", "payee": "B",
                     "amount": "25000", "from": "A", "to": "B", "description": "transfer"})
        rows.append({"date": "2026-02-04", "account": "B", "name": "Layer B", "payee": "C",
                     "amount": "24900", "from": "B", "to": "C", "description": "transfer"})
    if scenario in ("mixed", "duplicate"):
        row = dict(rows[0])
        rows.append(row)
    return rows
