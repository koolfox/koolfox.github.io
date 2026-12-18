"""Household power: what helps a GRU see more? (inputs, longer window, longer horizon)

Same data rules as the recorded run: hourly means of complete hours only, gaps kept,
70/15/15 split by (first) target time, scalers fit on training hours only.
Model for every variant: one GRU(32) + Dense(horizon), Adam, MSE, early stopping on
val_loss (patience 10, best weights), epochs cap 100. Seeds fixed below.
Temperature: Open-Meteo historical archive (ERA5 based), grid point near Sceaux
(48.78 N, 2.29 E). Only temperatures up to the last input hour enter the model.
Calendar: hour-of-day and day-of-week as sine/cosine of each input hour.
"""

import hashlib
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf

GROUP = "submeters"
SEEDS = [42, 1, 2]
OUT = Path("/kaggle/working")
VARIANTS = {
    "inputs": [
        ("A_L24_H1_power", 24, 1, False, False),
        ("B_L24_H1_calendar", 24, 1, True, False),
        ("C_L24_H1_calendar_temp", 24, 1, True, True),
    ],
    "submeters": [
        ("H_L24_H1_power_submeters", 24, 1, False, False),
        ("I_L24_H1_power_submeters_calendar", 24, 1, True, False),
    ],
    "long": [
        ("D_L168_H1_power", 168, 1, False, False),
        ("E_L168_H1_calendar_temp", 168, 1, True, True),
        ("F_L168_H24_power", 168, 24, False, False),
        ("G_L168_H24_calendar_temp", 168, 24, True, True),
    ],
}[GROUP]
BATCH = 128 if GROUP == "long" else 64

path = next(Path("/kaggle/input").rglob("household_power_consumption.txt"))
digest = hashlib.sha256(path.read_bytes()).hexdigest()
assert digest == "4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7"
df = pd.read_csv(path, sep=";", na_values=["?"], low_memory=False)
df["datetime"] = pd.to_datetime(df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M:%S")
df = df.set_index("datetime").sort_index()
summary = df["Global_active_power"].resample("1h").agg(["mean", "count"])
hourly = summary["mean"].where(summary["count"] == 60)
index = hourly.index

# --- clock convention of the household file, decided from the data itself ---
dst_day = df.loc["2007-03-25"]
has_0200 = bool(((dst_day.index.hour == 2)).any())
dup_minutes = int(df.index.duplicated().sum())
clock = "fixed_offset_no_dst" if has_0200 and dup_minutes == 0 else "local_with_dst"

# --- temperature (fetched remotely on Kaggle) ---
url = ("https://archive-api.open-meteo.com/v1/archive?latitude=48.78&longitude=2.29"
       "&start_date=2006-12-15&end_date=2010-11-27&hourly=temperature_2m&timezone=GMT")
with urllib.request.urlopen(url, timeout=120) as response:
    payload = json.load(response)
temp_utc = pd.Series(payload["hourly"]["temperature_2m"],
                     index=pd.to_datetime(payload["hourly"]["time"]), dtype=float)
if clock == "fixed_offset_no_dst":
    temp_local = temp_utc.copy()
    temp_local.index = temp_local.index + pd.Timedelta(hours=1)  # CET, no DST shift
else:
    loc = temp_utc.tz_localize("UTC").tz_convert("Europe/Paris").tz_localize(None)
    temp_local = loc[~loc.index.duplicated(keep="first")]
temperature = temp_local.reindex(index).interpolate(limit=2).to_numpy()

n = len(hourly)
train_end, val_end = int(n * 0.70), int(n * 0.85)
power = hourly.to_numpy()
p_mean, p_std = np.nanmean(power[:train_end]), np.nanstd(power[:train_end])
t_mean, t_std = np.nanmean(temperature[:train_end]), np.nanstd(temperature[:train_end])
power_s = (power - p_mean) / p_std
temp_s = (temperature - t_mean) / t_std
hour, dow = index.hour.to_numpy(), index.dayofweek.to_numpy()
calendar = np.stack([np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24),
                     np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7)], axis=1)


# Sub-meters (UCI): S1 kitchen, S2 laundry, S3 water heater + AC, in Wh per minute; the
# rest of the house is Global_active_power * 1000 / 60 - S1 - S2 - S3. Hourly means in kW,
# kept only for the same complete hours as the target, scaled with training hours only.
minute_parts = pd.DataFrame({
    "kitchen": df["Sub_metering_1"], "laundry": df["Sub_metering_2"], "heater_ac": df["Sub_metering_3"],
})
minute_parts["other"] = df["Global_active_power"] * 1000 / 60 - minute_parts.sum(axis=1, min_count=3)
sub_hourly = (minute_parts.resample("1h").mean() * 60 / 1000).reindex(index)
sub = sub_hourly.to_numpy(dtype=float)
sub[summary["count"].reindex(index).to_numpy() != 60] = np.nan
sub_s = (sub - np.nanmean(sub[:train_end], axis=0)) / np.nanstd(sub[:train_end], axis=0)


def features(use_cal, use_temp):
    cols = [power_s[:, None]]
    if GROUP == "submeters":
        cols.append(sub_s)
    if use_cal:
        cols.append(calendar)
    if use_temp:
        cols.append(temp_s[:, None])
    return np.concatenate(cols, axis=1).astype(np.float32)


def windows(feat, lookback, horizon, start, stop):
    """i = index of the first target hour; the split is decided by i."""
    idx = np.arange(max(lookback, start), stop - horizon + 1)
    bad_f = np.concatenate([[0], np.cumsum(~np.isfinite(feat).all(1))])
    bad_t = np.concatenate([[0], np.cumsum(~np.isfinite(power_s))])
    good = (bad_f[idx] - bad_f[idx - lookback] == 0) & (bad_t[idx + horizon] - bad_t[idx] == 0)
    idx = idx[good]
    X = feat[idx[:, None] + np.arange(-lookback, 0)]
    Y = power_s[idx[:, None] + np.arange(horizon)].astype(np.float32)
    return X, Y, idx


def kw(a):
    return np.asarray(a) * p_std + p_mean


def mae_by_h(truth, pred):
    return np.nanmean(np.abs(truth - pred), axis=0)


def baselines(idx, horizon, lookback):
    k = np.arange(horizon)
    out = {"Persistence": kw(np.repeat(power_s[idx - 1][:, None], horizon, axis=1)),
           "SameHourYesterday": kw(power_s[idx[:, None] + k - 24])}
    if lookback >= 168:
        out["SameHourLastWeek"] = kw(power_s[idx[:, None] + k - 168])
    return out


def summarize(truth, pred):
    by_h = mae_by_h(truth, pred)
    res = {"mae_kw": float(np.nanmean(np.abs(truth - pred))),
           "rmse_kw": float(np.sqrt(np.nanmean((truth - pred) ** 2)))}
    if truth.shape[1] > 1:
        res["mae_kw_at_horizon"] = {str(h): float(by_h[h - 1]) for h in (1, 3, 6, 12, 24)}
    return res


report = {"group": GROUP, "seeds": SEEDS, "batch_size": BATCH, "max_epochs": 100, "patience": 10,
          "dataset_sha256": digest, "clock_convention": clock, "has_0200_on_2007_03_25": has_0200,
          "duplicate_minute_timestamps": dup_minutes,
          "temperature_source": url, "temperature_missing_after_join": int(np.isnan(temperature).sum()),
          "temperature_train_mean_c": float(t_mean),
          "corr_hourly_power_temperature": float(pd.Series(power).corr(pd.Series(temperature))),
          "variants": {}, "versions": {"tensorflow": tf.__version__, "pandas": pd.__version__}}

for name, lookback, horizon, use_cal, use_temp in VARIANTS:
    feat = features(use_cal, use_temp)
    Xtr, Ytr, _ = windows(feat, lookback, horizon, 0, train_end)
    Xva, Yva, iva = windows(feat, lookback, horizon, train_end, val_end)
    Xte, Yte, ite = windows(feat, lookback, horizon, val_end, n)
    truth_va, truth_te = kw(Yva), kw(Yte)
    v = {"lookback": lookback, "horizon": horizon, "calendar": use_cal, "temperature": use_temp,
         "n_features": feat.shape[1],
         "window_counts": {"train": len(Xtr), "validation": len(Xva), "test": len(Xte)},
         "baselines_test": {b: summarize(truth_te, p) for b, p in baselines(ite, horizon, lookback).items()},
         "baselines_validation": {b: summarize(truth_va, p) for b, p in baselines(iva, horizon, lookback).items()},
         "runs": []}
    for seed in SEEDS:
        tf.keras.utils.set_random_seed(seed)
        model = tf.keras.Sequential([tf.keras.layers.Input(shape=(lookback, feat.shape[1])),
                                     tf.keras.layers.GRU(32), tf.keras.layers.Dense(horizon)])
        model.compile(optimizer="adam", loss="mse")
        early = tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=10,
                                                 restore_best_weights=True)
        t0 = time.perf_counter()
        hist = model.fit(Xtr, Ytr, validation_data=(Xva, Yva), epochs=100, batch_size=BATCH,
                         callbacks=[early], verbose=2)
        v["runs"].append({
            "seed": seed, "parameters": model.count_params(),
            "epochs_run": len(hist.history["loss"]),
            "best_epoch": int(np.argmin(hist.history["val_loss"]) + 1),
            "training_seconds": time.perf_counter() - t0,
            "validation": summarize(truth_va, kw(model.predict(Xva, verbose=0))),
            "test": summarize(truth_te, kw(model.predict(Xte, verbose=0))),
        })
        report["variants"][name] = v
        (OUT / f"extensions_{GROUP}.json").write_text(json.dumps(report, indent=2))
        print(name, "seed", seed, "done", flush=True)
    maes = [r["test"]["mae_kw"] for r in v["runs"]]
    v["test_mae_mean_kw"], v["test_mae_sd_kw"] = float(np.mean(maes)), float(np.std(maes, ddof=1))
    vm = [r["validation"]["mae_kw"] for r in v["runs"]]
    v["validation_mae_mean_kw"] = float(np.mean(vm))
    (OUT / f"extensions_{GROUP}.json").write_text(json.dumps(report, indent=2))
print("done")
