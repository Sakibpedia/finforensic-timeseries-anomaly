"""Rolling statistics anomaly detection for financial time series."""

from __future__ import annotations

import statistics

def analyze(rows, threshold=2.0):
    series = [float(r.get("value", r.get("amount", 0))) for r in rows]
    if len(series) < 4:
        return {"summary": "need at least 4 points", "flagged": []}
    flagged = []
    for i in range(3, len(series)):
        window = series[i - 3:i]
        mean = statistics.fmean(window)
        sd = statistics.pstdev(window) or 1e-9
        z = (series[i] - mean) / sd
        if abs(z) >= threshold:
            flagged.append({"index": i, "value": series[i], "z": round(z, 3)})
    return {"summary": f"{len(flagged)} time anomalies", "flagged": flagged}
