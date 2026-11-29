"""Model monitoring: population stability index and drift checks."""

from __future__ import annotations

import numpy as np


def psi(baseline, current, bins: int = 10) -> float:
    """Population Stability Index between two score distributions."""
    base = np.asarray(baseline, dtype=float)
    curr = np.asarray(current, dtype=float)
    if not len(base) or not len(curr):
        return 0.0
    edges = np.unique(np.quantile(base, np.linspace(0, 1, bins + 1)))
    if len(edges) < 2:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    b = np.histogram(base, bins=edges)[0] / len(base)
    c = np.histogram(curr, bins=edges)[0] / len(curr)
    b = np.clip(b, 1e-6, None)
    c = np.clip(c, 1e-6, None)
    return float(np.sum((c - b) * np.log(c / b)))


def drift_report(baseline_scores, current_scores, threshold: float = 0.2) -> dict:
    """Classify drift: below 0.1 stable, below 0.2 moderate, otherwise significant."""
    value = psi(baseline_scores, current_scores)
    level = "stable" if value < 0.1 else ("moderate" if value < threshold else "significant")
    return {"summary": f"PSI {value:.4f} ({level})", "psi": round(value, 4),
            "level": level, "needs_review": level == "significant"}
