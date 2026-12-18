"""Charts for the household power slides, drawn only from recorded JSON outputs.

usage: python slide_charts.py FIGURE_DIR
No training and no raw data: every value comes from eda.json, metrics.json,
robustness.json, extensions_inputs.json or extensions_long.json, or from the
fixed split rule (70/15/15 of the hourly axis) and the layer formulas.
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

FIG = Path(sys.argv[1])
load = lambda name: json.loads((FIG / name).read_text())  # noqa: E731
eda, first, rob = load("eda.json"), load("metrics.json"), load("robustness.json")
ext = {**load("extensions_inputs.json")["variants"], **load("extensions_long.json")["variants"],
       **load("extensions_submeters.json")["variants"]}
BLUE, ORANGE, GRAY, INK, SOFT = "#2563eb", "#d9822b", "#8a94a6", "#172134", "#c9d1de"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 13})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=150)
    plt.close(fig)


# 1. First run: training and validation loss per epoch
fig, ax = plt.subplots(figsize=(9, 3.8))
for kind, color in (("LSTM", BLUE), ("GRU", ORANGE)):
    d = first["model_details"][kind]
    ep = np.arange(1, len(d["training_mse_scaled"]) + 1)
    ax.plot(ep, d["training_mse_scaled"], color=color, ls="--", label=f"{kind} training")
    ax.plot(ep, d["validation_mse_scaled"], color=color, label=f"{kind} validation")
ax.set_xlabel("Epoch")
ax.set_ylabel("MSE (standardized)")
ax.set_title("First run: both curves still falling at epoch 40")
ax.legend(ncol=2, fontsize=12)
save(fig, "slide_first_run_curves.png")

# 2. Parameters by part of the cell (layer formulas, 32 units, 1 input feature)
units, feat = 32, 1
block = lambda biases: feat * units + units * units + biases * units  # noqa: E731
lstm = {"input gate": block(1), "forget gate": block(1), "output gate": block(1), "candidate": block(1)}
gru = {"update gate": block(2), "reset gate": block(2), "candidate": block(2)}
dense = units + 1
assert sum(lstm.values()) + dense == first["model_details"]["LSTM"]["parameters"]
assert sum(gru.values()) + dense == first["model_details"]["GRU"]["parameters"]
fig, ax = plt.subplots(figsize=(9, 3.2))
colors = [BLUE, "#5b8def", "#94b4f5", "#c7d7fa"]
for row, (name, parts) in enumerate((("LSTM", lstm), ("GRU", gru))):
    left = 0
    for k, (part, val) in enumerate(parts.items()):
        ax.barh(row, val, left=left, color=colors[k], edgecolor="white")
        ax.text(left + val / 2, row, f"{part}\n{val:,}", ha="center", va="center", fontsize=11,
                color="white" if k < 2 else INK)
        left += val
    ax.barh(row, dense, left=left, color=ORANGE, edgecolor="white")
    ax.text(left + dense + 40, row, f"output {dense}  |  total {left + dense:,}", va="center", fontsize=12)
ax.set_yticks([0, 1], ["LSTM", "GRU"])
ax.invert_yaxis()
ax.set_xlim(0, 5600)
ax.set_xlabel("Trainable parameters")
save(fig, "slide_parameters.png")

# 3. MAE and RMSE side by side (five-seed means for the networks)
base = rob["baselines"]["test"]
S = rob["summary"]
names = ["Repeat last hour", "Same hour yesterday", "LSTM (5 seeds)", "GRU (5 seeds)"]
mae = [base["Persistence"]["mae_kw"], base["SeasonalNaive24h"]["mae_kw"],
       S["LSTM"]["test_mae_kw"]["mean"], S["GRU"]["test_mae_kw"]["mean"]]
rmse = [base["Persistence"]["rmse_kw"], base["SeasonalNaive24h"]["rmse_kw"],
        S["LSTM"]["test_rmse_kw"]["mean"], S["GRU"]["test_rmse_kw"]["mean"]]
fig, ax = plt.subplots(figsize=(9, 3.8))
x = np.arange(4)
ax.bar(x - 0.18, mae, 0.36, color=BLUE, label="MAE")
ax.bar(x + 0.18, rmse, 0.36, color=ORANGE, label="RMSE")
for xi, a, b in zip(x, mae, rmse):
    ax.text(xi - 0.18, a + 0.01, f"{a:.3f}", ha="center", fontsize=11)
    ax.text(xi + 0.18, b + 0.01, f"{b:.3f}", ha="center", fontsize=11)
ax.set_xticks(x, names)
ax.set_ylabel("Test error (kW)")
ax.set_title("RMSE is always above MAE: a few large errors weigh more")
ax.legend()
save(fig, "slide_mae_rmse.png")

# 4. Samples available in each experiment
groups = [("Exp 1-3, 6\n24 h -> next hour", ext["A_L24_H1_power"]["window_counts"]),
          ("Exp 4\n168 h -> next hour", ext["D_L168_H1_power"]["window_counts"]),
          ("Exp 5\n168 h -> next 24 h", ext["F_L168_H24_power"]["window_counts"])]
assert groups[0][1] == rob["window_counts"]
fig, ax = plt.subplots(figsize=(9, 3.4))
for k, (label, wc) in enumerate(groups):
    left = 0
    for part, color in (("train", BLUE), ("validation", ORANGE), ("test", INK)):
        ax.barh(k, wc[part], left=left, color=color, label=part if k == 0 else None)
        ax.text(left + wc[part] / 2, k, f"{wc[part]:,}", ha="center", va="center", color="white", fontsize=11)
        left += wc[part]
ax.set_yticks(range(3), [g[0] for g in groups])
ax.invert_yaxis()
ax.set_xlabel("Number of samples")
ax.legend(loc="lower right", fontsize=11)
ax.set_title("A 168 h window needs a full gap-free week")
save(fig, "slide_experiment_samples.png")

# 5. Every one-hour variant: MAE with spread, and the simple guess on the same windows
order = ["A_L24_H1_power", "B_L24_H1_calendar", "C_L24_H1_calendar_temp",
         "H_L24_H1_power_submeters", "I_L24_H1_power_submeters_calendar",
         "D_L168_H1_power", "E_L168_H1_calendar_temp"]
labels = ["24 h", "24 h\n+hour/day", "24 h\n+hour/day\n+temp", "24 h\n+sub-meters",
          "24 h\n+sub-meters\n+hour/day", "168 h", "168 h\n+hour/day\n+temp"]
fig, ax = plt.subplots(figsize=(11, 4))
for k, key in enumerate(order):
    v = ext[key]
    vals = [r["test"]["mae_kw"] for r in v["runs"]]
    color = ORANGE if v["lookback"] == 168 else ("#1b4ea8" if "submeters" in key else BLUE)
    ax.bar(k, np.mean(vals), yerr=np.std(vals, ddof=1), capsize=5, color=color)
    ax.plot([k - 0.4, k + 0.4], [v["baselines_test"]["Persistence"]["mae_kw"]] * 2, color=INK, ls="--")
    ax.text(k, np.mean(vals) - 0.006, f"{np.mean(vals):.3f}", ha="center", va="top", color="white", fontsize=12)
ax.plot([], [], color=INK, ls="--", label="Repeat last hour on the same windows")
ax.set_xticks(range(len(order)), labels)
ax.set_ylim(0.3, 0.4)
ax.set_ylabel("Test MAE (kW), GRU, 3 seeds")
ax.legend(fontsize=12, loc="upper center", bbox_to_anchor=(0.5, 1.16))
save(fig, "slide_ext_mae.png")

# 6. 24-hour forecast as a table-like heatmap
f_, g_ = ext["F_L168_H24_power"], ext["G_L168_H24_calendar_temp"]
hz = ["1", "3", "6", "12", "24"]
mean_h = lambda v, h: float(np.mean([r["test"]["mae_kw_at_horizon"][h] for r in v["runs"]]))  # noqa: E731
rows = [("GRU, power only", [mean_h(f_, h) for h in hz]),
        ("GRU + hour/day + temp", [mean_h(g_, h) for h in hz])]
for key, nm in (("Persistence", "Repeat last hour"), ("SameHourYesterday", "Same hour yesterday"),
                ("SameHourLastWeek", "Same hour last week")):
    rows.append((nm, [f_["baselines_test"][key]["mae_kw_at_horizon"][h] for h in hz]))
M = np.array([r[1] for r in rows])
fig, ax = plt.subplots(figsize=(9, 3.6))
im = ax.imshow(M, cmap="Blues", aspect="auto", vmin=0.3, vmax=0.8)
for a in range(M.shape[0]):
    for b in range(M.shape[1]):
        ax.text(b, a, f"{M[a, b]:.3f}", ha="center", va="center", color="white" if M[a, b] > 0.6 else INK, fontsize=12)
ax.set_xticks(range(5), [f"+{h} h" for h in hz])
ax.set_xlabel("Hours ahead")
ax.set_yticks(range(len(rows)), [r[0] for r in rows])
ax.spines[:].set_visible(False)
fig.colorbar(im, ax=ax, label="Test MAE (kW)")
save(fig, "slide_horizon_heatmap.png")

# 7. Improvement over "repeat last hour" across the whole study
def gain(v):
    p = v["baselines_test"]["Persistence"]["mae_kw"]
    return float(np.mean([100 * (p - r["test"]["mae_kw"]) / p for r in v["runs"]]))


pf = first["metrics"]["Persistence"]["mae_kw"]
best24 = min(b["mae_kw"] for b in f_["baselines_test"].values())
ladder = [
    ("First run, GRU, 1 seed", 100 * (pf - first["metrics"]["GRU"]["mae_kw"]) / pf, GRAY),
    ("Exp 2: selected model, 5 seeds", 100 * (rob["baselines"]["test"]["Persistence"]["mae_kw"] - S["selected_model_test_mae_mean_kw"]) / rob["baselines"]["test"]["Persistence"]["mae_kw"], BLUE),
    ("Exp 3: GRU + hour/day", gain(ext["B_L24_H1_calendar"]), BLUE),
    ("Exp 3: GRU + hour/day + temp", gain(ext["C_L24_H1_calendar_temp"]), BLUE),
    ("Exp 6: GRU + sub-meters", gain(ext["H_L24_H1_power_submeters"]), "#1b4ea8"),
    ("Exp 6: GRU + sub-meters + hour/day", gain(ext["I_L24_H1_power_submeters_calendar"]), "#1b4ea8"),
    ("Exp 4: GRU, 168 h", gain(ext["D_L168_H1_power"]), ORANGE),
    ("Exp 4: GRU, 168 h + hour/day + temp", gain(ext["E_L168_H1_calendar_temp"]), ORANGE),
    ("Exp 5: 24 h ahead vs best simple rule", 100 * (best24 - f_["test_mae_mean_kw"]) / best24, INK),
]
fig, ax = plt.subplots(figsize=(9.5, 4.4))
for k, (lab, val, color) in enumerate(ladder):
    ax.barh(k, val, color=color)
    ax.text(val + 0.2, k, f"{val:.1f}%", va="center", fontsize=12)
ax.set_yticks(range(len(ladder)), [l[0] for l in ladder])
ax.invert_yaxis()
ax.set_xlim(0, 20)
ax.set_xlabel("Lower error than the simple rule (%)")
save(fig, "slide_improvement_ladder.png")

# 8. Peak hours from the daily profile
dp = eda["daily_profile_kw"]
fig, ax = plt.subplots(figsize=(9.5, 4))
h = np.arange(24)
wk = np.array(dp["weekday"])
ax.bar(h, wk, color=[ORANGE if v >= 1.5 else SOFT for v in wk], label="Weekday hours (orange: 1.5 kW or more)")
ax.plot(h, dp["weekend"], color=BLUE, marker="o", ms=3, label="Weekend")
ax.set_xticks(range(0, 24, 2))
ax.set_xlabel("Hour of day")
ax.set_ylabel("Mean power (kW)")
ax.legend(fontsize=11, loc="upper center", bbox_to_anchor=(0.5, 1.18), ncol=2)
ax.set_title("")
save(fig, "slide_peak_hours.png")

# 9. Season mix of each split (fixed hourly axis and the 70/15/15 rule)
n_hours = 34589
idx = pd.date_range("2006-12-16 17:00", periods=n_hours, freq="h")
te, ve = int(n_hours * 0.70), int(n_hours * 0.85)
assert str(idx[te]) == first["train_end"] and str(idx[ve]) == first["test_start"]
assert str(idx[-1]) == rob["split_stats"]["test"]["period"][1]
season = pd.Series(idx.month, index=idx).map({12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
                                               6: "Summer", 7: "Summer", 8: "Summer", 9: "Autumn", 10: "Autumn", 11: "Autumn"})
parts = {"Train": season.iloc[:te], "Validation": season.iloc[te:ve], "Test": season.iloc[ve:]}
fig, ax = plt.subplots(figsize=(9, 3.2))
scol = {"Winter": INK, "Autumn": ORANGE, "Spring": "#94b4f5", "Summer": "#f2c14e"}
for k, (nm, ser) in enumerate(parts.items()):
    share = ser.value_counts(normalize=True)
    left = 0
    for sname in ("Winter", "Autumn", "Spring", "Summer"):
        v = 100 * share.get(sname, 0)
        ax.barh(k, v, left=left, color=scol[sname], label=sname if k == 0 else None)
        if v >= 6:
            ax.text(left + v / 2, k, f"{v:.0f}%", ha="center", va="center", fontsize=11,
                    color="white" if sname in ("Winter", "Autumn") else INK)
        left += v
ax.set_yticks(range(3), list(parts))
ax.invert_yaxis()
ax.set_xlim(0, 100)
ax.set_xlabel("Share of hours (%)")
ax.legend(ncol=4, fontsize=11, loc="upper center", bbox_to_anchor=(0.5, -0.25))
save(fig, "slide_season_mix.png")
print("saved 9 charts")
