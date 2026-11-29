"""Tests for the shared v3 framework used by every desktop application."""

from finforensic_core.db import CaseStore
from finforensic_core.explain import explain
from finforensic_core.monitoring import drift_report, psi
from finforensic_core.reports import draft_report
from finforensic_core.rules import RuleEngine
from finforensic_core.synthetic import generate_transactions


def test_rule_engine_flags_high_value():
    result = RuleEngine().evaluate([{"amount": 15000, "name": "A"}])
    assert result["flagged"][0]["subject"] == "A"
    assert result["flagged"][0]["score"] >= 0.3


def test_explanation_reasons():
    item = explain("A", [{"id": "X", "description": "large", "weight": 0.4}], 0.8)
    assert any("ML model" in reason for reason in item["reasons"])
    assert 0 <= item["combined_score"] <= 1


def test_psi_identical_distributions():
    assert psi([0.1, 0.2, 0.3, 0.4], [0.1, 0.2, 0.3, 0.4]) == 0.0


def test_drift_report_levels():
    stable = drift_report([0.2] * 20, [0.21] * 20)
    assert stable["level"] == "stable"


def test_synthetic_contains_structuring():
    rows = generate_transactions(20, scenario="structuring")
    assert sum(1 for r in rows if r["amount"] == "9500") == 4


def test_alerts_and_audit(tmp_path):
    store = CaseStore(tmp_path / "cases.db")
    alert_id = store.create_alert(None, "Tool", "Subject", 0.8)
    assert store.list_alerts()[0][0] == alert_id
    store.update_alert(alert_id, "escalated", "confirmed", "analyst")
    assert store.list_alerts("escalated")[0][0] == alert_id
    assert store.alert_stats()["escalated"] == 1
    assert any("alert_updated" in row[1] for row in store.audit_log())


def test_draft_report_has_disclaimer():
    html = draft_report("Tool", {"summary": "2 leads"}, [])
    assert "DRAFT FOR HUMAN REVIEW ONLY" in html
    assert "sakibpedia@gmail.com" in html
