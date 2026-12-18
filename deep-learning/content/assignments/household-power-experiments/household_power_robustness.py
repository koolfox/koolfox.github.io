"""Household power forecasting: multi-seed robustness check.

Same data pipeline as the recorded run (version 378049210): hourly means of complete
hours, 24 h lookback, 70/15/15 time split by target time, scaler fit on training hours.
Protocol fixed before running: seeds below, epochs cap 100, early stopping on val_loss
with patience 10 and best weights restored, model selected per seed on validation MAE.
Test metrics are reported for every seed; no seed is picked by test results.
"""

import hashlib
import json
import random
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import tensorflow as tf
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.preprocessing import StandardScaler

SEEDS = [42, 1, 2, 3, 4]
MAX_EPOCHS = 100
PATIENCE = 10
BATCH = 64
LOOKBACK = 24
OUT = Path("/kaggle/working")

matches = list(Path("/kaggle/input").rglob("household_power_consumption.txt"))
if len(matches) != 1:
    raise FileNotFoundError(f"found {len(matches)} data files")
DATA_PATH = matches[0]
EXPECTED_SHA256 = "4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7"
with open(DATA_PATH, "rb") as source:
    digest = hashlib.file_digest(source, "sha256").hexdigest()
if digest != EXPECTED_SHA256:
    raise ValueError("dataset hash mismatch")

df = pd.read_csv(DATA_PATH, sep=";", na_values=["?"], low_memory=False)
df["datetime"] = pd.to_datetime(df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M:%S")
df = df.set_index("datetime").sort_index()
summary = df["Global_active_power"].resample("1h").agg(["mean", "count"])
hourly = summary["mean"].where(summary["count"] == 60)

n = len(hourly)
train_end = int(n * 0.70)
val_end = int(n * 0.85)
scaler = StandardScaler().fit(hourly.iloc[:train_end].dropna().to_numpy().reshape(-1, 1))
scaled = (hourly.to_numpy() - scaler.mean_[0]) / scaler.scale_[0]


def make_windows(values, start, stop):
    inputs, targets, naive, seasonal, positions = [], [], [], [], []
    for i in range(max(LOOKBACK, start), stop):
        window = values[i - LOOKBACK : i + 1]
        if np.isfinite(window).all():
            inputs.append(window[:-1])
            targets.append(window[-1])
            naive.append(window[-2])
            seasonal.append(window[0])  # same hour one day earlier (t-24)
            positions.append(i)
    as32 = lambda a: np.asarray(a, dtype=np.float32)  # noqa: E731
    return (as32(inputs)[..., None], as32(targets), as32(naive), as32(seasonal), positions)


X_train, y_train, _, _, _ = make_windows(scaled, 0, train_end)
X_val, y_val, naive_val, seas_val, _ = make_windows(scaled, train_end, val_end)
X_test, y_test, naive_test, seas_test, pos_test = make_windows(scaled, val_end, n)


def to_kw(values):
    return scaler.inverse_transform(np.asarray(values).reshape(-1, 1)).ravel()


def scores(truth, pred):
    return {
        "mae_kw": float(mean_absolute_error(truth, pred)),
        "rmse_kw": float(np.sqrt(mean_squared_error(truth, pred))),
    }


val_truth, test_truth = to_kw(y_val), to_kw(y_test)
test_prev = to_kw(naive_test)
baselines = {
    "validation": {
        "Persistence": scores(val_truth, to_kw(naive_val)),
        "SeasonalNaive24h": scores(val_truth, to_kw(seas_val)),
    },
    "test": {
        "Persistence": scores(test_truth, test_prev),
        "SeasonalNaive24h": scores(test_truth, to_kw(seas_test)),
    },
}
split_stats = {}
for name, truth in (("train", to_kw(y_train)), ("validation", val_truth), ("test", test_truth)):
    split_stats[name] = {
        "target_mean_kw": float(truth.mean()),
        "target_std_kw": float(truth.std()),
        "mean_abs_hour_to_hour_change_kw": None,
    }
split_stats["validation"]["mean_abs_hour_to_hour_change_kw"] = float(
    np.mean(np.abs(val_truth - to_kw(naive_val)))
)
split_stats["test"]["mean_abs_hour_to_hour_change_kw"] = float(np.mean(np.abs(test_truth - test_prev)))
split_stats["validation"]["period"] = [str(hourly.index[train_end]), str(hourly.index[val_end - 1])]
split_stats["test"]["period"] = [str(hourly.index[val_end]), str(hourly.index[n - 1])]

# Largest 10% hour-to-hour changes in the test set (the "sudden jump" hours).
change = np.abs(test_truth - test_prev)
jump_mask = change >= np.quantile(change, 0.9)


def lag_diagnostics(pred):
    return {
        "corr_with_actual_same_hour": float(np.corrcoef(pred, test_truth)[0, 1]),
        "corr_with_previous_hour_actual": float(np.corrcoef(pred, test_prev)[0, 1]),
        "mae_to_persistence_forecast_kw": float(mean_absolute_error(test_prev, pred)),
        "mae_on_top10pct_change_hours_kw": float(mean_absolute_error(test_truth[jump_mask], pred[jump_mask])),
    }


diagnostics = {"Persistence": lag_diagnostics(test_prev)}
diagnostics["Persistence"]["mae_on_top10pct_change_hours_kw"] = float(
    mean_absolute_error(test_truth[jump_mask], test_prev[jump_mask])
)


def make_model(kind, seed):
    tf.keras.utils.set_random_seed(seed)
    layer = tf.keras.layers.LSTM if kind == "LSTM" else tf.keras.layers.GRU
    model = tf.keras.Sequential(
        [tf.keras.layers.Input(shape=(LOOKBACK, 1)), layer(32), tf.keras.layers.Dense(1)]
    )
    model.compile(optimizer="adam", loss="mse")
    return model


runs = []
report = {
    "protocol": {
        "seeds": SEEDS,
        "max_epochs": MAX_EPOCHS,
        "early_stopping": {"monitor": "val_loss", "patience": PATIENCE, "restore_best_weights": True},
        "batch_size": BATCH,
        "lookback_hours": LOOKBACK,
        "selection": "per seed, lowest validation MAE (kW), before test",
    },
    "dataset_sha256": digest,
    "window_counts": {"train": len(X_train), "validation": len(X_val), "test": len(X_test)},
    "split_stats": split_stats,
    "baselines": baselines,
    "top10pct_change_threshold_kw": float(np.quantile(change, 0.9)),
    "runs": runs,
    "versions": {"tensorflow": tf.__version__, "pandas": pd.__version__, "numpy": np.__version__},
}
histories_seed42 = {}
preds_seed42 = {}
for seed in SEEDS:
    random.seed(seed)
    np.random.seed(seed)
    run = {"seed": seed, "models": {}}
    for kind in ("LSTM", "GRU"):
        model = make_model(kind, seed)
        early = tf.keras.callbacks.EarlyStopping(
            monitor="val_loss", patience=PATIENCE, restore_best_weights=True
        )
        t0 = time.perf_counter()
        hist = model.fit(
            X_train, y_train, validation_data=(X_val, y_val),
            epochs=MAX_EPOCHS, batch_size=BATCH, callbacks=[early], verbose=2,
        )
        seconds = time.perf_counter() - t0
        val_pred = to_kw(model.predict(X_val, verbose=0))
        test_pred = to_kw(model.predict(X_test, verbose=0))
        run["models"][kind] = {
            "parameters": model.count_params(),
            "epochs_run": len(hist.history["loss"]),
            "best_epoch": int(np.argmin(hist.history["val_loss"]) + 1),
            "stopped_early": len(hist.history["loss"]) < MAX_EPOCHS,
            "training_seconds": seconds,
            "validation": scores(val_truth, val_pred),
            "test": scores(test_truth, test_pred),
            "test_diagnostics": lag_diagnostics(test_pred),
            "validation_mse_scaled": [float(x) for x in hist.history["val_loss"]],
        }
        if seed == 42:
            histories_seed42[kind] = hist.history["val_loss"]
            preds_seed42[kind] = test_pred
    run["selected_on_validation_mae"] = min(
        run["models"], key=lambda k: run["models"][k]["validation"]["mae_kw"]
    )
    runs.append(run)
    (OUT / "robustness.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print("finished seed", seed, flush=True)


def spread(kind, split, metric):
    vals = [r["models"][kind][split][metric] for r in runs]
    return {"mean": float(np.mean(vals)), "sd": float(np.std(vals, ddof=1)), "values": vals}


report["summary"] = {
    kind: {
        "test_mae_kw": spread(kind, "test", "mae_kw"),
        "test_rmse_kw": spread(kind, "test", "rmse_kw"),
        "validation_mae_kw": spread(kind, "validation", "mae_kw"),
        "best_epoch": [r["models"][kind]["best_epoch"] for r in runs],
    }
    for kind in ("LSTM", "GRU")
}
report["summary"]["selected_counts"] = {
    k: sum(r["selected_on_validation_mae"] == k for r in runs) for k in ("LSTM", "GRU")
}
report["summary"]["selected_model_test_mae_kw"] = spread_sel = [
    r["models"][r["selected_on_validation_mae"]]["test"]["mae_kw"] for r in runs
]
report["summary"]["selected_model_test_mae_mean_kw"] = float(np.mean(spread_sel))
(OUT / "robustness.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))

# Figures: same 168-hour consecutive test window rule as the recorded run.
start = 0
for j in range(max(0, len(pos_test) - 168)):
    if pos_test[j + 167] - pos_test[j] == 167:
        start = j
        break
end = min(start + 168, len(pos_test))
times = hourly.index[np.asarray(pos_test[start:end])]
plt.figure(figsize=(12, 4))
plt.plot(times, test_truth[start:end], label="Actual", color="black", linewidth=1.3)
plt.plot(times, test_prev[start:end], label="Persistence", alpha=0.8)
for kind in ("LSTM", "GRU"):
    plt.plot(times, preds_seed42[kind][start:end], label=f"{kind} (seed 42)", alpha=0.8)
plt.ylabel("Mean active power (kW)")
plt.xlabel("Time")
plt.legend()
plt.tight_layout()
plt.savefig(OUT / "test_predictions_robust.png", dpi=150)
plt.close()

plt.figure(figsize=(10, 4))
for kind in ("LSTM", "GRU"):
    vals = histories_seed42[kind]
    plt.plot(range(1, len(vals) + 1), vals, label=f"{kind} (seed 42)")
plt.xlabel("Epoch")
plt.ylabel("Validation MSE (standardized)")
plt.legend()
plt.tight_layout()
plt.savefig(OUT / "validation_loss_robust.png", dpi=150)
plt.close()

fig, ax = plt.subplots(figsize=(8, 4))
labels = ["Persistence", "Seasonal 24h", "LSTM", "GRU"]
for x, kind in ((2, "LSTM"), (3, "GRU")):
    vals = report["summary"][kind]["test_mae_kw"]["values"]
    ax.scatter([x] * len(vals), vals, color="tab:blue", zorder=3)
    ax.errorbar(x, np.mean(vals), yerr=np.std(vals, ddof=1), fmt="_", color="black",
                capsize=8, markersize=30, zorder=4)
ax.scatter([0], [baselines["test"]["Persistence"]["mae_kw"]], color="gray", marker="s")
ax.scatter([1], [baselines["test"]["SeasonalNaive24h"]["mae_kw"]], color="gray", marker="s")
ax.set_xticks(range(4), labels)
ax.set_ylabel("Test MAE (kW)")
ax.set_title(f"Test MAE over {len(SEEDS)} seeds (dots) with mean ± SD")
fig.tight_layout()
fig.savefig(OUT / "seed_spread.png", dpi=150)
print("done")
