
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
# CONFIGURATION
# ==================================================

DATA_PATH = Path(
    "data/processed/training_dataset.csv"
)

MODEL_PATH = Path(
    "models/transferiq_baseline.joblib"
)

METRICS_PATH = Path(
    "reports/baseline_metrics.csv"
)

PREDICTIONS_PATH = Path(
    "reports/test_predictions.csv"
)

VALIDATION_START = pd.Timestamp("2019-01-01")
TEST_START = pd.Timestamp("2022-01-01")


# ==================================================
# 1. FEATURE DEFINITIONS
# ==================================================

FEATURE_COLUMNS = [
    # Current valuation
    "log_current_market_value",
    "current_value_age_days",
    "current_value_is_zero",

    # Player age
    "age_years",

    # Previous performance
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

    # History availability indicators
    "has_performance_history",
    "has_transfer_history",
    "has_injury_history",
]


# ==================================================
# 2. LOAD DATA
# ==================================================

print("Loading training dataset...")

df = pd.read_csv(
    DATA_PATH,
    parse_dates=[
        "prediction_date",
        "target_date",
    ],
)

print(f"Total positive-target examples: {len(df):,}")

if (df["target_market_value"] <= 0).any():
    raise ValueError(
        "Regression dataset contains zero or negative targets."
    )


# ==================================================
# 3. CREATE LOG-TRANSFORMED FEATURES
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
    )

    # Monetary and count features should not be negative.
    values = values.clip(lower=0)

    df[destination] = np.log1p(values)


# Check that all requested features exist.
missing_features = [
    column
    for column in FEATURE_COLUMNS
    if column not in df.columns
]

if missing_features:
    raise ValueError(
        f"Missing model features: {missing_features}"
    )

# Convert features to numeric values.
X = df[FEATURE_COLUMNS].copy()

for column in FEATURE_COLUMNS:
    X[column] = pd.to_numeric(
        X[column],
        errors="coerce",
    )

# Replace infinite values with missing values.
X = X.replace(
    [np.inf, -np.inf],
    np.nan,
)

# Target transformation.
y = np.log1p(
    df["target_market_value"].astype("float64")
)


# ==================================================
# 4. CHRONOLOGICAL TRAIN / VALIDATION / TEST SPLIT
# ==================================================

print("\nCreating chronological data splits...")

prediction_dates = df["prediction_date"]
target_dates = df["target_date"]

# Training labels must have been observable before
# the validation period begins.
train_mask = (
    (prediction_dates < VALIDATION_START)
    & (target_dates < VALIDATION_START)
)

# Validation labels must be observable before
# the test period begins.
validation_mask = (
    (prediction_dates >= VALIDATION_START)
    & (prediction_dates < TEST_START)
    & (target_dates < TEST_START)
)

# Final holdout period.
test_mask = (
    prediction_dates >= TEST_START
)

X_train = X.loc[train_mask]
y_train = y.loc[train_mask]

X_validation = X.loc[validation_mask]
y_validation = y.loc[validation_mask]

X_test = X.loc[test_mask]
y_test = y.loc[test_mask]

validation_df = df.loc[validation_mask].copy()
test_df = df.loc[test_mask].copy()

print("\n--- SPLIT SUMMARY ---")

print(f"Training examples: {len(X_train):,}")
print(f"Validation examples: {len(X_validation):,}")
print(f"Testing examples: {len(X_test):,}")

print(
    "Purged training examples:",
    int(
        (
            (prediction_dates < VALIDATION_START)
            & (target_dates >= VALIDATION_START)
        ).sum()
    ),
)

print(
    "Purged validation examples:",
    int(
        (
            (prediction_dates >= VALIDATION_START)
            & (prediction_dates < TEST_START)
            & (target_dates >= TEST_START)
        ).sum()
    ),
)

if min(len(X_train), len(X_validation), len(X_test)) == 0:
    raise ValueError(
        "One or more chronological splits are empty."
    )

# Ensure that all training labels were known before
# the validation cutoff.
assert (
    df.loc[train_mask, "target_date"] < VALIDATION_START
).all()

# Ensure that all validation labels were known before
# the test cutoff.
assert (
    df.loc[validation_mask, "target_date"] < TEST_START
).all()

# Test must occur strictly after validation start.
assert (
    df.loc[test_mask, "prediction_date"] >= TEST_START
).all()

print("\nChronological split checks passed.")


# ==================================================
# 5. DEFINE BASELINE MODEL
# ==================================================

print("\nPreparing HistGradientBoostingRegressor...")

model = Pipeline(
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
# 6. EVALUATION FUNCTION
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

    print(f"MAE:        €{metrics['MAE_EUR']:,.2f}")
    print(f"RMSE:       €{metrics['RMSE_EUR']:,.2f}")
    print(f"R2:         {metrics['R2']:.4f}")
    print(
        f"Median AE:  €{metrics['Median_AE_EUR']:,.2f}"
    )


# ==================================================
# 7. VALIDATION EXPERIMENT
# ==================================================

print("\nTraining model on historical training examples...")

model.fit(
    X_train,
    y_train,
)

validation_predictions_log = model.predict(
    X_validation,
)

validation_predictions = np.maximum(
    np.expm1(validation_predictions_log),
    0,
)

validation_actual = validation_df[
    "target_market_value"
].to_numpy()

# Naive baseline: future value equals current value.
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
    "VALIDATION - NAIVE CURRENT VALUE BASELINE",
    validation_naive_metrics,
)

print_metrics(
    "VALIDATION - MACHINE LEARNING MODEL",
    validation_model_metrics,
)


# ==================================================
# 8. FINAL MODEL FIT ON TRAIN + VALIDATION
# ==================================================

print("\nRetraining final model on training + validation data...")

X_train_validation = pd.concat(
    [
        X_train,
        X_validation,
    ],
)

y_train_validation = pd.concat(
    [
        y_train,
        y_validation,
    ],
)

final_model = Pipeline(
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

final_model.fit(
    X_train_validation,
    y_train_validation,
)


# ==================================================
# 9. FINAL TEST EVALUATION
# ==================================================

print("\nEvaluating on untouched test period...")

test_predictions_log = final_model.predict(
    X_test,
)

test_predictions = np.maximum(
    np.expm1(test_predictions_log),
    0,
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
    "TEST - NAIVE CURRENT VALUE BASELINE",
    test_naive_metrics,
)

print_metrics(
    "TEST - MACHINE LEARNING MODEL",
    test_model_metrics,
)


# ==================================================
# 10. SAVE TEST PREDICTIONS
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

predictions_df["absolute_error"] = np.abs(
    predictions_df["target_market_value"]
    - predictions_df["model_prediction"]
)

predictions_df["naive_absolute_error"] = np.abs(
    predictions_df["target_market_value"]
    - predictions_df["naive_prediction"]
)


# ==================================================
# 11. SAVE METRICS AND MODEL
# ==================================================

MODEL_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

METRICS_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

metrics_df = pd.DataFrame(
    [
        {
            "split": "validation",
            "model": "naive_current_value",
            **validation_naive_metrics,
        },
        {
            "split": "validation",
            "model": "hist_gradient_boosting",
            **validation_model_metrics,
        },
        {
            "split": "test",
            "model": "naive_current_value",
            **test_naive_metrics,
        },
        {
            "split": "test",
            "model": "hist_gradient_boosting",
            **test_model_metrics,
        },
    ]
)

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
        "target_transform": "log1p",
        "model_name": "HistGradientBoostingRegressor",
        "validation_start": VALIDATION_START,
        "test_start": TEST_START,
    },
    MODEL_PATH,
)


# ==================================================
# 12. FINAL SUMMARY
# ==================================================

print("\n" + "=" * 65)
print("TRANSFERIQ - BASELINE MODEL TRAINING COMPLETE")
print("=" * 65)

print(f"Features used: {len(FEATURE_COLUMNS)}")

print(f"Training examples: {len(X_train):,}")
print(f"Validation examples: {len(X_validation):,}")
print(f"Testing examples: {len(X_test):,}")

print("\nTest MAE improvement over naive baseline:")

improvement = (
    (
        test_naive_metrics["MAE_EUR"]
        - test_model_metrics["MAE_EUR"]
    )
    / test_naive_metrics["MAE_EUR"]
) * 100

print(f"{improvement:.2f}%")

print("\nSaved files:")
print(MODEL_PATH)
print(METRICS_PATH)
print(PREDICTIONS_PATH)

print("\nTransferIQ baseline experiment finished.")
