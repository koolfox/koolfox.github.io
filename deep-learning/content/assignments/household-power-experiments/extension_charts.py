"""Charts for the extension runs, drawn only from their recorded JSON outputs.

usage: python extension_charts.py FIGURE_DIR
Reads extensions_inputs.json (variants A-C) and extensions_long.json (variants D-G).
Variants with different lookbacks have different valid windows, so one-hour variants
are compared by their improvement over persistence on their own test windows.
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({"font.size": 13, "axes.spines.top": False, "axes.spines.right": False})

FIG = Path(sys.argv[1])
variants = {}
for name in ("extensions_inputs.json", "extensions_long.json", "extensions_submeters.json"):
    variants.update(json.loads((FIG / name).read_text())["variants"])

# 1. One-hour forecasts: improvement over persistence on the same test windows
labels = {
    "A_L24_H1_power": "24 h\npower",
    "B_L24_H1_calendar": "24 h\n+ hour/day",
    "C_L24_H1_calendar_temp": "24 h\n+ hour/day\n+ temp",
    "H_L24_H1_power_submeters": "24 h\n+ sub-meters",
    "I_L24_H1_power_submeters_calendar": "24 h\n+ sub-meters\n+ hour/day",
    "D_L168_H1_power": "168 h\npower",
    "E_L168_H1_calendar_temp": "168 h\n+ hour/day\n+ temp",
}
ORDER = list(labels)
one_hour = [k for k in ORDER if k in variants and variants[k]["horizon"] == 1]
fig, ax = plt.subplots(figsize=(12, 4.2))
for i, k in enumerate(one_hour):
    v = variants[k]
    pers = v["baselines_test"]["Persistence"]["mae_kw"]
    gains = [100 * (pers - r["test"]["mae_kw"]) / pers for r in v["runs"]]
    color = "#d9822b" if v["lookback"] == 168 else ("#1b4ea8" if "submeters" in k else "#416bb2")
    ax.bar(i, np.mean(gains), color=color)
    ax.scatter([i] * len(gains), gains, color="black", s=12, zorder=3)
    ax.text(i, max(max(gains), np.mean(gains)) + 0.5, f"mean {np.mean(gains):.1f}%", ha="center")
ax.set_xticks(range(len(one_hour)), [labels[k] for k in one_hour])
ax.set_ylabel("MAE reduction vs persistence (%)")
ax.set_ylim(0, 21)
ax.set_title("Next-hour forecast: GRU improvement over 'repeat last hour' (dots = seeds)")
fig.tight_layout()
fig.savefig(FIG / "ext_inputs_window.png", dpi=150)
plt.close(fig)

# 2. 24-hour forecasts: error by horizon for GRU and baselines
fig, ax = plt.subplots(figsize=(10, 4))
hs = [1, 3, 6, 12, 24]
f = variants["F_L168_H24_power"]
g = variants["G_L168_H24_calendar_temp"]
styles = {"Persistence": ("gray", "--"), "SameHourYesterday": ("#6e809c", ":"),
          "SameHourLastWeek": ("#a0a8b8", "-.")}
for b, (color, ls) in styles.items():
    ax.plot(hs, [f["baselines_test"][b]["mae_kw_at_horizon"][str(h)] for h in hs], ls=ls,
            color=color, marker="o", label=b)
for v, name, color in ((f, "GRU, power only", "#416bb2"),
                       (g, "GRU + hour/day + temperature", "#d9822b")):
    m = np.array([[r["test"]["mae_kw_at_horizon"][str(h)] for h in hs] for r in v["runs"]])
    ax.errorbar(hs, m.mean(0), yerr=m.std(0, ddof=1), color=color, marker="o", capsize=4,
                label=name)
ax.set_xticks(hs)
ax.set_xlabel("Hours ahead")
ax.set_ylabel("Test MAE (kW)")
ax.set_title("Forecasting the next 24 hours from the last 168 hours (3 seeds)")
ax.legend(fontsize=11, ncol=2)
fig.tight_layout()
fig.savefig(FIG / "ext_horizon.png", dpi=150)
plt.close(fig)
print("saved 2 charts")
