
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

DATA_PATH = Path("data/processed/training_dataset.csv")

OUTPUT_DIR = Path("reports")

VALIDATION_START = pd.Timestamp("2019-01-01")
TEST_START = pd.Timestamp("2022-01-01")

RANDOM_STATE = 42


# ==================================================
# 2. FEATURE GROUP C
# ==================================================

FEATURE_COLUMNS = [
    # Current value and age
    "log_current_market_value",
    "current_value_age_days",
    "current_value_is_zero",
    "age_years",

    # Performance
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
    "has_performance_history",

    # Transfers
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
    "has_transfer_history",
]


# ==================================================
# 3. MODEL FACTORY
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
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


# ==================================================
# 4. LOAD DATA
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
    raise ValueError("Non-positive target values detected.")


# ==================================================
# 5. FEATURE TRANSFORMATIONS
# ==================================================

print("\nPreparing Experiment C features...")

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


# ==================================================
# 6. RELATIVE-CHANGE TARGET
# ==================================================

current_values = df[
    "current_market_value"
].to_numpy(dtype="float64")

future_values = df[
    "target_market_value"
].to_numpy(dtype="float64")

y = pd.Series(
    np.log1p(future_values)
    - np.log1p(current_values),
    index=df.index,
    name="log_value_change",
)


# ==================================================
# 7. CHRONOLOGICAL SPLIT
# ==================================================

print("\nCreating chronological split...")

prediction_dates = df["prediction_date"]
target_dates = df["target_date"]

train_mask = (
    (prediction_dates < VALIDATION_START)
    & (target_dates < VALIDATION_START)
)

validation_mask = (
    (prediction_dates >= VALIDATION_START)
    & (prediction_dates < TEST_START)
    & (target_dates < TEST_START)
)

X_train = X.loc[train_mask]
y_train = y.loc[train_mask]

X_validation = X.loc[validation_mask]

validation_df = df.loc[
    validation_mask
].copy()

print(f"Training examples: {len(X_train):,}")
print(f"Validation examples: {len(X_validation):,}")
print(f"Features: {len(FEATURE_COLUMNS)}")

if len(X_train) == 0 or len(X_validation) == 0:
    raise ValueError("Training or validation split is empty.")

assert (
    validation_df["target_date"] < TEST_START
).all()

assert (
    df.loc[train_mask, "target_date"] < VALIDATION_START
).all()

print("Temporal checks passed.")


# ==================================================
# 8. TRAIN EXPERIMENT C
# ==================================================

print("\nTraining Experiment C...")

model = create_model()

model.fit(
    X_train,
    y_train,
)

predicted_change = model.predict(
    X_validation
)

current = validation_df[
    "current_market_value"
].to_numpy(dtype="float64")

actual = validation_df[
    "target_market_value"
].to_numpy(dtype="float64")


# ==================================================
# 9. CALIBRATION FUNCTIONS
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


def calculate_metrics(predictions):

    return {
        "MAE": mean_absolute_error(
            actual,
            predictions,
        ),

        "RMSE": np.sqrt(
            mean_squared_error(
                actual,
                predictions,
            )
        ),

        "R2": r2_score(
            actual,
            predictions,
        ),

        "Median_AE": np.median(
            np.abs(actual - predictions)
        ),
    }


# ==================================================
# 10. TEST CALIBRATION FACTORS
# ==================================================

print("\nTesting calibration factors...")

alphas = np.round(
    np.arange(0, 1.501, 0.025),
    3,
)

results = []

for alpha in alphas:

    predictions = reconstruct_value(alpha)

    metrics = calculate_metrics(predictions)

    results.append({
        "alpha": alpha,
        **metrics,
    })

report = pd.DataFrame(results)

best_row = report.loc[
    report["MAE"].idxmin()
]

best_alpha = float(best_row["alpha"])

naive_predictions = reconstruct_value(0.0)

original_predictions = reconstruct_value(0.725)

naive_metrics = calculate_metrics(
    naive_predictions
)

original_metrics = calculate_metrics(
    original_predictions
)

best_metrics = calculate_metrics(
    reconstruct_value(best_alpha)
)


# ==================================================
# 11. PRINT RESULTS
# ==================================================

print("\n" + "=" * 65)
print("EXPERIMENT C - VALIDATION CALIBRATION")
print("=" * 65)

print(
    f"\nNaive baseline MAE: "
    f"€{naive_metrics['MAE']:,.2f}"
)

print(
    f"Experiment C at alpha 0.725 MAE: "
    f"€{original_metrics['MAE']:,.2f}"
)

print(
    f"Experiment C best MAE: "
    f"€{best_metrics['MAE']:,.2f}"
)

print("\n--- SELECTED CALIBRATION ---")

print(f"Best alpha: {best_alpha}")
print(f"MAE: €{best_metrics['MAE']:,.2f}")
print(f"RMSE: €{best_metrics['RMSE']:,.2f}")
print(f"R2: {best_metrics['R2']:.4f}")
print(
    f"Median AE: €{best_metrics['Median_AE']:,.2f}"
)

improvement = (
    (
        naive_metrics["MAE"]
        - best_metrics["MAE"]
    )
    / naive_metrics["MAE"] * 100
)

print(
    f"\nImprovement over naive: {improvement:.2f}%"
)

print("\n--- TOP 10 CALIBRATION FACTORS ---")

print(
    report.nsmallest(10, "MAE")
    .round(4)
    .to_string(index=False)
)


# ==================================================
# 12. VALIDATION RESULTS BY DATE
# ==================================================

print("\n--- PERFORMANCE BY PREDICTION DATE ---")

validation_predictions = validation_df[
    [
        "player_id",
        "prediction_date",
        "target_date",
        "current_market_value",
        "target_market_value",
    ]
].copy()

validation_predictions["naive_prediction"] = current

validation_predictions["calibrated_prediction"] = (
    reconstruct_value(best_alpha)
)

validation_predictions["predicted_log_change"] = (
    predicted_change
)

validation_predictions["calibration_alpha"] = (
    best_alpha
)

date_results = []

for date, group in validation_predictions.groupby(
    "prediction_date"
):

    date_actual = group["target_market_value"]

    date_naive = mean_absolute_error(
        date_actual,
        group["naive_prediction"],
    )

    date_model = mean_absolute_error(
        date_actual,
        group["calibrated_prediction"],
    )

    date_results.append({
        "prediction_date": date,
        "examples": len(group),
        "naive_MAE": date_naive,
        "model_MAE": date_model,
        "improvement_pct": (
            (date_naive - date_model)
            / date_naive * 100
            if date_naive > 0 else np.nan
        ),
    })

date_report = pd.DataFrame(date_results)

print(
    date_report.to_string(index=False)
)


# ==================================================
# 13. SAVE REPORTS
# ==================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

report.to_csv(
    OUTPUT_DIR / "experiment_c_calibration_metrics.csv",
    index=False,
)

validation_predictions.to_csv(
    OUTPUT_DIR / "experiment_c_validation_predictions.csv",
    index=False,
)

date_report.to_csv(
    OUTPUT_DIR / "experiment_c_validation_by_date.csv",
    index=False,
)


# ==================================================
# 14. FINAL SUMMARY
# ==================================================

print("\n" + "=" * 65)
print("EXPERIMENT C CALIBRATION COMPLETED")
print("=" * 65)

print(f"Selected alpha: {best_alpha}")

print(f"Number of features: {len(FEATURE_COLUMNS)}")

print("\nSaved files:")
print("reports/experiment_c_calibration_metrics.csv")
print("reports/experiment_c_validation_predictions.csv")
print("reports/experiment_c_validation_by_date.csv")
