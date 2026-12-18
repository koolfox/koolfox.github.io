"""More descriptive figures for the household power slides, from the raw UCI file.

Same hourly rule as every run: an hour is kept only when all 60 minutes are valid.
Splits use the same 70/15/15 boundaries of the hourly axis as the models.
"""
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = Path("/kaggle/working")
BLUE, ORANGE, GRAY, INK = "#2563eb", "#d9822b", "#8a94a6", "#172134"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False})
path = next(Path("/kaggle/input").rglob("household_power_consumption.txt"))
digest = hashlib.sha256(path.read_bytes()).hexdigest()
assert digest == "4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7"
df = pd.read_csv(path, sep=";", na_values=["?"], low_memory=False)
df["datetime"] = pd.to_datetime(df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M:%S")
df = df.set_index("datetime").sort_index()
minute = df["Global_active_power"]
s = minute.resample("1h").agg(["mean", "count"])
hourly = s["mean"].where(s["count"] == 60)
n = len(hourly)
train_end, val_end = int(n * 0.70), int(n * 0.85)
facts = {"dataset_sha256": digest}

# 1. One real weekday, minute by minute, with hourly means
day = None
for d in pd.date_range("2008-01-07", "2008-03-31", freq="D"):
    block = minute.loc[str(d.date())]
    if d.dayofweek < 5 and len(block) == 1440 and block.notna().all():
        day = d
        break
block = minute.loc[str(day.date())]
hours = hourly.loc[str(day.date())]
fig, ax = plt.subplots(figsize=(11, 3.8))
ax.plot(block.index, block.values, color=GRAY, lw=0.8, label="Each minute")
ax.step(hours.index, hours.values, where="post", color=BLUE, lw=2.2, label="Hourly mean")
ax.set_ylabel("Active power (kW)")
ax.set_title(f"One weekday, {day.date()} ({day.day_name()}): 1,440 minute readings")
ax.legend(loc="upper left")
fig.autofmt_xdate()
fig.tight_layout()
fig.savefig(OUT / "data_one_day.png", dpi=150)
plt.close(fig)
facts["one_day"] = {"date": str(day.date()), "minute_max_kw": float(block.max()),
                    "minute_min_kw": float(block.min()), "daily_mean_kw": float(block.mean())}

# 2. Distribution of hourly power
valid = hourly.dropna()
fig, ax = plt.subplots(figsize=(8, 3.8))
ax.hist(valid.values, bins=80, color=BLUE)
ax.axvline(valid.median(), color=INK, ls="--", label=f"median {valid.median():.2f} kW")
ax.axvline(valid.mean(), color=ORANGE, ls="-", label=f"mean {valid.mean():.2f} kW")
ax.set_xlabel("Hourly mean power (kW)")
ax.set_ylabel("Number of hours")
ax.legend()
fig.tight_layout()
fig.savefig(OUT / "data_distribution.png", dpi=150)
plt.close(fig)

# 3. The worked example hour: 16 Dec 2006, 18:00-18:59
ex = minute.loc["2006-12-16 18:00":"2006-12-16 18:59"]
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.plot(range(60), ex.values, marker="o", ms=3, color=GRAY, lw=1, label="60 minute readings")
ax.axhline(ex.mean(), color=BLUE, lw=2.2, label=f"hourly mean {ex.mean():.4f} kW")
ax.set_xlabel("Minute within 18:00-18:59, 16 Dec 2006")
ax.set_ylabel("Active power (kW)")
ax.legend()
fig.tight_layout()
fig.savefig(OUT / "data_hour_example.png", dpi=150)
plt.close(fig)
facts["hour_example"] = {"n": int(ex.notna().sum()), "mean_kw": float(ex.mean())}

# 4. Missing minutes per day over the whole period
miss = minute.isna().resample("1D").sum()
fig, ax = plt.subplots(figsize=(11, 3.2))
ax.bar(miss.index, miss.values, width=1.0, color=ORANGE)
ax.set_ylabel("Missing minutes per day")
ax.set_ylim(0, 1440)
ax.set_title("Where the gaps are: most days complete, a few long outages")
fig.tight_layout()
fig.savefig(OUT / "data_missing.png", dpi=150)
plt.close(fig)
facts["missing"] = {"days_with_any_missing": int((miss > 0).sum()), "days_total": int(len(miss)),
                    "days_fully_missing": int((miss >= 1440).sum())}

# 5. Whole period with the time split shaded (daily mean of complete hours)
daily = hourly.resample("1D").mean()
t_val, t_test = hourly.index[train_end], hourly.index[val_end]
fig, ax = plt.subplots(figsize=(11, 3.6))
ax.axvspan(hourly.index[0], t_val, color=BLUE, alpha=0.08)
ax.axvspan(t_val, t_test, color=ORANGE, alpha=0.12)
ax.axvspan(t_test, hourly.index[-1], color=INK, alpha=0.08)
ax.plot(daily.index, daily.values, color=INK, lw=0.7)
ymax = float(np.nanmax(daily.values))
for x0, x1, lab in ((hourly.index[0], t_val, "Train 70%"), (t_val, t_test, "Validation 15%"),
                    (t_test, hourly.index[-1], "Test 15%")):
    ax.text(x0 + (x1 - x0) / 2, ymax * 0.97, lab, ha="center", va="top", fontsize=10, color=INK)
ax.set_ylabel("Daily mean power (kW)")
fig.tight_layout()
fig.savefig(OUT / "data_split.png", dpi=150)
plt.close(fig)

# 6. One real 25-hour sample at the start of the test period
vals = hourly.to_numpy()
i = next(k for k in range(val_end, n) if np.isfinite(vals[k - 24:k + 1]).all())
win = hourly.iloc[i - 24:i + 1]
fig, ax = plt.subplots(figsize=(10, 3.6))
ax.plot(win.index[:-1], win.values[:-1], marker="o", ms=4, color=BLUE, label="24 input hours")
ax.plot(win.index[-1:], win.values[-1:], marker="*", ms=16, color=ORANGE, ls="none", label="Target: next hour")
ax.plot(win.index[-1:], win.values[-2:-1], marker="s", ms=9, mfc="none", color=INK, ls="none",
        label="Simple guess: repeat last hour")
ax.set_ylabel("Hourly mean power (kW)")
ax.legend(loc="upper left", fontsize=9)
fig.autofmt_xdate()
fig.tight_layout()
fig.savefig(OUT / "data_window_example.png", dpi=150)
plt.close(fig)
facts["window_example"] = {"target_time": str(win.index[-1]), "target_kw": float(win.values[-1]),
                           "last_input_kw": float(win.values[-2])}

# 7. Sliding windows: three consecutive samples on real data
j = i + 30
seg = hourly.iloc[j - 26:j + 4]
fig, axes = plt.subplots(3, 1, figsize=(10, 4.6), sharex=True)
for k, ax in enumerate(axes):
    target = j + k
    ax.plot(seg.index, seg.values, color="#c9d1de", lw=1)
    inp = hourly.iloc[target - 24:target]
    tgt = hourly.iloc[target:target + 1]
    ax.plot(inp.index, inp.values, color=BLUE, lw=2)
    ax.plot(tgt.index, tgt.values, marker="*", ms=12, color=ORANGE, ls="none")
    ax.set_ylabel(f"sample {k + 1}", fontsize=8)
    ax.tick_params(labelsize=8)
axes[0].set_title("Each new sample moves the 24-hour window one hour forward (blue: input, star: target)")
fig.autofmt_xdate()
fig.tight_layout()
fig.savefig(OUT / "data_sliding_windows.png", dpi=150)
plt.close(fig)

(OUT / "eda_figures.json").write_text(json.dumps(facts, indent=2))
print(json.dumps(facts, indent=2))
