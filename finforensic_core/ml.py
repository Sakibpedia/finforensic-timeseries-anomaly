"""Trained, offline risk model shared by the desktop applications."""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = ("amount", "velocity", "deviation", "newness")


def resource_path(relative: str) -> Path:
    """Resolve bundled assets both in source and in a PyInstaller EXE."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    candidate = base / relative
    if candidate.exists():
        return candidate
    return Path(__file__).resolve().parent.parent / relative


def training_data(n: int = 800):
    """Deterministic synthetic feature vectors for a generic financial risk model."""
    import numpy as np
    rng = np.random.default_rng(2026)
    normal = rng.normal(loc=[0.2, 0.2, 0.2, 0.2], scale=[0.08, 0.08, 0.08, 0.08], size=(n, 4))
    risky = rng.normal(loc=[0.8, 0.75, 0.8, 0.7], scale=[0.12, 0.12, 0.12, 0.12], size=(n // 4, 4))
    return np.clip(np.vstack([normal, risky]), 0, 1)


def train(path: str | Path) -> Path:
    """Fit and persist the risk model. Run once per repository."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    model = make_pipeline(
        StandardScaler(),
        IsolationForest(n_estimators=120, contamination=0.2, random_state=2026),
    )
    model.fit(training_data())
    joblib.dump(model, destination)
    return destination


class RiskModel:
    """Score feature vectors with the bundled trained model."""

    def __init__(self, path: str | Path = "models/risk_model.joblib") -> None:
        target = resource_path(str(path))
        if not target.exists():
            target = train(path)
        self.model = joblib.load(target)

    def score(self, amount: float = 0.0, velocity: float = 0.0,
              deviation: float = 0.0, newness: float = 0.0) -> float:
        """Return a bounded risk score in [0, 1]."""
        import numpy as np
        x = np.array([[amount, velocity, deviation, newness]], dtype=float)
        raw = -float(self.model.score_samples(x)[0])
        return float(np.clip(raw / 0.8, 0, 1))

    def score_rows(self, rows: list[dict]) -> dict:
        """Derive simple features from generic rows and score each one."""
        import numpy as np
        amounts = [abs(float(r.get("amount", r.get("value", 0)) or 0)) for r in rows]
        mean = float(np.mean(amounts)) if amounts else 0.0
        scores = []
        for i, row in enumerate(rows):
            amount = amounts[i]
            score = self.score(
                amount=min(amount / (mean * 2 or 1), 1),
                velocity=min(sum(str(r.get("account", "")) == str(row.get("account", "")) for r in rows) / 10, 1),
                deviation=min(abs(amount - mean) / (mean or 1), 1),
                newness=0.5 if row.get("new") else 0.1,
            )
            scores.append({"index": i, "risk": round(score, 4)})
        return {"summary": f"{len(scores)} ML scores", "scores": scores}
