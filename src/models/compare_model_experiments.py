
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

ABSOLUTE_PATH = Path("reports/test_predictions.csv")

RELATIVE_PATH = Path(
    "reports/relative_change_test_predictions.csv"
)

OUTPUT_DIR = Path("reports")


# ==================================================
# 1. LOAD BOTH MODEL PREDICTIONS
# ==================================================

print("Loading both model prediction files...")

absolute = pd.read_csv(
    ABSOLUTE_PATH,
    parse_dates=["prediction_date", "target_date"],
)

relative = pd.read_csv(
    RELATIVE_PATH,
    parse_dates=["prediction_date", "target_date"],
)

KEYS = ["player_id", "prediction_date"]

if absolute.duplicated(KEYS).any():
    raise ValueError(
        "Duplicate player-date examples in absolute predictions."
    )

if relative.duplicated(KEYS).any():
    raise ValueError(
        "Duplicate player-date examples in relative predictions."
    )


# ==================================================
# 2. SELECT AND RENAME COLUMNS
# ==================================================

absolute = absolute[
    KEYS + [
        "target_date",
        "current_market_value",
        "target_market_value",
        "naive_prediction",
        "model_prediction",
    ]
].rename(
    columns={
        "target_date": "target_date_absolute",
        "current_market_value": "current_value_absolute",
        "target_market_value": "actual_value_absolute",
        "naive_prediction": "naive_absolute",
        "model_prediction": "absolute_model_prediction",
    }
)

relative = relative[
    KEYS + [
        "target_date",
        "current_market_value",
        "target_market_value",
        "naive_prediction",
        "model_prediction",
    ]
].rename(
    columns={
        "target_date": "target_date_relative",
        "current_market_value": "current_value_relative",
        "target_market_value": "actual_value_relative",
        "naive_prediction": "naive_relative",
        "model_prediction": "relative_model_prediction",
    }
)


# ==================================================
# 3. MERGE AND VERIFY TEST EXAMPLES
# ==================================================

print("\nMatching test examples...")

df = absolute.merge(
    relative,
    on=KEYS,
    how="outer",
    validate="one_to_one",
    indicator=True,
)

if not (df["_merge"] == "both").all():
    unmatched = df["_merge"].value_counts()

    raise ValueError(
        f"Test examples do not match:\n{unmatched}"
    )

# Both models must use identical actual values,
# current values and target dates.

checks = {
    "target date": (
        df["target_date_absolute"],
        df["target_date_relative"],
    ),
    "current market value": (
        df["current_value_absolute"],
        df["current_value_relative"],
    ),
    "actual future value": (
        df["actual_value_absolute"],
        df["actual_value_relative"],
    ),
    "naive prediction": (
        df["naive_absolute"],
        df["naive_relative"],
    ),
}

for name, (left, right) in checks.items():

    if name == "target date":
        matches = left.equals(right)
    else:
        matches = np.allclose(
            left.to_numpy(dtype="float64"),
            right.to_numpy(dtype="float64"),
            equal_nan=True,
        )

    if not matches:
        raise ValueError(
            f"Mismatch between prediction files: {name}"
        )


# Create a clean unified dataframe.
df = df[
    KEYS + [
        "target_date_absolute",
        "current_value_absolute",
        "actual_value_absolute",
        "naive_absolute",
        "absolute_model_prediction",
        "relative_model_prediction",
    ]
].rename(
    columns={
        "target_date_absolute": "target_date",
        "current_value_absolute": "current_market_value",
        "actual_value_absolute": "target_market_value",
        "naive_absolute": "naive_prediction",
    }
)

print(f"Matched test examples: {len(df):,}")
print("Both prediction files use identical actual values.")


# ==================================================
# 4. METRIC FUNCTION
# ==================================================

def calculate_metrics(group):

    actual = group["target_market_value"].to_numpy()

    naive = group["naive_prediction"].to_numpy()

    absolute_pred = group[
        "absolute_model_prediction"
    ].to_numpy()

    relative_pred = group[
        "relative_model_prediction"
    ].to_numpy()

    def metrics(pred):

        return {
            "MAE": mean_absolute_error(actual, pred),

            "RMSE": np.sqrt(
                mean_squared_error(actual, pred)
            ),

            "R2": r2_score(actual, pred),

            "Median_AE": np.median(
                np.abs(actual - pred)
            ),
        }

    naive_metrics = metrics(naive)
    absolute_metrics = metrics(absolute_pred)
    relative_metrics = metrics(relative_pred)

    return {
        "examples": len(group),

        "naive_MAE": naive_metrics["MAE"],
        "absolute_MAE": absolute_metrics["MAE"],
        "relative_MAE": relative_metrics["MAE"],

        "relative_MAE_improvement_pct": (
            (
                naive_metrics["MAE"]
                - relative_metrics["MAE"]
            )
            / naive_metrics["MAE"] * 100
            if naive_metrics["MAE"] > 0
            else np.nan
        ),

        "naive_RMSE": naive_metrics["RMSE"],
        "absolute_RMSE": absolute_metrics["RMSE"],
        "relative_RMSE": relative_metrics["RMSE"],

        "naive_R2": naive_metrics["R2"],
        "absolute_R2": absolute_metrics["R2"],
        "relative_R2": relative_metrics["R2"],

        "naive_Median_AE": naive_metrics["Median_AE"],
        "absolute_Median_AE": absolute_metrics["Median_AE"],
        "relative_Median_AE": relative_metrics["Median_AE"],

        "absolute_model_win_pct": (
            (
                np.abs(actual - absolute_pred)
                < np.abs(actual - naive)
            ).mean() * 100
        ),

        "relative_model_win_pct": (
            (
                np.abs(actual - relative_pred)
                < np.abs(actual - naive)
            ).mean() * 100
        ),
    }


# ==================================================
# 5. OVERALL COMPARISON
# ==================================================

print("\n" + "=" * 75)
print("OVERALL MODEL COMPARISON")
print("=" * 75)

overall = calculate_metrics(df)

overall_report = pd.DataFrame([
    {
        "model": "Naive current value",
        "MAE": overall["naive_MAE"],
        "RMSE": overall["naive_RMSE"],
        "R2": overall["naive_R2"],
        "Median_AE": overall["naive_Median_AE"],
    },
    {
        "model": "Absolute-value ML",
        "MAE": overall["absolute_MAE"],
        "RMSE": overall["absolute_RMSE"],
        "R2": overall["absolute_R2"],
        "Median_AE": overall["absolute_Median_AE"],
    },
    {
        "model": "Relative-change ML",
        "MAE": overall["relative_MAE"],
        "RMSE": overall["relative_RMSE"],
        "R2": overall["relative_R2"],
        "Median_AE": overall["relative_Median_AE"],
    },
])

print(overall_report.round(2).to_string(index=False))

print(
    "\nRelative-model MAE improvement:",
    f"{overall['relative_MAE_improvement_pct']:.2f}%"
)

print(
    "Relative model wins against naive:",
    f"{overall['relative_model_win_pct']:.2f}%"
)


# ==================================================
# 6. PERFORMANCE BY PREDICTION DATE
# ==================================================

print("\n" + "=" * 75)
print("COMPARISON BY PREDICTION DATE")
print("=" * 75)

date_results = []

for date, group in df.groupby("prediction_date"):

    result = calculate_metrics(group)

    result["prediction_date"] = date

    date_results.append(result)

date_report = pd.DataFrame(date_results)

date_columns = [
    "prediction_date",
    "examples",
    "naive_MAE",
    "absolute_MAE",
    "relative_MAE",
    "relative_MAE_improvement_pct",
    "relative_R2",
]

print(
    date_report[date_columns]
    .round(2)
    .to_string(index=False)
)


# ==================================================
# 7. PERFORMANCE BY APPRECIATION MULTIPLE
# ==================================================

print("\n" + "=" * 75)
print("COMPARISON BY APPRECIATION")
print("=" * 75)

df["appreciation_multiple"] = (
    df["target_market_value"]
    / df["current_market_value"].replace(0, np.nan)
)

df["appreciation_band"] = pd.Series(
    "Current value is zero",
    index=df.index,
    dtype="string",
)

positive_current = df["current_market_value"] > 0

df.loc[
    positive_current,
    "appreciation_band"
] = pd.cut(
    df.loc[
        positive_current,
        "appreciation_multiple",
    ],
    bins=[
        -np.inf,
        0.5,
        0.8,
        1.25,
        2.0,
        np.inf,
    ],
    labels=[
        "Value fell >50%",
        "Value fell 20-50%",
        "Relatively stable",
        "Value increased 25-100%",
        "Value more than doubled",
    ],
).astype("string")

appreciation_results = []

for band, group in df.groupby(
    "appreciation_band",
    observed=True,
):

    result = calculate_metrics(group)

    result["appreciation_band"] = band

    appreciation_results.append(result)

appreciation_report = pd.DataFrame(
    appreciation_results
)

appreciation_columns = [
    "appreciation_band",
    "examples",
    "naive_MAE",
    "absolute_MAE",
    "relative_MAE",
    "relative_MAE_improvement_pct",
    "relative_model_win_pct",
]

print(
    appreciation_report[appreciation_columns]
    .round(2)
    .to_string(index=False)
)


# ==================================================
# 8. PERFORMANCE BY FUTURE MARKET VALUE
# ==================================================

print("\n" + "=" * 75)
print("COMPARISON BY TARGET VALUE")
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

target_results = []

for band, group in df.groupby(
    "target_band",
    observed=True,
):

    result = calculate_metrics(group)

    result["target_band"] = str(band)

    target_results.append(result)

target_report = pd.DataFrame(
    target_results
)

target_columns = [
    "target_band",
    "examples",
    "naive_MAE",
    "absolute_MAE",
    "relative_MAE",
    "relative_MAE_improvement_pct",
    "relative_model_win_pct",
]

print(
    target_report[target_columns]
    .round(2)
    .to_string(index=False)
)


# ==================================================
# 9. LARGEST RELATIVE-MODEL ERRORS
# ==================================================

df["relative_error"] = (
    df["target_market_value"]
    - df["relative_model_prediction"]
).abs()

df["absolute_error"] = (
    df["target_market_value"]
    - df["absolute_model_prediction"]
).abs()

print("\n" + "=" * 75)
print("15 LARGEST RELATIVE MODEL ERRORS")
print("=" * 75)

top_errors = df.nlargest(
    15,
    "relative_error",
)

print(
    top_errors[
        [
            "player_id",
            "prediction_date",
            "current_market_value",
            "target_market_value",
            "appreciation_multiple",
            "absolute_model_prediction",
            "relative_model_prediction",
            "relative_error",
        ]
    ].to_string(index=False)
)


# ==================================================
# 10. SAVE REPORTS
# ==================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

df.to_csv(
    OUTPUT_DIR / "model_comparison_predictions.csv",
    index=False,
)

overall_report.to_csv(
    OUTPUT_DIR / "model_comparison_overall.csv",
    index=False,
)

date_report.to_csv(
    OUTPUT_DIR / "model_comparison_by_date.csv",
    index=False,
)

appreciation_report.to_csv(
    OUTPUT_DIR / "model_comparison_by_appreciation.csv",
    index=False,
)

target_report.to_csv(
    OUTPUT_DIR / "model_comparison_by_target_band.csv",
    index=False,
)


# ==================================================
# 11. COMPLETION
# ==================================================

print("\n" + "=" * 75)
print("MODEL COMPARISON COMPLETED SUCCESSFULLY")
print("=" * 75)

print("Matched examples:", len(df))

print("\nSaved reports:")

print("reports/model_comparison_predictions.csv")
print("reports/model_comparison_overall.csv")
print("reports/model_comparison_by_date.csv")
print("reports/model_comparison_by_appreciation.csv")
print("reports/model_comparison_by_target_band.csv")
