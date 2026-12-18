"""Where the household's electricity goes: sub-meters from the UCI description.

Sub_metering_1 kitchen (dishwasher, oven, microwave), Sub_metering_2 laundry room
(washing machine, tumble drier, refrigerator, light), Sub_metering_3 electric water
heater and air conditioner, all in Wh of active energy per minute. Energy not covered
by the sub-meters: Global_active_power * 1000 / 60 - S1 - S2 - S3 (UCI formula).
Only rows where all four values are present are used.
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
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
COL = {"Kitchen": "#2563eb", "Laundry": "#94b4f5", "Water heater + AC": "#d9822b", "Other": "#8a94a6"}
path = next(Path("/kaggle/input").rglob("household_power_consumption.txt"))
digest = hashlib.sha256(path.read_bytes()).hexdigest()
assert digest == "4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7"
df = pd.read_csv(path, sep=";", na_values=["?"], low_memory=False)
df["datetime"] = pd.to_datetime(df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M:%S")
df = df.set_index("datetime").sort_index()
cols = ["Global_active_power", "Global_reactive_power", "Voltage", "Global_intensity",
        "Sub_metering_1", "Sub_metering_2", "Sub_metering_3"]
ok = df[cols].notna().all(axis=1)
d = df.loc[ok, cols]
wh = pd.DataFrame({
    "Kitchen": d["Sub_metering_1"], "Laundry": d["Sub_metering_2"], "Water heater + AC": d["Sub_metering_3"],
})
wh["Other"] = d["Global_active_power"] * 1000 / 60 - wh.sum(axis=1)
total = wh.sum().sum()
share = (wh.sum() / total * 100).to_dict()
facts = {"dataset_sha256": digest, "rows_used": int(ok.sum()), "rows_total": int(len(df)),
         "energy_share_percent": {k: float(v) for k, v in share.items()},
         "total_energy_mwh": float(total / 1e6),
         "negative_other_minutes_percent": float((wh["Other"] < -0.5).mean() * 100)}

# 1. Share of energy
fig, ax = plt.subplots(figsize=(8, 3.6))
names = list(share)
vals = [share[k] for k in names]
ax.barh(names, vals, color=[COL[k] for k in names])
for k, v in enumerate(vals):
    ax.text(v + 0.8, k, f"{v:.1f}%", va="center")
ax.invert_yaxis()
ax.set_xlim(0, max(vals) * 1.18)
ax.set_xlabel("Share of total active energy, Dec 2006 - Nov 2010 (%)")
fig.tight_layout()
fig.savefig(OUT / "sub_energy_share.png", dpi=150)
plt.close(fig)

# 2. Average power by hour of day, stacked by source (Wh per minute x 60 / 1000 = kW)
kw = wh * 60 / 1000
by_hour = kw.groupby(kw.index.hour).mean()
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.stackplot(by_hour.index, [by_hour[k] for k in names], labels=names, colors=[COL[k] for k in names])
ax.set_xticks(range(0, 24, 2))
ax.set_xlabel("Hour of day")
ax.set_ylabel("Mean power (kW)")
ax.legend(loc="upper left", fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "sub_by_hour.png", dpi=150)
plt.close(fig)
facts["by_hour_kw"] = {k: [float(x) for x in by_hour[k]] for k in names}

# 3. Average power by month of year, stacked by source
by_month = kw.groupby(kw.index.month).mean()
fig, ax = plt.subplots(figsize=(9, 3.8))
bottom = np.zeros(12)
for k in names:
    ax.bar(by_month.index, by_month[k], bottom=bottom, color=COL[k], label=k)
    bottom += by_month[k].to_numpy()
ax.set_xticks(range(1, 13), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
ax.set_ylabel("Mean power (kW)")
ax.legend(fontsize=9, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.15))
fig.tight_layout()
fig.savefig(OUT / "sub_by_month.png", dpi=150)
plt.close(fig)
facts["by_month_kw"] = {k: [float(x) for x in by_month[k]] for k in names}

# 4. Correlation between the seven measured variables (minute level)
corr = d.corr()
labels = ["Active power", "Reactive power", "Voltage", "Current", "Kitchen", "Laundry", "Heater + AC"]
fig, ax = plt.subplots(figsize=(7.5, 5.6))
im = ax.imshow(corr.to_numpy(), cmap="RdBu_r", vmin=-1, vmax=1)
for a in range(7):
    for b in range(7):
        v = corr.iloc[a, b]
        ax.text(b, a, f"{v:.2f}", ha="center", va="center", fontsize=8, color="white" if abs(v) > 0.6 else "#172134")
ax.set_xticks(range(7), labels, rotation=40, ha="right")
ax.set_yticks(range(7), labels)
ax.spines[:].set_visible(False)
fig.colorbar(im, ax=ax, fraction=0.04)
fig.tight_layout()
fig.savefig(OUT / "sub_correlation.png", dpi=150)
plt.close(fig)
facts["corr_active_power"] = {c: float(corr.loc["Global_active_power", c]) for c in cols}
facts["voltage_mean_v"] = float(d["Voltage"].mean())
(OUT / "submeters.json").write_text(json.dumps(facts, indent=2))
print(json.dumps(facts, indent=2)[:4000])
