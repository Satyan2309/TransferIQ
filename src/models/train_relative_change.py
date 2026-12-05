
import pandas as pd
import numpy as np
import joblib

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

MODEL_PATH = Path(
    "models/transferiq_relative_change.joblib"
)

METRICS_PATH = Path(
    "reports/relative_change_metrics.csv"
)

PREDICTIONS_PATH = Path(
    "reports/relative_change_test_predictions.csv"
)

VALIDATION_START = pd.Timestamp("2019-01-01")
TEST_START = pd.Timestamp("2022-01-01")


# ==================================================
# 2. FEATURES
# ==================================================

FEATURE_COLUMNS = [
    # Current valuation
    "log_current_market_value",
    "current_value_age_days",
    "current_value_is_zero",

    # Age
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

    # Transfer history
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

    # Injury history
    "previous_injury_count",
    "completed_injury_count",
    "log_completed_days_missed",
    "log_completed_games_missed",
    "active_known_injury_count",
    "log_active_injury_days_asof",
    "unknown_end_injury_count",
    "injuries_started_last_365d",
    "days_since_last_injury_start",

    # History indicators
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

print(f"Examples: {len(df):,}")

if (df["target_market_value"] <= 0).any():
    raise ValueError("Non-positive targets found.")

if (df["current_market_value"] < 0).any():
    raise ValueError("Negative current market values found.")


# ==================================================
# 4. FEATURE PREPARATION
# ==================================================

print("\nPreparing numerical features...")

log_source_columns = {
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

for source, destination in log_source_columns.items():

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
        f"Missing feature columns: {missing_features}"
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
# 5. CREATE RELATIVE-CHANGE TARGET
# ==================================================

print("\nCreating relative-change target...")

current_value = df[
    "current_market_value"
].astype("float64")

future_value = df[
    "target_market_value"
].astype("float64")

current_log_value = np.log1p(current_value)
future_log_value = np.log1p(future_value)

# Predict change in log market value.
y_change = future_log_value - current_log_value

print("\n--- TARGET SUMMARY ---")
print(y_change.describe())

print(
    "\nAverage log change:",
    round(y_change.mean(), 4)
)

print(
    "Examples with increasing value:",
    int((y_change > 0).sum())
)

print(
    "Examples with decreasing value:",
    int((y_change < 0).sum())
)


# ==================================================
# 6. CHRONOLOGICAL SPLIT
# ==================================================

print("\nCreating chronological splits...")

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

test_mask = (
    prediction_dates >= TEST_START
)

X_train = X.loc[train_mask]
y_train = y_change.loc[train_mask]

X_validation = X.loc[validation_mask]
y_validation = y_change.loc[validation_mask]

X_test = X.loc[test_mask]
y_test = y_change.loc[test_mask]

validation_df = df.loc[validation_mask].copy()
test_df = df.loc[test_mask].copy()

print("\n--- SPLIT SUMMARY ---")

print(f"Training: {len(X_train):,}")
print(f"Validation: {len(X_validation):,}")
print(f"Testing: {len(X_test):,}")

if min(len(X_train), len(X_validation), len(X_test)) == 0:
    raise ValueError("One or more splits are empty.")

assert (
    df.loc[train_mask, "target_date"] < VALIDATION_START
).all()

assert (
    df.loc[validation_mask, "target_date"] < TEST_START
).all()

assert (
    df.loc[test_mask, "prediction_date"] >= TEST_START
).all()

print("Chronological split checks passed.")


# ==================================================
# 7. MODEL DEFINITION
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
# 8. RECONSTRUCT FUTURE MARKET VALUE
# ==================================================

def reconstruct_market_value(
    current_values,
    predicted_log_change,
):
    current_values = np.asarray(
        current_values,
        dtype="float64",
    )

    predicted_log_change = np.asarray(
        predicted_log_change,
        dtype="float64",
    )

    predicted_log_value = (
        np.log1p(current_values)
        + predicted_log_change
    )

    # Market value cannot be negative.
    predicted_log_value = np.maximum(
        predicted_log_value,
        0,
    )

    return np.expm1(predicted_log_value)


# ==================================================
# 9. EVALUATION
# ==================================================

def evaluate_model(actual, predicted):

    actual = np.asarray(actual)
    predicted = np.asarray(predicted)

    return {
        "MAE_EUR": mean_absolute_error(
            actual,
            predicted,
        ),

        "RMSE_EUR": np.sqrt(
            mean_squared_error(
                actual,
                predicted,
            )
        ),

        "R2": r2_score(
            actual,
            predicted,
        ),

        "Median_AE_EUR": np.median(
            np.abs(actual - predicted)
        ),
    }


def print_metrics(name, metrics):

    print(f"\n--- {name} ---")

    print(f"MAE:       €{metrics['MAE_EUR']:,.2f}")
    print(f"RMSE:      €{metrics['RMSE_EUR']:,.2f}")
    print(f"R2:        {metrics['R2']:.4f}")

    print(
        f"Median AE: €{metrics['Median_AE_EUR']:,.2f}"
    )


# ==================================================
# 10. VALIDATION TRAINING
# ==================================================

print("\nTraining relative-change model...")

model = create_model()

model.fit(
    X_train,
    y_train,
)

validation_change_predictions = model.predict(
    X_validation,
)

validation_predictions = reconstruct_market_value(
    validation_df["current_market_value"],
    validation_change_predictions,
)

validation_actual = validation_df[
    "target_market_value"
].to_numpy()

validation_naive = validation_df[
    "current_market_value"
].to_numpy()

validation_model_metrics = evaluate_model(
    validation_actual,
    validation_predictions,
)

validation_naive_metrics = evaluate_model(
    validation_actual,
    validation_naive,
)

print_metrics(
    "VALIDATION - NAIVE CURRENT VALUE",
    validation_naive_metrics,
)

print_metrics(
    "VALIDATION - RELATIVE-CHANGE MODEL",
    validation_model_metrics,
)


# ==================================================
# 11. FINAL TRAINING ON TRAIN + VALIDATION
# ==================================================

print("\nRetraining on training + validation...")

X_train_validation = pd.concat(
    [
        X_train,
        X_validation,
    ]
)

y_train_validation = pd.concat(
    [
        y_train,
        y_validation,
    ]
)

final_model = create_model()

final_model.fit(
    X_train_validation,
    y_train_validation,
)


# ==================================================
# 12. TEST EVALUATION
# ==================================================

print("\nEvaluating on untouched test data...")

test_change_predictions = final_model.predict(
    X_test,
)

test_predictions = reconstruct_market_value(
    test_df["current_market_value"],
    test_change_predictions,
)

test_actual = test_df[
    "target_market_value"
].to_numpy()

test_naive = test_df[
    "current_market_value"
].to_numpy()

test_model_metrics = evaluate_model(
    test_actual,
    test_predictions,
)

test_naive_metrics = evaluate_model(
    test_actual,
    test_naive,
)

print_metrics(
    "TEST - NAIVE CURRENT VALUE",
    test_naive_metrics,
)

print_metrics(
    "TEST - RELATIVE-CHANGE MODEL",
    test_model_metrics,
)


# ==================================================
# 13. TEST PREDICTIONS
# ==================================================

predictions_df = test_df[
    [
        "player_id",
        "prediction_date",
        "target_date",
        "current_market_value",
        "target_market_value",
    ]
].copy()

predictions_df["naive_prediction"] = test_naive

predictions_df["model_prediction"] = test_predictions

predictions_df["predicted_log_change"] = (
    test_change_predictions
)

predictions_df["actual_log_change"] = (
    np.log1p(test_actual)
    - np.log1p(test_df["current_market_value"].to_numpy())
)

predictions_df["absolute_error"] = np.abs(
    test_actual - test_predictions
)

predictions_df["naive_absolute_error"] = np.abs(
    test_actual - test_naive
)


# ==================================================
# 14. SAVE RESULTS
# ==================================================

MODEL_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

METRICS_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

metrics_df = pd.DataFrame([
    {
        "split": "validation",
        "model": "naive_current_value",
        **validation_naive_metrics,
    },
    {
        "split": "validation",
        "model": "relative_change",
        **validation_model_metrics,
    },
    {
        "split": "test",
        "model": "naive_current_value",
        **test_naive_metrics,
    },
    {
        "split": "test",
        "model": "relative_change",
        **test_model_metrics,
    },
])

metrics_df.to_csv(
    METRICS_PATH,
    index=False,
)

predictions_df.to_csv(
    PREDICTIONS_PATH,
    index=False,
)

joblib.dump(
    {
        "pipeline": final_model,
        "feature_columns": FEATURE_COLUMNS,
        "target_transform": (
            "log1p(target_market_value) "
            "- log1p(current_market_value)"
        ),
        "reconstruction": (
            "expm1(log1p(current_market_value) "
            "+ predicted_log_change)"
        ),
        "model_name": "HistGradientBoostingRegressor",
        "validation_start": VALIDATION_START,
        "test_start": TEST_START,
    },
    MODEL_PATH,
)


# ==================================================
# 15. FINAL SUMMARY
# ==================================================

improvement = (
    (
        test_naive_metrics["MAE_EUR"]
        - test_model_metrics["MAE_EUR"]
    )
    / test_naive_metrics["MAE_EUR"]
) * 100

print("\n" + "=" * 65)
print("TRANSFERIQ - RELATIVE-CHANGE EXPERIMENT COMPLETE")
print("=" * 65)

print(f"Features: {len(FEATURE_COLUMNS)}")
print(f"Training examples: {len(X_train):,}")
print(f"Validation examples: {len(X_validation):,}")
print(f"Testing examples: {len(X_test):,}")

print("\nTest MAE improvement over naive baseline:")
print(f"{improvement:.2f}%")

print("\nSaved files:")
print(MODEL_PATH)
print(METRICS_PATH)
print(PREDICTIONS_PATH)

print("\nExperiment finished.")
