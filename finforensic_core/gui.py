"""Tkinter desktop shell shared by all 20 forensic applications (v3)."""

from __future__ import annotations

import csv
import json
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .charts import ChartFrame
from .db import CaseStore
from .explain import explain, render_text
from .ml import RiskModel
from .monitoring import drift_report
from .reports import draft_report
from .rules import RuleEngine, load_rules
from .synthetic import generate_transactions


def read_rows(path: str | Path) -> list[dict]:
    path = Path(path)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else [data]
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def chart_values(result: dict) -> list[float]:
    for key in ("profile", "nodes", "accounts", "counterparties", "scores", "items", "flagged", "hits"):
        items = result.get(key)
        if isinstance(items, list) and items:
            values = []
            for item in items[:20]:
                if isinstance(item, dict):
                    for field in ("amount", "total", "net_exposure", "risk", "score", "degree", "value"):
                        if field in item:
                            values.append(float(item[field]))
                            break
            if values:
                return values
    return []


class ForensicApp(ttk.Frame):
    """Tabbed desktop application with rules, alerts, explanations and reports."""

    def __init__(self, root: tk.Tk, title: str, analyzer, db_path: str = "forensic_cases.db") -> None:
        super().__init__(root)
        self.root = root
        self.title = title
        self.analyzer = analyzer
        self.store = CaseStore(db_path)
        self.result: dict = {}
        self.rows: list[dict] = []
        self.model = None
        self.explanations: list[dict] = []
        self.pack(fill="both", expand=True)
        self._build()

    def _build(self) -> None:
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text=self.title, font=("Segoe UI", 15, "bold")).grid(row=0, column=0, columnspan=6, sticky="w")
        ttk.Label(top, text="Input CSV/JSON:").grid(row=1, column=0, sticky="w")
        self.input_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.input_var, width=48).grid(row=1, column=1, sticky="ew")
        ttk.Button(top, text="Browse", command=self._browse).grid(row=1, column=2)
        self.ml_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="ML model", variable=self.ml_var).grid(row=1, column=3)
        self.rules_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="AML rules", variable=self.rules_var).grid(row=1, column=4)
        ttk.Button(top, text="Run analysis", command=self.run).grid(row=2, column=1, pady=6, sticky="w")
        ttk.Button(top, text="Create alerts", command=self._alerts).grid(row=2, column=2, pady=6)
        ttk.Button(top, text="Save case note", command=self._note).grid(row=2, column=3, pady=6)
        ttk.Button(top, text="Draft report", command=self._report).grid(row=2, column=4, pady=6)
        ttk.Button(top, text="Make test data", command=self._synthetic).grid(row=2, column=5, pady=6)
        top.columnconfigure(1, weight=1)

        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.result_frame = ttk.Frame(tabs)
        self.tree = ttk.Treeview(self.result_frame, columns=("field", "value"), show="headings", height=12)
        self.tree.heading("field", text="Field")
        self.tree.heading("value", text="Value")
        self.tree.column("field", width=180)
        self.tree.column("value", width=520)
        self.tree.pack(fill="both", expand=True, side="left")
        ttk.Scrollbar(self.result_frame, command=self.tree.yview).pack(side="right", fill="y")
        tabs.add(self.result_frame, text="Results")

        self.chart = ChartFrame(tabs)
        tabs.add(self.chart, text="Chart")

        self.alert_frame = ttk.Frame(tabs)
        self.alert_tree = ttk.Treeview(self.alert_frame,
                                       columns=("id", "subject", "score", "status", "disposition"),
                                       show="headings")
        for col in self.alert_tree["columns"]:
            self.alert_tree.heading(col, text=col.title())
        self.alert_tree.pack(fill="both", expand=True)
        controls = ttk.Frame(self.alert_frame)
        controls.pack(fill="x", pady=4)
        self.status_var = tk.StringVar(value="investigating")
        ttk.Combobox(controls, textvariable=self.status_var,
                     values=["new", "investigating", "escalated", "closed"], width=16).pack(side="left", padx=4)
        ttk.Button(controls, text="Update selected alert", command=self._update_alert).pack(side="left", padx=4)
        tabs.add(self.alert_frame, text="Alert queue")

        self.explain_frame = ttk.Frame(tabs)
        self.explain_text = tk.Text(self.explain_frame, wrap="word", bg="#0b1220", fg="#dbe8ff")
        self.explain_text.pack(fill="both", expand=True)
        tabs.add(self.explain_frame, text="Explanations")

        self.history_frame = ttk.Frame(tabs)
        self.history = ttk.Treeview(self.history_frame, columns=("id", "created", "summary"), show="headings")
        for col in ("id", "created", "summary"):
            self.history.heading(col, text=col.title())
        self.history.pack(fill="both", expand=True)
        ttk.Button(self.history_frame, text="Refresh history", command=self._refresh_history).pack(pady=4)
        tabs.add(self.history_frame, text="History / Cases")

        self.monitor_frame = ttk.Frame(tabs)
        self.monitor_text = tk.Text(self.monitor_frame, wrap="word", bg="#0b1220", fg="#dbe8ff")
        self.monitor_text.pack(fill="both", expand=True)
        ttk.Button(self.monitor_frame, text="Check model drift", command=self._drift).pack(pady=4)
        tabs.add(self.monitor_frame, text="Model monitoring")

        self.status = tk.StringVar(value="Ready — choose an input file and run the analysis.")
        ttk.Label(self, textvariable=self.status, padding=(10, 0, 10, 8)).pack(fill="x")

    def _browse(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("Data", "*.csv *.json"), ("All", "*.*")])
        if path:
            self.input_var.set(path)

    def _show(self, result: dict) -> None:
        self.tree.delete(*self.tree.get_children())
        for key, value in result.items():
            text = value if isinstance(value, str) else json.dumps(value, default=str)[:400]
            self.tree.insert("", "end", values=(key, text))

    def _refresh_history(self) -> None:
        self.history.delete(*self.history.get_children())
        for row in self.store.list_runs(self.title):
            self.history.insert("", "end", values=row)

    def _refresh_alerts(self) -> None:
        self.alert_tree.delete(*self.alert_tree.get_children())
        for row in self.store.list_alerts():
            self.alert_tree.insert("", "end", values=row)

    def _note(self) -> None:
        if not self.result:
            messagebox.showinfo(self.title, "Run an analysis first.")
            return
        case_id = self.store.add_case(self.title, self.result.get("summary", "analysis"))
        self.store.add_finding(case_id, "Saved from desktop application")
        self.store.audit("case_saved", f"case #{case_id}")
        self.status.set(f"Saved case #{case_id}")
        self._refresh_history()

    def _alerts(self) -> None:
        if not self.explanations:
            messagebox.showinfo(self.title, "Run an analysis first.")
            return
        for item in self.explanations:
            if item["combined_score"] >= 0.3:
                self.store.create_alert(None, self.title, item["subject"], item["combined_score"])
        self._refresh_alerts()
        self.status.set(f"Created {len(self.store.alert_stats())} alerts in total")

    def _update_alert(self) -> None:
        selected = self.alert_tree.selection()
        if not selected:
            messagebox.showinfo(self.title, "Select an alert first.")
            return
        alert_id = int(self.alert_tree.item(selected[0], "values")[0])
        self.store.update_alert(alert_id, self.status_var.get(), "Reviewed in GUI", "analyst")
        self._refresh_alerts()
        self.store.audit("alert_reviewed", f"#{alert_id} by analyst")

    def _report(self) -> None:
        if not self.result:
            messagebox.showinfo(self.title, "Run an analysis first.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".html", initialfile="draft_report.html")
        if not path:
            return
        Path(path).write_text(draft_report(self.title, self.result, self.explanations,
                                           self.store.list_alerts()), encoding="utf-8")
        self.store.audit("report_drafted", path)
        self.status.set(f"Draft report written to {path}")

    def _synthetic(self) -> None:
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="synthetic_transactions.csv")
        if not path:
            return
        rows = generate_transactions(120, scenario="mixed")
        with Path(path).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        self.input_var.set(path)
        self.status.set(f"Generated {len(rows)} synthetic rows — press Run analysis")

    def _drift(self) -> None:
        baseline = [0.2, 0.3, 0.25, 0.3, 0.4, 0.35, 0.2]
        current = [float(i.get("combined_score", 0.2)) for i in self.explanations] or baseline
        report = drift_report(baseline, current)
        self.monitor_text.delete("1.0", "end")
        self.monitor_text.insert("1.0", json.dumps(report, indent=2))
        self.store.audit("drift_check", report["summary"])

    def run(self) -> None:
        path = self.input_var.get()
        if not path:
            messagebox.showwarning(self.title, "Choose an input file first.")
            return
        try:
            self.rows = read_rows(path)
            self.result = dict(self.analyzer(self.rows))
            ml_scores = None
            if self.ml_var.get():
                if self.model is None:
                    self.model = RiskModel()
                self.result["ml_risk"] = self.model.score_rows(self.rows)
                ml_scores = [s["risk"] for s in self.result["ml_risk"]["scores"]]
            rules = RuleEngine().evaluate(self.rows) if self.rules_var.get() else {"items": []}
            self.result["rule_engine"] = {"summary": rules["summary"]}
            self.explanations = [
                explain(rule["subject"], rule["hits"],
                        ml_scores[i] if ml_scores and i < len(ml_scores) else None)
                for i, rule in enumerate(rules["items"])
            ]
            self.explain_text.delete("1.0", "end")
            self.explain_text.insert("1.0", "\n\n".join(render_text(e) for e in self.explanations[:40]))
            run_id = self.store.save_run(self.title, str(self.result.get("summary", "analysis")), self.result)
            self.store.audit("analysis_run", f"run #{run_id}, {len(self.rows)} rows")
            self._show(self.result)
            self.chart.plot(chart_values(self.result), "bar", f"{self.title} — run #{run_id}")
            self._refresh_history()
            self._refresh_alerts()
            self.status.set(f"Run #{run_id} complete — {len(self.rows)} rows analysed.")
        except Exception as exc:
            messagebox.showerror(self.title, str(exc))
            self.status.set(f"Error: {exc}")


def launch(title: str, analyzer, db_path: str = "forensic_cases.db") -> None:
    """Start the desktop app, or run a headless self-test with --selftest."""
    if "--selftest" in sys.argv:
        rows = generate_transactions(12, scenario="mixed")
        result = dict(analyzer(rows))
        ml = RiskModel().score_rows(rows)
        rules = RuleEngine().evaluate(rows)
        explanations = [explain(r["subject"], r["hits"], ml["scores"][i]["risk"])
                        for i, r in enumerate(rules["items"])]
        print(json.dumps({"title": title, "selftest": "ok", "summary": result.get("summary"),
                          "rule_alerts": len(rules["flagged"]),
                          "explanations": len(explanations)}, default=str))
        return
    root = tk.Tk()
    root.title(f"{title} — Financial Forensics Suite")
    root.geometry("1040x720")
    ForensicApp(root, title, analyzer, db_path)
    root.mainloop()
