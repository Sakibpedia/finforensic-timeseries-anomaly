"""Command-line interface with SQLite persistence and ML scoring."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from finforensic_core.db import CaseStore
from finforensic_core.ml import RiskModel
from finforensic_timeseries_anomaly.timeseries import analyze


def main() -> None:
    parser = argparse.ArgumentParser(description="Time-Series Anomaly Detector")
    parser.add_argument("--input", required=True, help="CSV or JSON input")
    parser.add_argument("--output", required=True, help="JSON output report")
    parser.add_argument("--threshold", type=float, default=None)
    parser.add_argument("--db", default="finforensic-timeseries-anomaly-cases.db", help="SQLite case database")
    parser.add_argument("--ml", action="store_true", help="include trained ML risk scores")
    parser.add_argument("--case", default=None, help="attach the run to a named case")
    args = parser.parse_args()

    path = Path(args.input)
    if path.suffix.lower() == ".json":
        rows = json.loads(path.read_text(encoding="utf-8"))
    else:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))

    result = dict(analyze(rows, threshold=args.threshold) if args.threshold is not None else analyze(rows))
    if args.ml:
        result["ml_risk"] = RiskModel().score_rows(rows)

    store = CaseStore(args.db)
    run_id = store.save_run("Time-Series Anomaly Detector", str(result.get("summary", "analysis")), result)
    if args.case:
        case_id = store.add_case(args.case, result.get("summary", "analysis"))
        store.add_finding(case_id, "CLI analysis", run_id)
    result["run_id"] = run_id
    Path(args.output).write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"Run #{run_id} written to {args.output}")


if __name__ == "__main__":
    main()
