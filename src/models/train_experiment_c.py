
import json
from pathlib import Path
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = ROOT_DIR / "data" / "processed" / "training_dataset.csv"

MODEL_DIR = ROOT_DIR / "models"
REPORT_DIR = ROOT_DIR / "reports"

MODEL_PATH = MODEL_DIR / "transferiq_experiment_c.joblib"
METADATA_PATH = REPORT_DIR / "experiment_c_final_metadata.json"

ALPHA = 0.700
RANDOM_STATE = 42


# ============================================================
# 2. EXPERIMENT C FEATURES
# ============================================================

CURRENT_VALUE_FEATURES = [
    "log_current_market_value",
    "current_value_age_days",
    "current_value_is_zero",
    "age_years",
]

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

FEATURE_COLUMNS = (
    CURRENT_VALUE_FEATURES
    + PERFORMANCE_FEATURES
    + TRANSFER_FEATURES
)

LOG_TRANSFORM_SOURCES = {
    "current_market_value": "log_current_market_value",
    "last_season_minutes_known_sum": "log_last_season_minutes_known_sum",
    "last_known_positive_transfer_fee": "log_last_known_positive_transfer_fee",
    "last_known_positive_value_at_transfer": "log_last_known_positive_value_at_transfer",
}


# ============================================================
# 3. VALIDATE DATASET STRUCTURE
# ============================================================

def validate_columns(df):

    required_columns = [
        "player_id",
        "prediction_date",
        "target_date",
        "current_value_date",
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
            f"Missing required dataset columns: {missing_columns}"
        )

    missing_features = [
        column
        for column in FEATURE_COLUMNS
        if column not in df.columns
        and column not in LOG_TRANSFORM_SOURCES.values()
    ]

    if missing_features:
        raise ValueError(
            f"Missing Experiment C features: {missing_features}"
        )


# ============================================================
# 4. PREPARE FEATURE MATRIX
# ============================================================

def prepare_features(df):

    df = df.copy()

    numeric_sources = [
        "current_market_value",
        "last_season_minutes_known_sum",
        "last_known_positive_transfer_fee",
        "last_known_positive_value_at_transfer",
    ]

    for column in numeric_sources:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Zero current values are valid.
    # Negative market values are not valid.

    if (df["current_market_value"].dropna() < 0).any():
        raise ValueError(
            "Negative current market values detected."
        )

    # Create log-transformed features.

    for source, destination in LOG_TRANSFORM_SOURCES.items():

        if (df[source].dropna() < 0).any():
            raise ValueError(
                f"Negative values detected in {source}."
            )

        df[destination] = np.log1p(df[source])

    # Keep the dataset's existing current_value_is_zero column.
    # It is part of the original feature construction.

    X = df[FEATURE_COLUMNS].copy()

    for column in X.columns:

        X[column] = pd.to_numeric(
            X[column],
            errors="coerce"
        )

    X = X.replace(
        [np.inf, -np.inf],
        np.nan
    )

    all_missing = [
        column
        for column in X.columns
        if X[column].isna().all()
    ]

    if all_missing:
        raise ValueError(
            f"Features containing only missing values: {all_missing}"
        )

    return X


# ============================================================
# 5. MAIN TRAINING PIPELINE
# ============================================================

def main():

    print("=" * 65)
    print("TRANSFERIQ - EXPERIMENT C FINAL MODEL TRAINING")
    print("=" * 65)

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # STEP 1: LOAD DATASET
    # --------------------------------------------------------

    print("\nLoading training dataset...")

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(
        DATA_PATH,
        parse_dates=[
            "prediction_date",
            "target_date",
            "current_value_date",
        ],
    )

    print(f"Total examples: {len(df):,}")

    validate_columns(df)

    # --------------------------------------------------------
    # STEP 2: DATA VALIDATION
    # --------------------------------------------------------

    print("\nValidating dataset...")

    if df.empty:
        raise ValueError("Training dataset is empty.")

    if df["prediction_date"].isna().any():
        raise ValueError("Missing prediction dates found.")

    if df["target_date"].isna().any():
        raise ValueError("Missing target dates found.")

    if df["current_value_date"].isna().any():
        raise ValueError("Missing current valuation dates found.")

    if df["current_market_value"].isna().any():
        raise ValueError("Missing current market values found.")

    if df["target_market_value"].isna().any():
        raise ValueError("Missing target market values found.")

    if (df["current_market_value"] < 0).any():
        raise ValueError("Negative current market values found.")

    if (df["target_market_value"] <= 0).any():
        raise ValueError(
            "Non-positive target market values found."
        )

    # Temporal validation.

    if not (
        df["target_date"] > df["prediction_date"]
    ).all():

        raise ValueError(
            "Temporal leakage: target date is not after prediction date."
        )

    if not (
        df["current_value_date"] <= df["prediction_date"]
    ).all():

        raise ValueError(
            "Temporal leakage: current valuation date is after prediction date."
        )

    zero_current_count = int(
        (df["current_market_value"] == 0).sum()
    )

    print("Temporal checks passed.")

    print(
        f"Zero current market value examples: "
        f"{zero_current_count:,}"
    )

    # --------------------------------------------------------
    # STEP 3: PREPARE FEATURES
    # --------------------------------------------------------

    print("\nPreparing Experiment C features...")

    X = prepare_features(df)

    print(f"Training examples: {len(X):,}")
    print(f"Features: {X.shape[1]}")

    if X.shape[1] != 33:
        raise ValueError(
            f"Expected 33 features, received {X.shape[1]}."
        )

    # --------------------------------------------------------
    # STEP 4: PREPARE TARGET
    # --------------------------------------------------------

    print("\nPreparing log-change target...")

    current_values = df[
        "current_market_value"
    ].to_numpy(dtype=float)

    target_values = df[
        "target_market_value"
    ].to_numpy(dtype=float)

    y = (
        np.log1p(target_values)
        - np.log1p(current_values)
    )

    if not np.isfinite(y).all():
        raise ValueError(
            "Non-finite target values detected."
        )

    print("Target preparation completed.")

    print(
        "Target: log1p(target_market_value) "
        "- log1p(current_market_value)"
    )

    # --------------------------------------------------------
    # STEP 5: BUILD MODEL
    # --------------------------------------------------------

    print("\nBuilding Experiment C model...")

    pipeline = Pipeline(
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

    # --------------------------------------------------------
    # STEP 6: TRAIN MODEL
    # --------------------------------------------------------

    print("\nTraining Experiment C...")
    print("Training on all available examples.")

    pipeline.fit(X, y)

    print("Model training completed.")

    # --------------------------------------------------------
    # STEP 7: SAVE MODEL
    # --------------------------------------------------------

    print("\nSaving model package...")

    trained_at = datetime.now(
        timezone.utc
    ).isoformat()

    model_package = {
        "model": pipeline,
        "feature_columns": FEATURE_COLUMNS,
        "calibration_alpha": ALPHA,
        "log_transform_sources": LOG_TRANSFORM_SOURCES,
        "target_column": "target_market_value",
        "target_definition": (
            "log1p(target_market_value) "
            "- log1p(current_market_value)"
        ),
        "prediction_reconstruction": (
            "expm1(max(0, log1p(current_market_value) "
            "+ calibration_alpha * predicted_log_change))"
        ),
        "experiment": "Experiment C",
        "feature_count": len(FEATURE_COLUMNS),
        "training_examples": len(df),
        "trained_at_utc": trained_at,
    }

    joblib.dump(
        model_package,
        MODEL_PATH
    )

    print(f"Model saved: {MODEL_PATH}")

    # --------------------------------------------------------
    # STEP 8: SAVE METADATA
    # --------------------------------------------------------

    metadata = {
        "project": "TransferIQ",
        "experiment": "Experiment C",
        "training_examples": int(len(df)),
        "feature_count": int(len(FEATURE_COLUMNS)),
        "features": FEATURE_COLUMNS,
        "target_column": "target_market_value",
        "training_prediction_date_min": str(
            df["prediction_date"].min().date()
        ),
        "training_prediction_date_max": str(
            df["prediction_date"].max().date()
        ),
        "target_date_min": str(
            df["target_date"].min().date()
        ),
        "target_date_max": str(
            df["target_date"].max().date()
        ),
        "zero_current_value_examples": zero_current_count,
        "calibration_alpha": ALPHA,
        "target_definition": (
            "log1p(target_market_value) "
            "- log1p(current_market_value)"
        ),
        "reconstruction": (
            "expm1(max(0, log1p(current_market_value) "
            "+ alpha * predicted_log_change))"
        ),
        "model": "HistGradientBoostingRegressor",
        "hyperparameters": {
            "max_iter": 300,
            "learning_rate": 0.05,
            "max_leaf_nodes": 31,
            "min_samples_leaf": 30,
            "l2_regularization": 1.0,
            "early_stopping": False,
            "random_state": RANDOM_STATE,
        },
        "log_transform_sources": LOG_TRANSFORM_SOURCES,
        "trained_at_utc": trained_at,
    }

    with open(
        METADATA_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metadata,
            file,
            indent=4
        )

    print(f"Metadata saved: {METADATA_PATH}")

    # --------------------------------------------------------
    # STEP 9: FINAL SUMMARY
    # --------------------------------------------------------

    print("\n" + "=" * 65)
    print("EXPERIMENT C TRAINING SUMMARY")
    print("=" * 65)

    print(f"Training examples : {len(df):,}")
    print(f"Features          : {len(FEATURE_COLUMNS)}")
    print(f"Calibration alpha : {ALPHA}")
    print(f"Zero current value: {zero_current_count:,}")

    print(f"\nModel    : {MODEL_PATH}")
    print(f"Metadata : {METADATA_PATH}")

    print("\nExperiment C final model training completed.")

    print("=" * 65)


if __name__ == "__main__":
    main()
