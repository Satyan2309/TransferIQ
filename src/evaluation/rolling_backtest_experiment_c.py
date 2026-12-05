
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)


# ============================================================
# CONFIGURATION
# ============================================================

DATA_PATH = Path("data/processed/training_dataset.csv")
OUTPUT_DIR = Path("reports")

ALPHA = 0.700
BACKTEST_START = pd.Timestamp("2022-01-01")

RANDOM_STATE = 42


# ============================================================
# EXPERIMENT C FEATURE SET (33 FEATURES)
# Keep this order aligned with the final Experiment C model.
# ============================================================

FEATURE_COLUMNS = [
    # Current valuation and player profile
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
    "has_transfer_history",
]


# Raw columns used to create the four log-transformed features.
LOG_SOURCES = {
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


# ============================================================
# MODEL
# Same estimator configuration as final Experiment C.
# ============================================================

def build_model():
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
                "model",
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


# ============================================================
# FEATURE PREPARATION
# ============================================================

def prepare_features(df):
    df = df.copy()

    for source_column, feature_column in LOG_SOURCES.items():
        if feature_column not in df.columns:
            if source_column not in df.columns:
                raise ValueError(
                    f"Missing both source and log feature columns: "
                    f"{source_column}, {feature_column}"
                )

            values = pd.to_numeric(
                df[source_column],
                errors="coerce",
            )

            df[feature_column] = np.log1p(
                values.clip(lower=0)
            )

    missing_features = [
        column
        for column in FEATURE_COLUMNS
        if column not in df.columns
    ]

    if missing_features:
        raise ValueError(
            "Missing Experiment C features:\n"
            + "\n".join(missing_features)
        )

    return df


# ============================================================
# TARGET
# Predict relative market-value change in log space.
# ============================================================

def create_target(df):
    current_value = pd.to_numeric(
        df["current_market_value"],
        errors="coerce",
    )

    target_value = pd.to_numeric(
        df["target_market_value"],
        errors="coerce",
    )

    return (
        np.log1p(target_value.clip(lower=0))
        - np.log1p(current_value.clip(lower=0))
    )


# ============================================================
# VALUE RECONSTRUCTION
# Same alpha calibration and zero-floor rule as Experiment C.
# ============================================================

def reconstruct_value(current_values, predicted_log_change):
    current_values = np.asarray(
        current_values,
        dtype=np.float64,
    )

    predicted_log_change = np.asarray(
        predicted_log_change,
        dtype=np.float64,
    )

    predicted_log_value = (
        np.log1p(current_values)
        + ALPHA * predicted_log_change
    )

    predicted_log_value = np.maximum(
        predicted_log_value,
        0,
    )

    return np.expm1(predicted_log_value)


# ============================================================
# METRICS
# ============================================================

def calculate_metrics(actual, predicted):
    actual = np.asarray(actual, dtype=np.float64)
    predicted = np.asarray(predicted, dtype=np.float64)

    return {
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": np.sqrt(
            mean_squared_error(actual, predicted)
        ),
        "R2": r2_score(actual, predicted),
        "Median_AE": np.median(
            np.abs(actual - predicted)
        ),
    }


# ============================================================
# MAIN ROLLING BACKTEST
# ============================================================

def main():
    print("=" * 65)
    print("EXPERIMENT C - EXPANDING WINDOW ROLLING BACKTEST")
    print("=" * 65)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # --------------------------------------------------------
    # Load data
    # --------------------------------------------------------

    print("\nLoading training dataset...")

    df = pd.read_csv(
        DATA_PATH,
        parse_dates=[
            "prediction_date",
            "target_date",
            "current_value_date",
        ],
    )

    print(f"Total examples: {len(df):,}")

    required_columns = [
        "prediction_date",
        "target_date",
        "current_market_value",
        "target_market_value",
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing required dataset columns:\n"
            + "\n".join(missing_columns)
        )

    # --------------------------------------------------------
    # Prepare features and target
    # --------------------------------------------------------

    print("\nPreparing Experiment C features...")

    df = prepare_features(df)

    df["current_market_value"] = pd.to_numeric(
        df["current_market_value"],
        errors="coerce",
    )

    df["target_market_value"] = pd.to_numeric(
        df["target_market_value"],
        errors="coerce",
    )

    df["target_log_change"] = create_target(df)

    # Rows must have valid dates and valid target/current values.
    valid_rows = (
        df["prediction_date"].notna()
        & df["target_date"].notna()
        & df["current_market_value"].notna()
        & df["target_market_value"].notna()
        & df["target_log_change"].notna()
        & (df["current_market_value"] >= 0)
        & (df["target_market_value"] >= 0)
    )

    df = df.loc[valid_rows].copy()

    print(f"Valid examples: {len(df):,}")
    print(f"Features: {len(FEATURE_COLUMNS)}")

    # --------------------------------------------------------
    # Chronological checks
    # --------------------------------------------------------

    print("\nChecking temporal boundaries...")

    if not (df["target_date"] > df["prediction_date"]).all():
        raise AssertionError(
            "Found target dates that are not after prediction dates."
        )

    if not (
        df["current_value_date"].isna()
        | (
            df["current_value_date"]
            <= df["prediction_date"]
        )
    ).all():
        raise AssertionError(
            "Found current valuations dated after prediction dates."
        )

    if not (
        df["prediction_date"].notna()
        & df["target_date"].notna()
    ).all():
        raise AssertionError(
            "Missing prediction or target dates."
        )

    print("Temporal checks passed.")

    # --------------------------------------------------------
    # Prepare rolling cohorts
    # --------------------------------------------------------

    test_dates = sorted(
        date
        for date in df.loc[
            df["prediction_date"] >= BACKTEST_START,
            "prediction_date",
        ].dropna().unique()
    )

    if not test_dates:
        raise ValueError(
            f"No test cohorts found from {BACKTEST_START.date()}."
        )

    print(
        f"\nBacktest start: {BACKTEST_START.date()}"
    )
    print(f"Test cohorts: {len(test_dates)}")
    print(f"Calibration alpha: {ALPHA}")

    # --------------------------------------------------------
    # Expanding-window evaluation
    # --------------------------------------------------------

    predictions = []
    fold_reports = []

    for fold_number, cutoff in enumerate(
        test_dates,
        start=1,
    ):
        cutoff = pd.Timestamp(cutoff)

        print("\n" + "-" * 65)
        print(
            f"FOLD {fold_number}/{len(test_dates)}"
            f" | Prediction date: {cutoff.date()}"
        )
        print("-" * 65)

        # Training rows:
        # 1. Prediction date is before the current cutoff.
        # 2. Their target valuation date is also before cutoff.
        train_mask = (
            (df["prediction_date"] < cutoff)
            & (df["target_date"] < cutoff)
        )

        # Test rows: the current prediction-date cohort.
        test_mask = (
            df["prediction_date"] == cutoff
        )

        train_df = df.loc[train_mask].copy()
        test_df = df.loc[test_mask].copy()

        if len(train_df) < 1000:
            print(
                f"Skipping fold: only "
                f"{len(train_df):,} training examples."
            )
            continue

        if test_df.empty:
            print("Skipping fold: no test examples.")
            continue

        # Explicitly verify that no training label reaches
        # or crosses the current prediction-date cutoff.
        if not (
            train_df["target_date"] < cutoff
        ).all():
            raise AssertionError(
                f"Temporal leakage detected in fold {cutoff.date()}."
            )

        X_train = train_df[FEATURE_COLUMNS]
        X_test = test_df[FEATURE_COLUMNS]

        y_train = train_df["target_log_change"]

        current_values = test_df[
            "current_market_value"
        ].to_numpy(dtype=np.float64)

        actual_values = test_df[
            "target_market_value"
        ].to_numpy(dtype=np.float64)

        # ----------------------------------------------------
        # Train a fresh model for this historical fold
        # ----------------------------------------------------

        print(
            f"Training examples: {len(train_df):,}"
        )
        print(
            f"Test examples: {len(test_df):,}"
        )

        model = build_model()

        model.fit(
            X_train,
            y_train,
        )

        predicted_log_change = model.predict(
            X_test
        )

        predicted_values = reconstruct_value(
            current_values,
            predicted_log_change,
        )

        # Naive baseline: current market value remains unchanged.
        naive_predictions = current_values.copy()

        # ----------------------------------------------------
        # Fold metrics
        # ----------------------------------------------------

        naive_metrics = calculate_metrics(
            actual_values,
            naive_predictions,
        )

        model_metrics = calculate_metrics(
            actual_values,
            predicted_values,
        )

        improvement_pct = (
            (
                naive_metrics["MAE"]
                - model_metrics["MAE"]
            )
            / naive_metrics["MAE"]
            * 100
            if naive_metrics["MAE"] != 0
            else np.nan
        )

        print(
            f"Naive MAE: "
            f"€{naive_metrics['MAE']:,.2f}"
        )

        print(
            f"Experiment C MAE: "
            f"€{model_metrics['MAE']:,.2f}"
        )

        print(
            f"MAE improvement: "
            f"{improvement_pct:.2f}%"
        )

        # ----------------------------------------------------
        # Save row-level predictions in memory
        # ----------------------------------------------------

        fold_predictions = pd.DataFrame(
            {
                "prediction_date": cutoff,
                "target_date": test_df[
                    "target_date"
                ].to_numpy(),
                "current_value_date": test_df[
                    "current_value_date"
                ].to_numpy(),
                "current_market_value": current_values,
                "actual_market_value": actual_values,
                "naive_prediction": naive_predictions,
                "predicted_market_value": predicted_values,
                "predicted_log_change": predicted_log_change,
                "absolute_error_naive": np.abs(
                    actual_values - naive_predictions
                ),
                "absolute_error_model": np.abs(
                    actual_values - predicted_values
                ),
                "calibration_alpha": ALPHA,
                "training_examples": len(train_df),
            }
        )

        if "player_id" in test_df.columns:
            fold_predictions.insert(
                0,
                "player_id",
                test_df["player_id"].to_numpy(),
            )

        predictions.append(
            fold_predictions
        )

        # ----------------------------------------------------
        # Save fold-level metrics in memory
        # ----------------------------------------------------

        fold_reports.append(
            {
                "prediction_date": cutoff,
                "training_examples": len(train_df),
                "test_examples": len(test_df),
                "naive_MAE": naive_metrics["MAE"],
                "model_MAE": model_metrics["MAE"],
                "naive_RMSE": naive_metrics["RMSE"],
                "model_RMSE": model_metrics["RMSE"],
                "naive_R2": naive_metrics["R2"],
                "model_R2": model_metrics["R2"],
                "naive_Median_AE": naive_metrics["Median_AE"],
                "model_Median_AE": model_metrics["Median_AE"],
                "MAE_improvement_pct": improvement_pct,
                "calibration_alpha": ALPHA,
            }
        )

    # ========================================================
    # COMBINE RESULTS
    # ========================================================

    if not predictions:
        raise RuntimeError(
            "No rolling backtest folds were successfully evaluated."
        )

    predictions_df = pd.concat(
        predictions,
        ignore_index=True,
    )

    by_date_df = pd.DataFrame(
        fold_reports
    )

    # ========================================================
    # POOLED OVERALL METRICS
    # ========================================================

    actual = predictions_df[
        "actual_market_value"
    ].to_numpy(dtype=np.float64)

    naive = predictions_df[
        "naive_prediction"
    ].to_numpy(dtype=np.float64)

    predicted = predictions_df[
        "predicted_market_value"
    ].to_numpy(dtype=np.float64)

    overall_naive = calculate_metrics(
        actual,
        naive,
    )

    overall_model = calculate_metrics(
        actual,
        predicted,
    )

    overall_improvement = (
        (
            overall_naive["MAE"]
            - overall_model["MAE"]
        )
        / overall_naive["MAE"]
        * 100
        if overall_naive["MAE"] != 0
        else np.nan
    )

    summary_df = pd.DataFrame(
        [
            {
                "model": "naive_current_value",
                **overall_naive,
            },
            {
                "model": "experiment_c",
                **overall_model,
            },
        ]
    )

    summary_df["MAE_improvement_vs_naive_pct"] = [
        0.0,
        overall_improvement,
    ]

    # ========================================================
    # SAVE REPORTS
    # Use separate names so old backtest reports are preserved.
    # ========================================================

    predictions_path = (
        OUTPUT_DIR
        / "experiment_c_rolling_predictions.csv"
    )

    by_date_path = (
        OUTPUT_DIR
        / "experiment_c_rolling_by_date.csv"
    )

    summary_path = (
        OUTPUT_DIR
        / "experiment_c_rolling_summary.csv"
    )

    predictions_df.to_csv(
        predictions_path,
        index=False,
    )

    by_date_df.to_csv(
        by_date_path,
        index=False,
    )

    summary_df.to_csv(
        summary_path,
        index=False,
    )

    # ========================================================
    # FINAL REPORT
    # ========================================================

    print("\n")
    print("=" * 65)
    print("EXPERIMENT C - ROLLING BACKTEST SUMMARY")
    print("=" * 65)

    print(
        f"\nTotal test examples: "
        f"{len(predictions_df):,}"
    )

    print(
        f"Successful folds: "
        f"{len(by_date_df):,}"
    )

    print(
        f"\nNaive baseline MAE: "
        f"€{overall_naive['MAE']:,.2f}"
    )

    print(
        f"Experiment C MAE: "
        f"€{overall_model['MAE']:,.2f}"
    )

    print(
        f"\nNaive baseline RMSE: "
        f"€{overall_naive['RMSE']:,.2f}"
    )

    print(
        f"Experiment C RMSE: "
        f"€{overall_model['RMSE']:,.2f}"
    )

    print(
        f"\nNaive baseline R2: "
        f"{overall_naive['R2']:.4f}"
    )

    print(
        f"Experiment C R2: "
        f"{overall_model['R2']:.4f}"
    )

    print(
        f"\nNaive baseline Median AE: "
        f"€{overall_naive['Median_AE']:,.2f}"
    )

    print(
        f"Experiment C Median AE: "
        f"€{overall_model['Median_AE']:,.2f}"
    )

    print(
        f"\nOverall MAE improvement: "
        f"{overall_improvement:.2f}%"
    )

    print("\nReports saved:")
    print(predictions_path)
    print(by_date_path)
    print(summary_path)

    print("\nRolling backtest completed.")


if __name__ == "__main__":
    main()
