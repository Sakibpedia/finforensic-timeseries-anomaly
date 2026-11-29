"""Command-line interface: rules, ML, alerts, explanations, reports and cases."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from finforensic_core.db import CaseStore
from finforensic_core.explain import explain, render_text
from finforensic_core.ml import RiskModel
from finforensic_core.monitoring import drift_report
from finforensic_core.reports import draft_report
from finforensic_core.rules import RuleEngine, load_rules
from finforensic_core.synthetic import generate_transactions
from finforensic_timeseries_anomaly.timeseries import analyze


def main() -> None:
    parser = argparse.ArgumentParser(description="Time-Series Anomaly Detector")
    parser.add_argument("--input", help="CSV or JSON input")
    parser.add_argument("--output", required=True, help="JSON output report")
    parser.add_argument("--threshold", type=float, default=None)
    parser.add_argument("--db", default="finforensic-timeseries-anomaly-cases.db", help="SQLite case database")
    parser.add_argument("--ml", action="store_true", help="include trained ML risk scores")
    parser.add_argument("--rules", help="JSON file with custom typology rules")
    parser.add_argument("--case", default=None, help="attach the run to a named case")
    parser.add_argument("--alerts", action="store_true", help="create alert queue entries")
    parser.add_argument("--report", help="write an HTML draft report to this path")
    parser.add_argument("--drift", action="store_true", help="include model drift check")
    parser.add_argument("--synthetic", nargs="?", type=int, const=120, default=0,
                        help="generate synthetic test rows instead of reading input")
    args = parser.parse_args()

    if args.synthetic:
        rows = generate_transactions(args.synthetic, scenario="mixed")
    elif args.input:
        path = Path(args.input)
        if path.suffix.lower() == ".json":
            rows = json.loads(path.read_text(encoding="utf-8"))
            rows = rows if isinstance(rows, list) else [rows]
        else:
            with path.open(newline="", encoding="utf-8-sig") as fh:
                rows = list(csv.DictReader(fh))
    else:
        parser.error("--input or --synthetic is required")

    result = dict(analyze(rows, threshold=args.threshold) if args.threshold is not None else analyze(rows))
    store = CaseStore(args.db)

    ml_scores = None
    if args.ml:
        model_result = RiskModel().score_rows(rows)
        result["ml_risk"] = model_result
        ml_scores = [s["risk"] for s in model_result["scores"]]

    rule_result = RuleEngine(load_rules(args.rules)).evaluate(rows)
    result["rule_engine"] = {"summary": rule_result["summary"]}
    explanations = [
        explain(r["subject"], r["hits"], ml_scores[i] if ml_scores else None)
        for i, r in enumerate(rule_result["items"])
    ]
    result["explanations"] = explanations[:50]
    if args.drift:
        result["drift"] = drift_report([0.2, 0.3, 0.25, 0.3],
                                       [e["combined_score"] for e in explanations])

    run_id = store.save_run("Time-Series Anomaly Detector", str(result.get("summary", "analysis")), result)
    store.audit("cli_run", f"run #{run_id}, {len(rows)} rows")
    if args.case:
        case_id = store.add_case(args.case, result.get("summary", "analysis"))
        store.add_finding(case_id, "CLI analysis", run_id)
    if args.alerts:
        for item in explanations:
            if item["combined_score"] >= 0.3:
                store.create_alert(run_id, "Time-Series Anomaly Detector", item["subject"], item["combined_score"])
    if args.report:
        Path(args.report).write_text(
            draft_report("Time-Series Anomaly Detector", result, explanations, store.list_alerts()), encoding="utf-8"
        )
    result["run_id"] = run_id
    Path(args.output).write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"Run #{run_id} written to {args.output}; {len(explanations)} explanations")


if __name__ == "__main__":
    main()
