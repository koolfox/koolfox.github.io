"""Comparison charts drawn only from recorded JSON outputs (no training, no raw data).

usage: python comparison_charts.py FIGURE_DIR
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
rob = json.loads((FIG / "robustness.json").read_text())
first = json.loads((FIG / "metrics.json").read_text())
BLUE, ORANGE, GRAY = "#416bb2", "#d9822b", "#8a94a6"

# 1. LSTM vs GRU: test MAE per seed, parameters, training time
seeds = [r["seed"] for r in rob["runs"]]
fig, axes = plt.subplots(1, 3, figsize=(11, 4.2))
x = np.arange(len(seeds))
for off, kind, color in ((-0.18, "LSTM", BLUE), (0.18, "GRU", ORANGE)):
    axes[0].bar(x + off, [r["models"][kind]["test"]["mae_kw"] for r in rob["runs"]], 0.36,
                label=kind, color=color)
axes[0].axhline(rob["baselines"]["test"]["Persistence"]["mae_kw"], color=GRAY, ls="--",
                label="Persistence")
axes[0].set_xticks(x, [str(s) for s in seeds])
axes[0].set_xlabel("Seed")
axes[0].set_ylim(0.3, 0.4)
axes[0].set_ylabel("Test MAE (kW)")
axes[0].legend(fontsize=11, loc="upper right")
axes[0].set_title("Accuracy per seed")
params = [rob["runs"][0]["models"][k]["parameters"] for k in ("LSTM", "GRU")]
axes[1].bar(["LSTM", "GRU"], params, color=[BLUE, ORANGE])
for i, p in enumerate(params):
    axes[1].text(i, p, f"{p:,}", ha="center", va="bottom")
axes[1].set_title("Trainable parameters")
secs = {k: [r["models"][k]["training_seconds"] / r["models"][k]["epochs_run"] for r in rob["runs"]]
        for k in ("LSTM", "GRU")}
axes[2].bar(["LSTM", "GRU"], [np.mean(secs["LSTM"]), np.mean(secs["GRU"])],
            yerr=[np.std(secs["LSTM"], ddof=1), np.std(secs["GRU"], ddof=1)], capsize=6,
            color=[BLUE, ORANGE])
axes[2].set_ylabel("Seconds per epoch (CPU)")
axes[2].set_title("Training time per epoch")
fig.tight_layout()
fig.savefig(FIG / "compare_lstm_gru.png", dpi=150)
plt.close(fig)

# 2. Validation vs test period
st, base = rob["split_stats"], rob["baselines"]
labels = ["Mean power (kW)", "Std of power (kW)", "Persistence MAE (kW)\n= mean hour-to-hour change"]
val = [st["validation"]["target_mean_kw"], st["validation"]["target_std_kw"],
       base["validation"]["Persistence"]["mae_kw"]]
test = [st["test"]["target_mean_kw"], st["test"]["target_std_kw"],
        base["test"]["Persistence"]["mae_kw"]]
fig, ax = plt.subplots(figsize=(9, 3.8))
x = np.arange(3)
ax.bar(x - 0.18, val, 0.36, label="Validation (Sep 2009 - Apr 2010)", color=BLUE)
ax.bar(x + 0.18, test, 0.36, label="Test (Apr - Nov 2010)", color=ORANGE)
for i in range(3):
    ax.text(i - 0.18, val[i], f"{val[i]:.2f}", ha="center", va="bottom")
    ax.text(i + 0.18, test[i], f"{test[i]:.2f}", ha="center", va="bottom")
ax.set_xticks(x, labels)
ax.legend()
fig.tight_layout()
fig.savefig(FIG / "compare_validation_test.png", dpi=150)
plt.close(fig)

# 3. First recorded run vs the same seed with early stopping vs the five-seed mean
s = rob["summary"]
seed42 = next(r for r in rob["runs"] if r["seed"] == 42)
fig, ax = plt.subplots(figsize=(8, 3.8))
x = np.arange(2)
kinds = ("LSTM", "GRU")
firsts = [first["metrics"][k]["mae_kw"] for k in kinds]
same = [seed42["models"][k]["test"]["mae_kw"] for k in kinds]
means = [s[k]["test_mae_kw"]["mean"] for k in kinds]
sds = [s[k]["test_mae_kw"]["sd"] for k in kinds]
w = 0.26
ax.bar(x - w, firsts, w, label="First run: seed 42, 40 epochs", color=GRAY)
ax.bar(x, same, w, label="Same seed 42, early stopping", color="#9db4dc")
ax.bar(x + w, means, w, yerr=sds, capsize=5, label="Mean of 5 seeds", color=BLUE)
for xs, vals, err in ((x - w, firsts, [0, 0]), (x, same, [0, 0]), (x + w, means, sds)):
    for xi, v, e in zip(xs, vals, err):
        ax.text(xi, v + e + 0.0015, f"{v:.4f}", ha="center", fontsize=11)
ax.axhline(base["test"]["Persistence"]["mae_kw"], color="black", ls="--", lw=1,
           label="Persistence")
ax.set_xticks(x, list(kinds))
ax.set_ylim(0.3, 0.4)
ax.set_ylabel("Test MAE (kW)")
ax.legend(fontsize=11, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
fig.tight_layout()
fig.savefig(FIG / "compare_first_rerun.png", dpi=150)
plt.close(fig)

# 4. Five-seed test MAE per seed, and seed 42 validation loss (redrawn from robustness.json)
fig, ax = plt.subplots(figsize=(8, 4))
labels = ["Repeat last hour", "Same hour\nyesterday", "LSTM", "GRU"]
for x, kind in ((2, "LSTM"), (3, "GRU")):
    vals = s[kind]["test_mae_kw"]["values"]
    ax.scatter([x] * len(vals), vals, color=BLUE, zorder=3)
    ax.errorbar(x, np.mean(vals), yerr=np.std(vals, ddof=1), fmt="_", color="black", capsize=8,
                markersize=30, zorder=4)
ax.scatter([0], [base["test"]["Persistence"]["mae_kw"]], color=GRAY, marker="s", s=60)
ax.scatter([1], [base["test"]["SeasonalNaive24h"]["mae_kw"]], color=GRAY, marker="s", s=60)
ax.set_xticks(range(4), labels)
ax.set_ylabel("Test MAE (kW)")
ax.set_title("Each dot is one seed; bar = mean ± SD")
fig.tight_layout()
fig.savefig(FIG / "seed_spread.png", dpi=150)
plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 4))
for kind, color in (("LSTM", BLUE), ("GRU", ORANGE)):
    vals = seed42["models"][kind]["validation_mse_scaled"]
    ax.plot(range(1, len(vals) + 1), vals, color=color, label=f"{kind} (seed 42)")
    best = seed42["models"][kind]["best_epoch"]
    ax.scatter([best], [vals[best - 1]], color=color, s=40, zorder=3)
ax.set_xlabel("Epoch")
ax.set_ylabel("Validation MSE (standardized)")
ax.legend()
fig.tight_layout()
fig.savefig(FIG / "validation_loss_robust.png", dpi=150)
plt.close(fig)
print("saved 5 charts")
