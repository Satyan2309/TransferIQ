
import pandas as pd
import numpy as np

from pathlib import Path
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)


# ==================================================
# CONFIGURATION
# ==================================================

ALPHA = 0.725

RELATIVE_PATH = Path(
    "reports/relative_change_test_predictions.csv"
)

ABSOLUTE_PATH = Path(
    "reports/test_predictions.csv"
)

OUTPUT_PREDICTIONS = Path(
    "reports/calibrated_test_predictions.csv"
)

OUTPUT_METRICS = Path(
    "reports/calibrated_test_metrics.csv"
)

OUTPUT_DATE_REPORT = Path(
    "reports/calibrated_test_by_date.csv"
)

OUTPUT_TARGET_REPORT = Path(
    "reports/calibrated_test_by_target_band.csv"
)


# ==================================================
# 1. LOAD TEST PREDICTIONS
# ==================================================

print("Loading test prediction files...")

relative = pd.read_csv(
    RELATIVE_PATH,
    parse_dates=["prediction_date", "target_date"],
)

absolute = pd.read_csv(
    ABSOLUTE_PATH,
    parse_dates=["prediction_date", "target_date"],
)

keys = ["player_id", "prediction_date"]

if relative.duplicated(keys).any():
    raise ValueError("Duplicate relative-model test examples.")

if absolute.duplicated(keys).any():
    raise ValueError("Duplicate absolute-model test examples.")

absolute = absolute[
    keys + [
        "target_date",
        "target_market_value",
        "model_prediction",
    ]
].rename(
    columns={
        "model_prediction": "absolute_model_prediction",
        "target_date": "absolute_target_date",
        "target_market_value": "absolute_actual_value",
    }
)

df = relative.merge(
    absolute,
    on=keys,
    how="outer",
    validate="one_to_one",
    indicator=True,
)

if not (df["_merge"] == "both").all():
    raise ValueError(
        "The two test prediction files do not contain identical examples."
    )

if not df["target_date"].equals(df["absolute_target_date"]):
    raise ValueError("Target dates do not match.")

if not np.allclose(
    df["target_market_value"],
    df["absolute_actual_value"],
    equal_nan=True,
):
    raise ValueError("Actual target values do not match.")

df = df.drop(
    columns=[
        "_merge",
        "absolute_target_date",
        "absolute_actual_value",
    ]
)

print(f"Matched test examples: {len(df):,}")


# ==================================================
# 2. VERIFY VALIDATION-SELECTED CALIBRATION
# ==================================================

print(f"\nUsing fixed validation-selected alpha: {ALPHA}")

if not 0 <= ALPHA <= 1.5:
    raise ValueError("Unexpected calibration factor.")

current = df["current_market_value"].to_numpy(
    dtype="float64"
)

actual = df["target_market_value"].to_numpy(
    dtype="float64"
)

predicted_change = df["predicted_log_change"].to_numpy(
    dtype="float64"
)

if not np.isfinite(predicted_change).all():
    raise ValueError("Invalid predicted log changes.")

if (current < 0).any() or (actual <= 0).any():
    raise ValueError("Unexpected market values.")


# ==================================================
# 3. RECONSTRUCT CALIBRATED PREDICTIONS
# ==================================================

def reconstruct_value(alpha):

    predicted_log_value = (
        np.log1p(current)
        + alpha * predicted_change
    )

    predicted_log_value = np.maximum(
        predicted_log_value,
        0,
    )

    return np.expm1(predicted_log_value)


df["calibrated_prediction"] = reconstruct_value(ALPHA)

# Verify alpha=1 reproduces original relative predictions.
reconstructed_original = reconstruct_value(1.0)

if not np.allclose(
    reconstructed_original,
    df["model_prediction"].to_numpy(),
    rtol=1e-7,
    atol=0.01,
):
    raise ValueError(
        "Relative-model predictions do not match "
        "their saved log-change predictions."
    )

df["relative_model_prediction"] = df["model_prediction"]

df["naive_prediction"] = df["current_market_value"]


# ==================================================
# 4. METRIC FUNCTION
# ==================================================

def calculate_metrics(group):

    y_true = group["target_market_value"].to_numpy()

    predictions = {
        "naive": group["naive_prediction"].to_numpy(),
        "absolute": group["absolute_model_prediction"].to_numpy(),
        "relative": group["relative_model_prediction"].to_numpy(),
        "calibrated": group["calibrated_prediction"].to_numpy(),
    }

    results = {
        "examples": len(group),
    }

    for name, pred in predictions.items():

        results[f"{name}_MAE"] = mean_absolute_error(
            y_true,
            pred,
        )

        results[f"{name}_RMSE"] = np.sqrt(
            mean_squared_error(
                y_true,
                pred,
            )
        )

        results[f"{name}_R2"] = r2_score(
            y_true,
            pred,
        )

        results[f"{name}_Median_AE"] = np.median(
            np.abs(y_true - pred)
        )

    naive_mae = results["naive_MAE"]

    results["calibrated_MAE_improvement_pct"] = (
        (naive_mae - results["calibrated_MAE"])
        / naive_mae * 100
        if naive_mae > 0 else np.nan
    )

    results["calibrated_win_pct"] = (
        np.abs(
            y_true - predictions["calibrated"]
        )
        < np.abs(
            y_true - predictions["naive"]
        )
    ).mean() * 100

    return results


# ==================================================
# 5. OVERALL TEST RESULTS
# ==================================================

print("\n" + "=" * 75)
print("OVERALL TEST COMPARISON")
print("=" * 75)

overall = calculate_metrics(df)

overall_rows = []

for name, label in [
    ("naive", "Naive current value"),
    ("absolute", "Absolute-value ML"),
    ("relative", "Relative-change ML"),
    ("calibrated", "Calibrated relative-change ML"),
]:

    overall_rows.append({
        "model": label,
        "MAE": overall[f"{name}_MAE"],
        "RMSE": overall[f"{name}_RMSE"],
        "R2": overall[f"{name}_R2"],
        "Median_AE": overall[f"{name}_Median_AE"],
    })

overall_report = pd.DataFrame(overall_rows)

print(
    overall_report.round(2).to_string(index=False)
)

print(
    "\nCalibrated MAE improvement over naive:",
    f"{overall['calibrated_MAE_improvement_pct']:.2f}%"
)

print(
    "Calibrated model wins against naive:",
    f"{overall['calibrated_win_pct']:.2f}%"
)


# ==================================================
# 6. PERFORMANCE BY PREDICTION DATE
# ==================================================

print("\n" + "=" * 75)
print("TEST RESULTS BY PREDICTION DATE")
print("=" * 75)

date_rows = []

for date, group in df.groupby("prediction_date"):

    metrics = calculate_metrics(group)

    metrics["prediction_date"] = date

    date_rows.append(metrics)

date_report = pd.DataFrame(date_rows)

date_columns = [
    "prediction_date",
    "examples",
    "naive_MAE",
    "relative_MAE",
    "calibrated_MAE",
    "calibrated_MAE_improvement_pct",
    "calibrated_R2",
]

print(
    date_report[date_columns]
    .round(2)
    .to_string(index=False)
)


# ==================================================
# 7. PERFORMANCE BY TARGET VALUE
# ==================================================

print("\n" + "=" * 75)
print("TEST RESULTS BY TARGET VALUE")
print("=" * 75)

df["target_band"] = pd.cut(
    df["target_market_value"],
    bins=[
        -1,
        500_000,
        1_000_000,
        5_000_000,
        20_000_000,
        np.inf,
    ],
    labels=[
        "Below €500K",
        "€500K-€1M",
        "€1M-€5M",
        "€5M-€20M",
        "Above €20M",
    ],
)

target_rows = []

for band, group in df.groupby(
    "target_band",
    observed=True,
):

    metrics = calculate_metrics(group)

    metrics["target_band"] = str(band)

    target_rows.append(metrics)

target_report = pd.DataFrame(target_rows)

target_columns = [
    "target_band",
    "examples",
    "naive_MAE",
    "relative_MAE",
    "calibrated_MAE",
    "calibrated_MAE_improvement_pct",
    "calibrated_win_pct",
]

print(
    target_report[target_columns]
    .round(2)
    .to_string(index=False)
)


# ==================================================
# 8. SAVE CALIBRATED TEST PREDICTIONS
# ==================================================

df["calibrated_absolute_error"] = np.abs(
    df["target_market_value"]
    - df["calibrated_prediction"]
)

df["naive_absolute_error"] = np.abs(
    df["target_market_value"]
    - df["naive_prediction"]
)

OUTPUT_PREDICTIONS.parent.mkdir(
    parents=True,
    exist_ok=True,
)

df.to_csv(
    OUTPUT_PREDICTIONS,
    index=False,
)

pd.DataFrame(overall_rows).to_csv(
    OUTPUT_METRICS,
    index=False,
)

date_report.to_csv(
    OUTPUT_DATE_REPORT,
    index=False,
)

target_report.to_csv(
    OUTPUT_TARGET_REPORT,
    index=False,
)


# ==================================================
# 9. FINAL SUMMARY
# ==================================================

print("\n" + "=" * 75)
print("CALIBRATED TEST EVALUATION COMPLETED")
print("=" * 75)

print(f"Test examples: {len(df):,}")
print(f"Fixed alpha: {ALPHA}")

print(
    f"Naive MAE: €{overall['naive_MAE']:,.2f}"
)

print(
    f"Calibrated MAE: €{overall['calibrated_MAE']:,.2f}"
)

print(
    f"MAE improvement: "
    f"{overall['calibrated_MAE_improvement_pct']:.2f}%"
)

print("\nSaved reports:")
print(OUTPUT_PREDICTIONS)
print(OUTPUT_METRICS)
print(OUTPUT_DATE_REPORT)
print(OUTPUT_TARGET_REPORT)
