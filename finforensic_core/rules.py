"""Configurable AML typology rules with explainable hits."""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_RULES = [
    {"id": "HIGH_VALUE", "field": "amount", "op": "gte", "value": 10000, "weight": 0.4,
     "description": "Single transaction at or above 10,000"},
    {"id": "NEAR_THRESHOLD", "field": "amount", "op": "between", "value": [8000, 9999.99],
     "weight": 0.3, "description": "Credit just below a common reporting threshold"},
    {"id": "ROUND_AMOUNT", "field": "amount", "op": "round", "value": 1000, "weight": 0.15,
     "description": "Unusually round amount"},
]


def load_rules(path: str | Path | None = None) -> list[dict]:
    if not path:
        return DEFAULT_RULES
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rules = data["rules"] if isinstance(data, dict) else data
    if not isinstance(rules, list):
        raise ValueError("rules file must contain a list")
    return rules


def _number(value) -> float:
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return 0.0


def matches(row: dict, rule: dict) -> bool:
    value = row.get(rule["field"])
    op = rule["op"]
    if op == "round":
        return _number(value) > 0 and _number(value) % float(rule["value"]) == 0
    number = _number(value)
    if op == "gte":
        return number >= float(rule["value"])
    if op == "lte":
        return number <= float(rule["value"])
    if op == "gt":
        return number > float(rule["value"])
    if op == "lt":
        return number < float(rule["value"])
    if op == "between":
        low, high = rule["value"]
        return float(low) <= number <= float(high)
    if op == "contains":
        return str(rule["value"]).lower() in str(value or "").lower()
    raise ValueError(f"unknown rule operator: {op}")


class RuleEngine:
    """Evaluate typology rules and produce an explainable score per row."""

    def __init__(self, rules: list[dict] | None = None) -> None:
        self.rules = rules or DEFAULT_RULES

    def evaluate(self, rows: list[dict]) -> dict:
        results = []
        for i, row in enumerate(rows):
            hits = []
            score = 0.0
            for rule in self.rules:
                try:
                    hit = matches(row, rule)
                except (KeyError, TypeError, ValueError):
                    hit = False
                if hit:
                    hits.append({"id": rule["id"], "description": rule["description"],
                                 "weight": rule["weight"]})
                    score += float(rule["weight"])
            results.append({"index": i, "score": round(min(score, 1.0), 4),
                            "subject": str(row.get("name", row.get("account", row.get("payee", f"row {i}")))),
                            "hits": hits})
        flagged = [r for r in results if r["score"] >= 0.3]
        return {"summary": f"{len(flagged)} rule alerts", "items": results, "flagged": flagged}
