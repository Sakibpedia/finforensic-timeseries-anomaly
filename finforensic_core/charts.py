"""Dependency-free charts drawn on a Tkinter canvas."""

from __future__ import annotations

import tkinter as tk
from collections import Counter


class ChartFrame(tk.Frame):
    """Draw a simple bar, line or donut chart from a list of numbers."""

    def __init__(self, master) -> None:
        super().__init__(master)
        self.canvas = tk.Canvas(self, bg="#0b1220", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

    def clear(self) -> None:
        self.canvas.delete("all")

    def plot(self, values, kind: str = "bar", title: str = "") -> None:
        self.clear()
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 260)
        nums = [float(v) for v in values][:40]
        self.canvas.create_text(12, 14, anchor="nw", text=title or "Analysis chart",
                                fill="#9fc4ff", font=("Segoe UI", 11, "bold"))
        if not nums:
            self.canvas.create_text(w // 2, h // 2, text="No chartable values",
                                    fill="#7f95b8")
            return
        pad = 40
        span = max(max(nums) - min(nums), 1e-9)
        if kind == "line":
            points = []
            for i, v in enumerate(nums):
                x = pad + i * (w - 2 * pad) / max(len(nums) - 1, 1)
                y = h - pad - (v - min(nums)) / span * (h - 2 * pad)
                points.extend((x, y))
            self.canvas.create_line(*points, fill="#2b8cef", width=3)
        elif kind == "donut":
            counts = Counter(int(v) for v in nums)
            start = 0.0
            colors = ("#2b8cef", "#19b49b", "#f2bb33", "#8b6cf7")
            for i, (label, count) in enumerate(counts.items()):
                extent = 360.0 * count / len(nums)
                self.canvas.create_arc(pad, pad, w - pad, h - pad, start=start,
                                       extent=extent, style="arc", width=18,
                                       outline=colors[i % len(colors)])
                start += extent
        else:
            bar_w = (w - 2 * pad) / len(nums)
            for i, v in enumerate(nums):
                bh = (v - min(nums)) / span * (h - 2 * pad - 20) + 2
                x0 = pad + i * bar_w
                self.canvas.create_rectangle(x0, h - pad - bh, x0 + bar_w * 0.8, h - pad,
                                             fill="#2b8cef", outline="")
