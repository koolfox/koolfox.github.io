"""Descriptive figures for the household power dataset (UCI, one house in France).

Same hourly rule as the recorded run: an hour is kept only when all 60 minutes are valid.
Descriptive only: uses the whole period; models still use the train-only scaler.
"""
import hashlib, json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = Path("/kaggle/working")
path = next(Path("/kaggle/input").rglob("household_power_consumption.txt"))
digest = hashlib.sha256(path.read_bytes()).hexdigest()
assert digest == "4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7"
df = pd.read_csv(path, sep=";", na_values=["?"], low_memory=False)
df["datetime"] = pd.to_datetime(df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M:%S")
df = df.set_index("datetime").sort_index()
s = df["Global_active_power"].resample("1h").agg(["mean", "count"])
hourly = s["mean"].where(s["count"] == 60).dropna()

h = hourly.to_frame("kw")
h["hour"] = h.index.hour
h["weekend"] = h.index.dayofweek >= 5
h["month"] = h.index.month
season = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
          6: "Summer", 7: "Summer", 8: "Summer", 9: "Autumn", 10: "Autumn", 11: "Autumn"}
h["season"] = h["month"].map(season)

daily = h.groupby(["weekend", "hour"])["kw"].mean().unstack(0)
monthly = h.groupby("month")["kw"].mean()
by_season = h.groupby("season")["kw"].describe()
yearly_month = hourly.resample("MS").mean()
lag_corr = {str(k): float(hourly.autocorr(k)) for k in (1, 2, 3, 6, 12, 24, 168)}
# autocorr on the gap-preserving full hourly axis
full = s["mean"].where(s["count"] == 60)
lag_corr = {str(k): float(full.corr(full.shift(k))) for k in (1, 2, 3, 6, 12, 24, 168)}

stats = {
    "dataset_sha256": digest,
    "complete_hours": int(len(hourly)),
    "hourly_kw": {k: float(v) for k, v in hourly.describe(percentiles=[.1, .25, .5, .75, .9, .99]).items()},
    "daily_profile_kw": {"weekday": [float(x) for x in daily[False]], "weekend": [float(x) for x in daily[True]]},
    "peak_hour_weekday": int(daily[False].idxmax()), "min_hour_weekday": int(daily[False].idxmin()),
    "monthly_mean_kw": {int(k): float(v) for k, v in monthly.items()},
    "season_mean_kw": {k: float(v) for k, v in by_season["mean"].items()},
    "autocorrelation_by_lag_hours": lag_corr,
    "other_columns": [c for c in df.columns if c not in ("Date", "Time")],
}
(OUT / "eda.json").write_text(json.dumps(stats, indent=2))

fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(daily.index, daily[False], marker="o", label="Weekday")
ax.plot(daily.index, daily[True], marker="o", label="Weekend")
ax.set_xticks(range(0, 24, 2)); ax.set_xlabel("Hour of day"); ax.set_ylabel("Mean active power (kW)")
ax.grid(alpha=.3); ax.legend(); fig.tight_layout(); fig.savefig(OUT / "eda_daily_profile.png", dpi=150)

fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(yearly_month.index, yearly_month.values, marker="o")
ax.set_ylabel("Monthly mean power (kW)"); ax.set_xlabel("Month"); ax.grid(alpha=.3)
fig.tight_layout(); fig.savefig(OUT / "eda_monthly.png", dpi=150)

fig, ax = plt.subplots(figsize=(8, 4))
ax.hist(hourly.values, bins=80, color="tab:blue")
ax.axvline(hourly.median(), color="black", linestyle="--", label=f"median {hourly.median():.2f} kW")
ax.set_xlabel("Hourly mean power (kW)"); ax.set_ylabel("Hours"); ax.legend()
fig.tight_layout(); fig.savefig(OUT / "eda_distribution.png", dpi=150)

fig, ax = plt.subplots(figsize=(8, 4))
ks = list(lag_corr); ax.bar(ks, [lag_corr[k] for k in ks], color="tab:blue")
ax.set_xlabel("Lag (hours)"); ax.set_ylabel("Correlation"); ax.set_ylim(0, 1); ax.grid(axis="y", alpha=.3)
fig.tight_layout(); fig.savefig(OUT / "eda_autocorrelation.png", dpi=150)
print(json.dumps(stats, indent=1)[:3000])
