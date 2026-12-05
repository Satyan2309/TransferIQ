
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

ALPHA = 0.700
BACKTEST_START = pd.Timestamp("2022-01-01")

RANDOM_STATE = 42


# ==================================================
# 2. FEATURE GROUPS
# ==================================================

# Experiment A: current value and age only.
BASE_FEATURES = [
    "log_current_market_value",
    "current_value_age_days",
    "current_value_is_zero",
    "age_years",
]


# Experiment B: add previous-season performance.
PERFORMANCE_FEATURES = [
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
]


# Experiment C: add historical transfer information.
TRANSFER_FEATURES = [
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


# Experiment D: add completed injury history only.
# Deliberately exclude:
# active_known_injury_count
# active_injury_days_asof
# unknown_end_injury_count
#
# These depend on eventual injury end-date information.
INJURY_FEATURES = [
    "completed_injury_count",
    "log_completed_days_missed",
    "log_completed_games_missed",
]


EXPERIMENTS = {
    "A_current_value_age": BASE_FEATURES,

    "B_plus_performance": (
        BASE_FEATURES
        + PERFORMANCE_FEATURES
    ),

    "C_plus_transfers": (
        BASE_FEATURES
        + PERFORMANCE_FEATURES
        + TRANSFER_FEATURES
    ),

    "D_plus_completed_injuries": (
        BASE_FEATURES
        + PERFORMANCE_FEATURES
        + TRANSFER_FEATURES
        + INJURY_FEATURES
    ),
}


# ==================================================
# 3. LOG FEATURE TRANSFORMATIONS
# ==================================================

LOG_SOURCE_COLUMNS = {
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

    "completed_days_missed": (
        "log_completed_days_missed"
    ),

    "completed_games_missed": (
        "log_completed_games_missed"
    ),
}


# ==================================================
# 4. MODEL FACTORY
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
# 5. METRICS
# ==================================================

def calculate_metrics(actual, predictions):
    actual = np.asarray(actual, dtype="float64")
    predictions = np.asarray(predictions, dtype="float64")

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
# 6. MARKET VALUE RECONSTRUCTION
# ==================================================

def reconstruct_market_value(current_values, predicted_change):
    current_values = np.asarray(
        current_values,
        dtype="float64",
    )

    predicted_change = np.asarray(
        predicted_change,
        dtype="float64",
    )

    predicted_log_value = (
        np.log1p(current_values)
        + ALPHA * predicted_change
    )

    # Market value cannot be negative.
    predicted_log_value = np.maximum(
        predicted_log_value,
        0,
    )

    return np.expm1(predicted_log_value)


# ==================================================
# 7. LOAD DATA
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

if (
    df["target_date"] <= df["prediction_date"]
).any():
    raise ValueError("Invalid target dates detected.")

if (
    df["current_value_date"] > df["prediction_date"]
).any():
    raise ValueError("Current valuation leakage detected.")


# ==================================================
# 8. CREATE TRANSFORMED FEATURES
# ==================================================

print("\nCreating transformed features...")

for source, destination in LOG_SOURCE_COLUMNS.items():

    values = pd.to_numeric(
        df[source],
        errors="coerce",
    )

    values = values.clip(lower=0)

    df[destination] = np.log1p(values)


# ==================================================
# 9. PREPARE FEATURE MATRIX
# ==================================================

all_features = list(dict.fromkeys(
    feature
    for feature_list in EXPERIMENTS.values()
    for feature in feature_list
))

missing_features = [
    feature
    for feature in all_features
    if feature not in df.columns
]

if missing_features:
    raise ValueError(
        f"Missing feature columns: {missing_features}"
    )

X = df[all_features].copy()

for column in all_features:
    X[column] = pd.to_numeric(
        X[column],
        errors="coerce",
    )

X = X.replace(
    [np.inf, -np.inf],
    np.nan,
)


# ==================================================
# 10. CREATE RELATIVE-CHANGE TARGET
# ==================================================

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
# 11. DEFINE ROLLING COHORTS
# ==================================================

print("\nPreparing rolling backtest cohorts...")

test_dates = sorted(
    df.loc[
        df["prediction_date"] >= BACKTEST_START,
        "prediction_date",
    ].unique()
)

print(f"Number of prediction cohorts: {len(test_dates)}")
print(f"Fixed calibration alpha: {ALPHA}")

print("\nFeature counts:")

for name, features in EXPERIMENTS.items():
    print(f"{name}: {len(features)}")


# ==================================================
# 12. RUN FEATURE ABLATION
# ==================================================

all_predictions = []
fold_metrics = []

total_runs = len(test_dates) * len(EXPERIMENTS)
completed_runs = 0

for fold_number, cutoff in enumerate(test_dates, start=1):

    cutoff = pd.Timestamp(cutoff)

    print("\n" + "=" * 75)
    print(f"COHORT {fold_number}/{len(test_dates)}")
    print(f"Prediction date: {cutoff.date()}")
    print("=" * 75)

    # All training targets must be available strictly
    # before the prediction date.
    train_mask = (
        (df["prediction_date"] < cutoff)
        & (df["target_date"] < cutoff)
    )

    test_mask = (
        df["prediction_date"] == cutoff
    )

    train_indices = df.index[train_mask]
    test_indices = df.index[test_mask]

    train_target_dates = df.loc[
        train_indices,
        "target_date",
    ]

    cohort_df = df.loc[
        test_indices
    ].copy()

    if len(train_indices) < 1000:
        raise ValueError(
            f"Insufficient training data for {cutoff.date()}."
        )

    if cohort_df.empty:
        raise ValueError(
            f"No test examples for {cutoff.date()}."
        )

    if not (train_target_dates < cutoff).all():
        raise ValueError(
            "Future training labels detected."
        )

    X_train_all = X.loc[train_indices]

    y_train = y.loc[train_indices]

    cohort_current = cohort_df[
        "current_market_value"
    ].to_numpy(dtype="float64")

    cohort_actual = cohort_df[
        "target_market_value"
    ].to_numpy(dtype="float64")

    naive_predictions = cohort_current

    print(
        f"Training examples: {len(train_indices):,} | "
        f"Test examples: {len(test_indices):,}"
    )

    # Save common cohort information.
    cohort_predictions = cohort_df[
        [
            "player_id",
            "prediction_date",
            "target_date",
            "current_market_value",
            "target_market_value",
        ]
    ].copy()

    cohort_predictions["naive_prediction"] = (
        naive_predictions
    )

    # --------------------------------------------------
    # RUN EACH FEATURE EXPERIMENT
    # --------------------------------------------------

    for experiment_name, feature_columns in EXPERIMENTS.items():

        completed_runs += 1

        print(
            f"\n[{completed_runs}/{total_runs}] "
            f"Training {experiment_name}..."
        )

        X_train = X_train_all[
            feature_columns
        ]

        X_test = X.loc[
            test_indices,
            feature_columns,
        ]

        model = create_model()

        model.fit(
            X_train,
            y_train,
        )

        predicted_change = model.predict(
            X_test,
        )

        predictions = reconstruct_market_value(
            cohort_current,
            predicted_change,
        )

        metrics = calculate_metrics(
            cohort_actual,
            predictions,
        )

        naive_metrics = calculate_metrics(
            cohort_actual,
            naive_predictions,
        )

        improvement = (
            (
                naive_metrics["MAE"]
                - metrics["MAE"]
            )
            / naive_metrics["MAE"] * 100
            if naive_metrics["MAE"] > 0
            else np.nan
        )

        print(f"MAE: €{metrics['MAE']:,.2f}")
        print(f"Naive MAE: €{naive_metrics['MAE']:,.2f}")
        print(f"Improvement: {improvement:.2f}%")

        fold_metrics.append({
            "prediction_date": cutoff,
            "experiment": experiment_name,
            "feature_count": len(feature_columns),
            "training_examples": len(train_indices),
            "test_examples": len(test_indices),
            "naive_MAE": naive_metrics["MAE"],
            "model_MAE": metrics["MAE"],
            "naive_RMSE": naive_metrics["RMSE"],
            "model_RMSE": metrics["RMSE"],
            "model_R2": metrics["R2"],
            "model_Median_AE": metrics["Median_AE"],
            "MAE_improvement_pct": improvement,
        })

        cohort_predictions[
            f"{experiment_name}_prediction"
        ] = predictions

        cohort_predictions[
            f"{experiment_name}_absolute_error"
        ] = np.abs(
            cohort_actual - predictions
        )

    all_predictions.append(
        cohort_predictions.reset_index(drop=True)
    )


# ==================================================
# 13. COMBINE PREDICTIONS
# ==================================================

print("\nCombining ablation predictions...")

predictions_df = pd.concat(
    all_predictions,
    ignore_index=True,
)

fold_report = pd.DataFrame(
    fold_metrics
)


# ==================================================
# 14. OVERALL EXPERIMENT COMPARISON
# ==================================================

print("\n" + "=" * 85)
print("OVERALL FEATURE ABLATION RESULTS")
print("=" * 85)

actual = predictions_df[
    "target_market_value"
].to_numpy()

naive = predictions_df[
    "naive_prediction"
].to_numpy()

naive_metrics = calculate_metrics(
    actual,
    naive,
)

overall_rows = []

for experiment_name, feature_columns in EXPERIMENTS.items():

    prediction_column = (
        f"{experiment_name}_prediction"
    )

    predictions = predictions_df[
        prediction_column
    ].to_numpy()

    metrics = calculate_metrics(
        actual,
        predictions,
    )

    improvement = (
        (
            naive_metrics["MAE"]
            - metrics["MAE"]
        )
        / naive_metrics["MAE"] * 100
    )

    win_percentage = (
        np.abs(actual - predictions)
        < np.abs(actual - naive)
    ).mean() * 100

    overall_rows.append({
        "experiment": experiment_name,
        "feature_count": len(feature_columns),
        "examples": len(predictions),
        "MAE": metrics["MAE"],
        "RMSE": metrics["RMSE"],
        "R2": metrics["R2"],
        "Median_AE": metrics["Median_AE"],
        "MAE_improvement_vs_naive_pct": improvement,
        "win_percentage_vs_naive": win_percentage,
    })

overall_report = pd.DataFrame(
    overall_rows
)


# ==================================================
# 15. INCREMENTAL FEATURE GROUP IMPROVEMENT
# ==================================================

print("\n--- INCREMENTAL MAE IMPROVEMENT ---")

overall_report["improvement_vs_previous_experiment_pct"] = np.nan

for index in range(1, len(overall_report)):

    previous_mae = overall_report.loc[
        index - 1,
        "MAE",
    ]

    current_mae = overall_report.loc[
        index,
        "MAE",
    ]

    improvement = (
        (previous_mae - current_mae)
        / previous_mae * 100
    )

    overall_report.loc[
        index,
        "improvement_vs_previous_experiment_pct",
    ] = improvement


print(
    overall_report.round(4).to_string(index=False)
)


# ==================================================
# 16. COHORT-LEVEL FEATURE ABLATION
# ==================================================

print("\n" + "=" * 85)
print("FEATURE ABLATION BY PREDICTION COHORT")
print("=" * 85)

cohort_report = fold_report.pivot(
    index="prediction_date",
    columns="experiment",
    values="MAE_improvement_pct",
)

cohort_report = cohort_report.reset_index()

print(
    cohort_report.to_string(index=False)
)


# ==================================================
# 17. SAVE OUTPUTS
# ==================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

predictions_df.to_csv(
    OUTPUT_DIR / "feature_ablation_predictions.csv",
    index=False,
)

fold_report.to_csv(
    OUTPUT_DIR / "feature_ablation_by_cohort.csv",
    index=False,
)

overall_report.to_csv(
    OUTPUT_DIR / "feature_ablation_summary.csv",
    index=False,
)

cohort_report.to_csv(
    OUTPUT_DIR / "feature_ablation_improvement_by_cohort.csv",
    index=False,
)


# ==================================================
# 18. FINAL SUMMARY
# ==================================================

print("\n" + "=" * 85)
print("TRANSFERIQ FEATURE ABLATION COMPLETED")
print("=" * 85)

best_experiment = overall_report.loc[
    overall_report["MAE"].idxmin()
]

print(
    f"\nBest experiment: {best_experiment['experiment']}"
)

print(
    f"Best MAE: €{best_experiment['MAE']:,.2f}"
)

print(
    "Improvement over naive baseline: "
    f"{best_experiment['MAE_improvement_vs_naive_pct']:.2f}%"
)

print("\nSaved files:")

print("reports/feature_ablation_predictions.csv")
print("reports/feature_ablation_by_cohort.csv")
print("reports/feature_ablation_summary.csv")
print("reports/feature_ablation_improvement_by_cohort.csv")

print("\nFeature ablation experiment finished.")
