
import pandas as pd
import numpy as np

from pathlib import Path
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

# ==================================================
# 1. CONFIGURATION
# ==================================================

INPUT_PATH = Path(
    "reports/relative_change_validation_predictions.csv"
)

OUTPUT_DIR = Path("reports")

OUTPUT_METRICS = (
    OUTPUT_DIR / "relative_change_calibration_metrics.csv"
)

OUTPUT_PREDICTIONS = (
    OUTPUT_DIR / "relative_change_calibrated_validation.csv"
)

print("Loading validation predictions...")

df = pd.read_csv(
    INPUT_PATH,
    parse_dates=["prediction_date", "target_date"],
)

required = [
    "current_market_value",
    "target_market_value",
    "predicted_log_change",
]

missing = [
    column for column in required
    if column not in df.columns
]

if missing:
    raise ValueError(f"Missing columns: {missing}")

print(f"Validation examples: {len(df):,}")


# ==================================================
# 2. PREPARE VALUES
# ==================================================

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
    raise ValueError("Invalid predicted log changes detected.")

if (actual <= 0).any():
    raise ValueError("Non-positive future targets detected.")


# ==================================================
# 3. RECONSTRUCT MARKET VALUE
# ==================================================

def reconstruct_value(alpha):

    adjusted_change = alpha * predicted_change

    predicted_log_value = (
        np.log1p(current) + adjusted_change
    )

    predicted_log_value = np.maximum(
        predicted_log_value,
        0,
    )

    return np.expm1(predicted_log_value)


# ==================================================
# 4. EVALUATION
# ==================================================

def calculate_metrics(actual_values, predictions):

    return {
        "MAE": mean_absolute_error(
            actual_values,
            predictions,
        ),

        "RMSE": np.sqrt(
            mean_squared_error(
                actual_values,
                predictions,
            )
        ),

        "R2": r2_score(
            actual_values,
            predictions,
        ),

        "Median_AE": np.median(
            np.abs(actual_values - predictions)
        ),
    }


# ==================================================
# 5. TEST DIFFERENT CALIBRATION FACTORS
# ==================================================

print("\nTesting calibration factors...")

alphas = np.round(
    np.arange(0, 1.501, 0.025),
    3,
)

results = []

for alpha in alphas:

    predictions = reconstruct_value(alpha)

    metrics = calculate_metrics(
        actual,
        predictions,
    )

    results.append({
        "alpha": alpha,
        **metrics,
    })

report = pd.DataFrame(results)

# Select alpha with the lowest validation MAE.
best_row = report.loc[
    report["MAE"].idxmin()
]

best_alpha = float(best_row["alpha"])

# Find original model and naive baseline.
original = report.loc[
    np.isclose(report["alpha"], 1.0)
].iloc[0]

naive = report.loc[
    np.isclose(report["alpha"], 0.0)
].iloc[0]


# ==================================================
# 6. PRINT RESULTS
# ==================================================

print("\n--- BASELINE COMPARISON ---")

print(
    f"Naive baseline MAE: "
    f"€{naive['MAE']:,.2f}"
)

print(
    f"Original relative model MAE: "
    f"€{original['MAE']:,.2f}"
)

print(
    f"Best calibrated MAE: "
    f"€{best_row['MAE']:,.2f}"
)

print("\n--- OPTIMAL CALIBRATION ---")

print(f"Best alpha: {best_alpha}")

print(f"MAE: €{best_row['MAE']:,.2f}")
print(f"RMSE: €{best_row['RMSE']:,.2f}")
print(f"R2: {best_row['R2']:.4f}")
print(
    f"Median AE: €{best_row['Median_AE']:,.2f}"
)

improvement = (
    (naive["MAE"] - best_row["MAE"])
    / naive["MAE"]
) * 100

print(
    f"\nImprovement over naive baseline: "
    f"{improvement:.2f}%"
)

print("\n--- TOP 10 CALIBRATION FACTORS ---")

print(
    report.nsmallest(10, "MAE")
    .round(4)
    .to_string(index=False)
)


# ==================================================
# 7. SAVE CALIBRATED PREDICTIONS
# ==================================================

calibrated_predictions = reconstruct_value(
    best_alpha
)

output = df.copy()

output["naive_prediction"] = current

output["original_prediction"] = reconstruct_value(1.0)

output["calibrated_prediction"] = calibrated_predictions

output["calibrated_absolute_error"] = np.abs(
    actual - calibrated_predictions
)

output["original_absolute_error"] = np.abs(
    actual - output["original_prediction"]
)

output["calibration_alpha"] = best_alpha

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

report.to_csv(
    OUTPUT_METRICS,
    index=False,
)

output.to_csv(
    OUTPUT_PREDICTIONS,
    index=False,
)


# ==================================================
# 8. PERFORMANCE BY PREDICTION DATE
# ==================================================

print("\n--- CALIBRATED PERFORMANCE BY DATE ---")

date_results = []

for date, group in output.groupby("prediction_date"):

    actual_group = group["target_market_value"]

    naive_mae = mean_absolute_error(
        actual_group,
        group["naive_prediction"],
    )

    original_mae = mean_absolute_error(
        actual_group,
        group["original_prediction"],
    )

    calibrated_mae = mean_absolute_error(
        actual_group,
        group["calibrated_prediction"],
    )

    date_results.append({
        "prediction_date": date,
        "examples": len(group),
        "naive_MAE": naive_mae,
        "original_MAE": original_mae,
        "calibrated_MAE": calibrated_mae,
    })

date_report = pd.DataFrame(date_results)

print(
    date_report.to_string(index=False)
)

date_report.to_csv(
    OUTPUT_DIR / "calibration_by_date.csv",
    index=False,
)


# ==================================================
# 9. COMPLETION
# ==================================================

print("\n" + "=" * 65)
print("RELATIVE-CHANGE CALIBRATION COMPLETED")
print("=" * 65)

print(f"Selected alpha: {best_alpha}")

print("\nSaved files:")
print(OUTPUT_METRICS)
print(OUTPUT_PREDICTIONS)
print(OUTPUT_DIR / "calibration_by_date.csv")
