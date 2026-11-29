"""Human-readable explanations combining rule hits and ML scores."""

from __future__ import annotations


def explain(subject: str, rule_hits: list[dict], ml_score: float | None = None,
            deterministic_note: str = "") -> dict:
    reasons = [f"Rule {h['id']}: {h['description']} (weight {h['weight']:.2f})" for h in rule_hits]
    if ml_score is not None:
        band = "high" if ml_score >= 0.7 else ("medium" if ml_score >= 0.4 else "low")
        reasons.append(f"ML model risk is {band} ({ml_score:.2f})")
    if deterministic_note:
        reasons.append(deterministic_note)
    if not reasons:
        reasons.append("No rule hit and low model risk — no immediate lead")
    return {"subject": subject, "reasons": reasons,
            "combined_score": round(min(1.0, sum(h["weight"] for h in rule_hits) +
                                         (ml_score or 0) * 0.5), 4)}


def render_text(explanation: dict) -> str:
    lines = [f"Subject: {explanation['subject']}",
             f"Combined score: {explanation['combined_score']:.2f}", "Reasons:"]
    lines.extend(f"  - {reason}" for reason in explanation["reasons"])
    return "\n".join(lines)
