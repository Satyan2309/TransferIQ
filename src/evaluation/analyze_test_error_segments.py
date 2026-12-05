
import pandas as pd
import numpy as np
from pathlib import Path
from sklearn.metrics import mean_absolute_error, mean_squared_error

INPUT_PATH = Path("reports/test_predictions.csv")

print("Loading predictions...")

df = pd.read_csv(
    INPUT_PATH,
    parse_dates=["prediction_date", "target_date"],
)

# --------------------------------------------------
# 1. ERROR CALCULATIONS
# --------------------------------------------------

actual = df["target_market_value"]
model = df["model_prediction"]
naive = df["naive_prediction"]

df["model_error"] = (actual - model).abs()
df["naive_error"] = (actual - naive).abs()

df["model_squared_error"] = (actual - model) ** 2
df["naive_squared_error"] = (actual - naive) ** 2

df["appreciation_multiple"] = (
    actual / df["current_market_value"].replace(0, np.nan)
)

df["model_better"] = df["model_error"] < df["naive_error"]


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

    return {
        "examples": len(group),
        "model_MAE": model_mae,
        "naive_MAE": naive_mae,
        "MAE_improvement_pct": (
            (naive_mae - model_mae) / naive_mae * 100
            if naive_mae > 0 else np.nan
        ),
        "model_RMSE": model_rmse,
        "naive_RMSE": naive_rmse,
        "median_model_error": group["model_error"].median(),
        "model_better_pct": group["model_better"].mean() * 100,
        "target_median": group["target_market_value"].median(),
        "target_p95": group["target_market_value"].quantile(0.95),
    }


# --------------------------------------------------
# 2. ERROR BY PREDICTION DATE
# --------------------------------------------------

print("\n--- PERFORMANCE BY PREDICTION DATE ---")

date_results = []

for date, group in df.groupby("prediction_date"):
    result = calculate_metrics(group)
    result["prediction_date"] = date
    result["model_squared_error_share_pct"] = (
        group["model_squared_error"].sum()
        / df["model_squared_error"].sum()
        * 100
    )

    date_results.append(result)

date_report = pd.DataFrame(date_results)

print(
    date_report.round(2).to_string(index=False)
)

# --------------------------------------------------
# 3. ERROR BY APPRECIATION MULTIPLE
# --------------------------------------------------

print("\n--- PERFORMANCE BY APPRECIATION MULTIPLE ---")

df["appreciation_band"] = pd.cut(
    df["appreciation_multiple"],
    bins=[
        -np.inf,
        0.5,
        0.8,
        1.25,
        2.0,
        np.inf,
    ],
    labels=[
        "Value fell by more than 50%",
        "Value fell by 20-50%",
        "Relatively stable",
        "Value increased 25-100%",
        "Value more than doubled",
    ],
)

appreciation_results = []

for band, group in df.groupby(
    "appreciation_band",
    observed=True,
):
    result = calculate_metrics(group)
    result["appreciation_band"] = str(band)
    appreciation_results.append(result)

appreciation_report = pd.DataFrame(
    appreciation_results
)

print(
    appreciation_report.round(2).to_string(index=False)
)

# --------------------------------------------------
# 4. PERFORMANCE ON EXPENSIVE PLAYERS
# --------------------------------------------------

print("\n--- PERFORMANCE ON HIGH-VALUE TARGETS ---")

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

target_results = []

for band, group in df.groupby(
    "target_band",
    observed=True,
):
    result = calculate_metrics(group)
    result["target_band"] = str(band)
    target_results.append(result)

target_report = pd.DataFrame(target_results)

print(
    target_report.round(2).to_string(index=False)
)

# --------------------------------------------------
# 5. LARGEST ERRORS AND BASELINE COMPARISON
# --------------------------------------------------

print("\n--- TOP 15 MODEL ERRORS ---")

df["model_signed_error"] = model - actual

top_errors = df.nlargest(
    15,
    "model_error",
)

print(
    top_errors[
        [
            "player_id",
            "prediction_date",
            "current_market_value",
            "target_market_value",
            "appreciation_multiple",
            "model_prediction",
            "naive_prediction",
            "model_error",
            "naive_error",
        ]
    ].to_string(index=False)
)

# --------------------------------------------------
# 6. SAVE REPORTS
# --------------------------------------------------

Path("reports").mkdir(
    parents=True,
    exist_ok=True,
)

date_report.to_csv(
    "reports/test_error_by_date_detailed.csv",
    index=False,
)

appreciation_report.to_csv(
    "reports/test_error_by_appreciation.csv",
    index=False,
)

target_report.to_csv(
    "reports/test_error_by_target_band.csv",
    index=False,
)

print("\nReports saved successfully.")
