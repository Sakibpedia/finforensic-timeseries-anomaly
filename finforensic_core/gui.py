"""Tkinter desktop shell shared by all 20 forensic applications."""

from __future__ import annotations

import csv
import json
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .charts import ChartFrame
from .db import CaseStore
from .ml import RiskModel


def read_rows(path: str | Path) -> list[dict]:
    path = Path(path)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else [data]
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def chart_values(result: dict) -> list[float]:
    """Best-effort extraction of numeric series from any tool result."""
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
    """Tabbed desktop application: analyse, visualise, store, report."""

    def __init__(self, root: tk.Tk, title: str, analyzer, db_path: str = "forensic_cases.db") -> None:
        super().__init__(root)
        self.root = root
        self.title = title
        self.analyzer = analyzer
        self.store = CaseStore(db_path)
        self.result: dict = {}
        self.model = None
        self.pack(fill="both", expand=True)
        self._build()

    def _build(self) -> None:
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text=self.title, font=("Segoe UI", 15, "bold")).grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(top, text="Input CSV/JSON:").grid(row=1, column=0, sticky="w")
        self.input_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.input_var, width=52).grid(row=1, column=1, sticky="ew")
        ttk.Button(top, text="Browse", command=self._browse).grid(row=1, column=2)
        self.ml_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Include trained ML risk model", variable=self.ml_var).grid(row=1, column=3)
        ttk.Button(top, text="Run analysis", command=self.run).grid(row=2, column=1, pady=6, sticky="w")
        ttk.Button(top, text="Save case note", command=self._note).grid(row=2, column=2, pady=6)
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

        self.history_frame = ttk.Frame(tabs)
        self.history = ttk.Treeview(self.history_frame, columns=("id", "created", "summary"), show="headings")
        for col in ("id", "created", "summary"):
            self.history.heading(col, text=col.title())
        self.history.pack(fill="both", expand=True)
        ttk.Button(self.history_frame, text="Refresh history", command=self._refresh_history).pack(pady=4)
        tabs.add(self.history_frame, text="History / Cases")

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

    def _note(self) -> None:
        if not self.result:
            messagebox.showinfo(self.title, "Run an analysis first.")
            return
        case_id = self.store.add_case(self.title, self.result.get("summary", "analysis"))
        self.store.add_finding(case_id, "Saved from desktop application")
        self.status.set(f"Saved case #{case_id}")
        self._refresh_history()

    def run(self) -> None:
        path = self.input_var.get()
        if not path:
            messagebox.showwarning(self.title, "Choose an input file first.")
            return
        try:
            rows = read_rows(path)
            self.result = dict(self.analyzer(rows))
            if self.ml_var.get():
                if self.model is None:
                    self.model = RiskModel()
                self.result["ml_risk"] = self.model.score_rows(rows)
            run_id = self.store.save_run(self.title, str(self.result.get("summary", "analysis")), self.result)
            self._show(self.result)
            self.chart.plot(chart_values(self.result), "bar", f"{self.title} — run #{run_id}")
            self._refresh_history()
            self.status.set(f"Run #{run_id} complete — {len(rows)} rows analysed.")
        except Exception as exc:  # surface errors in the GUI instead of crashing
            messagebox.showerror(self.title, str(exc))
            self.status.set(f"Error: {exc}")


def launch(title: str, analyzer, db_path: str = "forensic_cases.db") -> None:
    """Start the desktop app, or run a headless self-test with --selftest."""
    if "--selftest" in sys.argv:
        rows = [
            {"date": "2026-01-01", "amount": "1200", "account": "A", "name": "Acme", "from": "A", "to": "B"},
            {"date": "2026-01-02", "amount": "-350", "account": "B", "name": "Other", "from": "B", "to": "A"},
        ]
        result = dict(analyzer(rows))
        result["ml_risk"] = RiskModel().score_rows(rows)
        print(json.dumps({"title": title, "selftest": "ok", "result": result}, default=str))
        return
    root = tk.Tk()
    root.title(f"{title} — Financial Forensics Suite")
    root.geometry("980x680")
    ForensicApp(root, title, analyzer, db_path)
    root.mainloop()
