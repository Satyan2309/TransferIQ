
import pandas as pd
import numpy as np
from pathlib import Path
from sklearn.metrics import mean_absolute_error, mean_squared_error

INPUT_PATH = Path("reports/test_predictions.csv")

print("Loading test predictions...")

df = pd.read_csv(
    INPUT_PATH,
    parse_dates=["prediction_date", "target_date"],
)

# Calculate absolute errors independently.
df["model_error"] = (
    df["target_market_value"] - df["model_prediction"]
).abs()

df["naive_error"] = (
    df["target_market_value"] - df["naive_prediction"]
).abs()


def calculate_metrics(group):
    model_mae = mean_absolute_error(
        group["target_market_value"],
        group["model_prediction"],
    )

    naive_mae = mean_absolute_error(
        group["target_market_value"],
        group["naive_prediction"],
    )

    model_rmse = np.sqrt(
        mean_squared_error(
            group["target_market_value"],
            group["model_prediction"],
        )
    )

    naive_rmse = np.sqrt(
        mean_squared_error(
            group["target_market_value"],
            group["naive_prediction"],
        )
    )

    return pd.Series({
        "examples": len(group),
        "actual_median": group["target_market_value"].median(),
        "model_MAE": model_mae,
        "naive_MAE": naive_mae,
        "MAE_improvement_pct": (
            (naive_mae - model_mae) / naive_mae * 100
            if naive_mae > 0 else np.nan
        ),
        "model_RMSE": model_rmse,
        "naive_RMSE": naive_rmse,
    })


# --------------------------------------------------
# 1. OVERALL ERROR DISTRIBUTION
# --------------------------------------------------

print("\n--- OVERALL ERROR DISTRIBUTION ---")

print("Test examples:", len(df))

print(
    "Model performs better:",
    (df["model_error"] < df["naive_error"]).sum()
)

print(
    "Model performs worse:",
    (df["model_error"] > df["naive_error"]).sum()
)

print("\nModel absolute error percentiles:")
print(df["model_error"].quantile(
    [0.50, 0.75, 0.90, 0.95, 0.99]
))

print("\nNaive absolute error percentiles:")
print(df["naive_error"].quantile(
    [0.50, 0.75, 0.90, 0.95, 0.99]
))


# --------------------------------------------------
# 2. PERFORMANCE BY PREDICTION DATE
# --------------------------------------------------

print("\n--- PERFORMANCE BY PREDICTION DATE ---")

by_date = (
    df.groupby("prediction_date")
    .apply(calculate_metrics)
)

print(by_date.round(2).to_string())


# --------------------------------------------------
# 3. PERFORMANCE BY CURRENT MARKET VALUE
# --------------------------------------------------

print("\n--- PERFORMANCE BY CURRENT VALUE BAND ---")

bins = [
    -1,
    100_000,
    500_000,
    1_000_000,
    5_000_000,
    20_000_000,
    float("inf"),
]

labels = [
    "0 - 100K",
    "100K - 500K",
    "500K - 1M",
    "1M - 5M",
    "5M - 20M",
    "Above 20M",
]

df["current_value_band"] = pd.cut(
    df["current_market_value"],
    bins=bins,
    labels=labels,
)

by_value = (
    df.groupby("current_value_band", observed=True)
    .apply(calculate_metrics)
)

print(by_value.round(2).to_string())


# --------------------------------------------------
# 4. MODEL UNDERPREDICTION / OVERPREDICTION
# --------------------------------------------------

print("\n--- PREDICTION BIAS ---")

df["model_signed_error"] = (
    df["model_prediction"] - df["target_market_value"]
)

df["naive_signed_error"] = (
    df["naive_prediction"] - df["target_market_value"]
)

print(
    "Model average signed error:",
    round(df["model_signed_error"].mean(), 2)
)

print(
    "Naive average signed error:",
    round(df["naive_signed_error"].mean(), 2)
)

print(
    "Model underpredictions:",
    (df["model_prediction"] < df["target_market_value"]).sum()
)

print(
    "Model overpredictions:",
    (df["model_prediction"] > df["target_market_value"]).sum()
)


# --------------------------------------------------
# 5. LARGEST MODEL ERRORS
# --------------------------------------------------

print("\n--- 20 LARGEST MODEL ERRORS ---")

largest_errors = df.nlargest(
    20,
    "model_error",
)

columns = [
    "player_id",
    "prediction_date",
    "current_market_value",
    "target_market_value",
    "model_prediction",
    "naive_prediction",
    "model_error",
    "naive_error",
]

print(
    largest_errors[columns].to_string(index=False)
)


# --------------------------------------------------
# 6. SAVE DIAGNOSTIC REPORT
# --------------------------------------------------

OUTPUT_PATH = Path("reports/test_error_by_date.csv")

by_date.to_csv(OUTPUT_PATH)

print(f"\nSaved date-level report: {OUTPUT_PATH}")
print("\nError analysis completed.")
