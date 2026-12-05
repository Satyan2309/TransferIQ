
import pandas as pd
import numpy as np

from pathlib import Path
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)


# ==================================================
# 1. CONFIGURATION
# ==================================================

DATA_PATH = Path(
    "data/processed/training_dataset.csv"
)

OUTPUT_DIR = Path("reports")

ALPHA = 0.725
BACKTEST_START = pd.Timestamp("2022-01-01")


# ==================================================
# 2. FEATURES
# ==================================================

FEATURE_COLUMNS = [
    "log_current_market_value",
    "current_value_age_days",
    "current_value_is_zero",
    "age_years",

    "days_since_last_season_available",
    "last_season_appearances",
    "last_season_squad_selections",
    "last_season_competition_count",
    "last_season_team_count",
    "last_season_goals",
    "last_season_assists",
    "last_season_own_goals",
    "last_season_yellow_cards",
    "last_season_red_cards",
    "last_season_penalty_goals",
    "log_last_season_minutes_known_sum",
    "last_season_minutes_record_coverage",
    "last_season_minutes_complete",
    "last_season_goals_per_90",
    "last_season_assists_per_90",
    "last_season_goal_contributions_per_90",

    "cumulative_event_count",
    "cumulative_permanent_transfer_count",
    "cumulative_loan_count",
    "cumulative_loan_return_count",
    "cumulative_draft_count",
    "log_last_known_positive_transfer_fee",
    "log_last_known_positive_value_at_transfer",
    "days_since_last_transfer_event",
    "days_since_last_known_positive_fee",
    "days_since_last_known_positive_transfer_value",

    "previous_injury_count",
    "completed_injury_count",
    "log_completed_days_missed",
    "log_completed_games_missed",
    "active_known_injury_count",
    "log_active_injury_days_asof",
    "unknown_end_injury_count",
    "injuries_started_last_365d",
    "days_since_last_injury_start",

    "has_performance_history",
    "has_transfer_history",
    "has_injury_history",
]


# ==================================================
# 3. LOAD DATA
# ==================================================

print("Loading training dataset...")

df = pd.read_csv(
    DATA_PATH,
    parse_dates=[
        "prediction_date",
        "target_date",
    ],
)

print(f"Total examples: {len(df):,}")

if (df["target_market_value"] <= 0).any():
    raise ValueError("Non-positive target values found.")

if (
    df["target_date"] <= df["prediction_date"]
).any():
    raise ValueError("Invalid future target dates found.")


# ==================================================
# 4. FEATURE TRANSFORMATIONS
# ==================================================

print("\nPreparing features...")

log_sources = {
    "current_market_value": "log_current_market_value",
    "last_season_minutes_known_sum": (
        "log_last_season_minutes_known_sum"
    ),
    "last_known_positive_transfer_fee": (
        "log_last_known_positive_transfer_fee"
    ),
    "last_known_positive_value_at_transfer": (
        "log_last_known_positive_value_at_transfer"
    ),
    "completed_days_missed": "log_completed_days_missed",
    "completed_games_missed": "log_completed_games_missed",
    "active_injury_days_asof": "log_active_injury_days_asof",
}

for source, destination in log_sources.items():

    values = pd.to_numeric(
        df[source],
        errors="coerce",
    ).clip(lower=0)

    df[destination] = np.log1p(values)


missing_features = [
    column
    for column in FEATURE_COLUMNS
    if column not in df.columns
]

if missing_features:
    raise ValueError(
        f"Missing features: {missing_features}"
    )

X = df[FEATURE_COLUMNS].copy()

for column in FEATURE_COLUMNS:
    X[column] = pd.to_numeric(
        X[column],
        errors="coerce",
    )

X = X.replace(
    [np.inf, -np.inf],
    np.nan,
)

current_values = df["current_market_value"].to_numpy(
    dtype="float64"
)

future_values = df["target_market_value"].to_numpy(
    dtype="float64"
)

y = pd.Series(
    np.log1p(future_values)
    - np.log1p(current_values),
    index=df.index,
    name="log_value_change",
)


# ==================================================
# 5. MODEL FACTORY
# ==================================================

def create_model():

    return Pipeline(
        steps=[
            (
                "imputer",
                SimpleImputer(
                    strategy="median",
                    add_indicator=True,
                ),
            ),
            (
                "regressor",
                HistGradientBoostingRegressor(
                    max_iter=300,
                    learning_rate=0.05,
                    max_leaf_nodes=31,
                    min_samples_leaf=30,
                    l2_regularization=1.0,
                    early_stopping=False,
                    random_state=42,
                ),
            ),
        ]
    )


# ==================================================
# 6. RECONSTRUCT MARKET VALUE
# ==================================================

def reconstruct_value(current, predicted_change):

    predicted_log_value = (
        np.log1p(np.asarray(current, dtype="float64"))
        + ALPHA * np.asarray(
            predicted_change,
            dtype="float64",
        )
    )

    predicted_log_value = np.maximum(
        predicted_log_value,
        0,
    )

    return np.expm1(predicted_log_value)


# ==================================================
# 7. METRIC FUNCTION
# ==================================================

def calculate_metrics(actual, prediction):

    actual = np.asarray(actual, dtype="float64")
    prediction = np.asarray(prediction, dtype="float64")

    return {
        "MAE": mean_absolute_error(
            actual,
            prediction,
        ),
        "RMSE": np.sqrt(
            mean_squared_error(
                actual,
                prediction,
            )
        ),
        "R2": r2_score(
            actual,
            prediction,
        ),
        "Median_AE": np.median(
            np.abs(actual - prediction)
        ),
    }


# ==================================================
# 8. EXPANDING-WINDOW BACKTEST
# ==================================================

print("\nStarting expanding-window backtest...")

test_dates = sorted(
    df.loc[
        df["prediction_date"] >= BACKTEST_START,
        "prediction_date",
    ].unique()
)

print(f"Backtest cohorts: {len(test_dates)}")
print(f"Fixed calibration alpha: {ALPHA}")

all_predictions = []
fold_results = []

for fold_number, cutoff in enumerate(test_dates, start=1):

    cutoff = pd.Timestamp(cutoff)

    print("\n" + "-" * 65)
    print(f"FOLD {fold_number}/{len(test_dates)}")
    print(f"Prediction date: {cutoff.date()}")
    print("-" * 65)

    # Training labels must already have been available
    # strictly before the prediction date.
    train_mask = (
        (df["prediction_date"] < cutoff)
        & (df["target_date"] < cutoff)
    )

    # Predict only the current historical cohort.
    test_mask = (
        df["prediction_date"] == cutoff
    )

    train_indices = df.index[train_mask]
    test_indices = df.index[test_mask]

    X_train = X.loc[train_indices]
    y_train = y.loc[train_indices]

    X_test = X.loc[test_indices]

    train_target_dates = df.loc[
        train_indices,
        "target_date",
    ]

    test_df = df.loc[test_indices].copy()

    print(f"Available training examples: {len(X_train):,}")
    print(f"Prediction examples: {len(X_test):,}")

    if len(X_train) < 1000:
        raise ValueError(
            f"Insufficient training history for {cutoff.date()}."
        )

    if X_test.empty:
        raise ValueError(
            f"No prediction examples for {cutoff.date()}."
        )

    # Temporal leakage check
    if not (train_target_dates < cutoff).all():
        raise ValueError(
            "Training contains labels unavailable at prediction time."
        )

    # Fit a new model for this prediction date.
    model = create_model()

    model.fit(
        X_train,
        y_train,
    )

    predicted_change = model.predict(
        X_test,
    )

    calibrated_predictions = reconstruct_value(
        test_df["current_market_value"].to_numpy(),
        predicted_change,
    )

    actual = test_df[
        "target_market_value"
    ].to_numpy()

    naive = test_df[
        "current_market_value"
    ].to_numpy()

    model_metrics = calculate_metrics(
        actual,
        calibrated_predictions,
    )

    naive_metrics = calculate_metrics(
        actual,
        naive,
    )

    improvement = (
        (
            naive_metrics["MAE"]
            - model_metrics["MAE"]
        )
        / naive_metrics["MAE"] * 100
        if naive_metrics["MAE"] > 0
        else np.nan
    )

    print(
        f"Naive MAE: €{naive_metrics['MAE']:,.2f}"
    )

    print(
        f"Calibrated MAE: €{model_metrics['MAE']:,.2f}"
    )

    print(
        f"MAE improvement: {improvement:.2f}%"
    )

    # Save fold-level metrics.
    fold_results.append({
        "prediction_date": cutoff,
        "training_examples": len(X_train),
        "test_examples": len(X_test),
        "latest_training_target_date": train_target_dates.max(),
        "naive_MAE": naive_metrics["MAE"],
        "model_MAE": model_metrics["MAE"],
        "naive_RMSE": naive_metrics["RMSE"],
        "model_RMSE": model_metrics["RMSE"],
        "naive_R2": naive_metrics["R2"],
        "model_R2": model_metrics["R2"],
        "model_median_AE": model_metrics["Median_AE"],
        "MAE_improvement_pct": improvement,
    })

    # Save row-level predictions.
    fold_predictions = test_df[
        [
            "player_id",
            "prediction_date",
            "target_date",
            "current_market_value",
            "target_market_value",
        ]
    ].copy()

    fold_predictions["naive_prediction"] = naive

    fold_predictions["calibrated_prediction"] = (
        calibrated_predictions
    )

    fold_predictions["predicted_log_change"] = (
        predicted_change
    )

    fold_predictions["calibrated_absolute_error"] = (
        np.abs(actual - calibrated_predictions)
    )

    fold_predictions["naive_absolute_error"] = (
        np.abs(actual - naive)
    )

    fold_predictions["calibration_alpha"] = ALPHA

    fold_predictions["training_examples"] = len(X_train)

    all_predictions.append(fold_predictions)


# ==================================================
# 9. COMBINE BACKTEST RESULTS
# ==================================================

print("\nCombining all rolling predictions...")

predictions = pd.concat(
    all_predictions,
    ignore_index=True,
)

fold_report = pd.DataFrame(fold_results)

overall_model_metrics = calculate_metrics(
    predictions["target_market_value"],
    predictions["calibrated_prediction"],
)

overall_naive_metrics = calculate_metrics(
    predictions["target_market_value"],
    predictions["naive_prediction"],
)

overall_improvement = (
    (
        overall_naive_metrics["MAE"]
        - overall_model_metrics["MAE"]
    )
    / overall_naive_metrics["MAE"] * 100
)

overall_report = pd.DataFrame([
    {
        "model": "naive_current_value",
        **overall_naive_metrics,
    },
    {
        "model": "calibrated_relative_change",
        **overall_model_metrics,
    },
])

overall_report["MAE_improvement_vs_naive_pct"] = [
    0,
    overall_improvement,
]


# ==================================================
# 10. SAVE REPORTS
# ==================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

predictions.to_csv(
    OUTPUT_DIR / "rolling_backtest_predictions.csv",
    index=False,
)

fold_report.to_csv(
    OUTPUT_DIR / "rolling_backtest_by_date.csv",
    index=False,
)

overall_report.to_csv(
    OUTPUT_DIR / "rolling_backtest_summary.csv",
    index=False,
)


# ==================================================
# 11. FINAL SUMMARY
# ==================================================

print("\n" + "=" * 75)
print("TRANSFERIQ - ROLLING BACKTEST SUMMARY")
print("=" * 75)

print("\n--- BY PREDICTION DATE ---")

print(
    fold_report[
        [
            "prediction_date",
            "training_examples",
            "test_examples",
            "naive_MAE",
            "model_MAE",
            "MAE_improvement_pct",
        ]
    ].round(2).to_string(index=False)
)

print("\n--- OVERALL PERFORMANCE ---")

print(
    overall_report.round(4).to_string(index=False)
)

print(
    f"\nOverall MAE improvement: {overall_improvement:.2f}%"
)

print(
    "\nCalibrated model wins against naive:",
    (
        predictions["calibrated_absolute_error"]
        < predictions["naive_absolute_error"]
    ).mean() * 100,
    "%",
)

print("\nSaved reports:")
print("reports/rolling_backtest_predictions.csv")
print("reports/rolling_backtest_by_date.csv")
print("reports/rolling_backtest_summary.csv")

print("\nRolling backtest completed.")
