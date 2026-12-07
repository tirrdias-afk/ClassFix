"""Жүктемелік тест нәтижелерінен графиктер салу (loadtest/results/*.png)."""
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
labels = [f"{s['users']} қолд." for s in summary]

fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
charts = [
    ("Жауап уақыты, мс", [("avg_ms", "орташа"), ("median_ms", "медиана"), ("p95_ms", "95%")]),
    ("Өткізу қабілеті (Throughput), сұраныс/с", [("rps", "RPS")]),
    ("Қате сұраныстар, %", [("error_rate_pct", "Error rate")]),
    ("Сервер ресурстары", [("cpu_avg_pct", "CPU орташа, %"), ("cpu_max_pct", "CPU макс, %"),
                           ("ram_max_mb", "RAM макс, МБ")]),
]
for ax, (title, series) in zip(axes.flat, charts):
    width = 0.8 / len(series)
    for i, (key, name) in enumerate(series):
        xs = [x + (i - (len(series) - 1) / 2) * width for x in range(len(summary))]
        bars = ax.bar(xs, [s[key] for s in summary], width, label=name)
        ax.bar_label(bars, fmt="%g", fontsize=8)
    ax.set_xticks(range(len(summary)), labels)
    ax.set_title(title, fontsize=11)
    if key == "error_rate_pct":  # барлығы 0 болса да, ось 0..1% көрсетілсін
        ax.set_ylim(0, max(1, max(s[key] for s in summary) * 1.3))
    ax.grid(axis="y", alpha=0.3)
    if len(series) > 1:
        ax.legend(fontsize=8)
fig.suptitle("ClassFix API — жүктемелік тестілеу (Locust)", fontsize=13)
fig.tight_layout()
fig.savefig(OUT / "load_summary.png", dpi=130)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4))
for s in summary:
    path = OUT / f"s{s['scenario']}_{s['users']}u_resources.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    t = [float(r["t"]) for r in rows]
    ax1.plot(t, [float(r["cpu"]) for r in rows], label=f"{s['users']} қолд.")
    ax2.plot(t, [float(r["ram_mb"]) for r in rows], label=f"{s['users']} қолд.")
ax1.set_title("CPU, % (уақыт бойынша)")
ax2.set_title("RAM, МБ (уақыт бойынша)")
for ax in (ax1, ax2):
    ax.set_xlabel("секунд")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "load_resources.png", dpi=130)
print("Графиктер:", OUT)

# Оңтайландыру: 100 пайдаланушы, 1 процесс және 4 процесс (uvicorn --workers 4)
w4_path = OUT / "summary_w4.json"
if w4_path.exists():
    one = [s for s in summary if s["users"] == 100][0]
    four = json.loads(w4_path.read_text(encoding="utf-8"))[0]
    metrics = [("avg_ms", "Орташа жауап, мс"), ("median_ms", "Медиана, мс"), ("p95_ms", "95%, мс"), ("rps", "Throughput, сұр/с")]
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.6))
    for ax, (key, title) in zip(axes, metrics):
        bars = ax.bar(["1 процесс", "4 процесс"], [one[key], four[key]], color=["#ef4444", "#22c55e"])
        ax.bar_label(bars, fmt="%g", fontsize=9)
        ax.set_title(title, fontsize=10)
        ax.grid(axis="y", alpha=0.3)
    fig.suptitle("100 пайдаланушы: оңтайландыруға дейін және кейін", fontsize=12)
    fig.tight_layout()
    fig.savefig(OUT / "load_workers.png", dpi=130)
