"""Command-line entry point: CSV/JSON in, JSON report out."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from finforensic_timeseries_anomaly.timeseries import analyze


def _read(path: Path):
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else [data]
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="CSV or JSON input file")
    parser.add_argument("--output", required=True, help="JSON output report")
    parser.add_argument("--threshold", type=float, default=None, help="optional tool-specific threshold")
    args = parser.parse_args()

    rows = _read(Path(args.input))
    result = analyze(rows, threshold=args.threshold) if args.threshold is not None else analyze(rows)
    Path(args.output).write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"Wrote {args.output}: {result.get('summary', 'analysis complete')}")


if __name__ == "__main__":
    main()
