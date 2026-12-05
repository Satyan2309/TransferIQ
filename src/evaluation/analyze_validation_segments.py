
import pandas as pd
import numpy as np
from pathlib import Path

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


# ==================================================
# 1. CONFIGURATION
# ==================================================

DATA_PATH = Path("data/processed/training_dataset.csv")

OUTPUT_PATH = Path(
    "reports/relative_change_validation_predictions.csv"
)

VALIDATION_START = pd.Timestamp("2019-01-01")
TEST_START = pd.Timestamp("2022-01-01")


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
    parse_dates=["prediction_date", "target_date"],
)

print(f"Total examples: {len(df):,}")


# ==================================================
# 4. FEATURE TRANSFORMATIONS
# ==================================================

log_sources = {
    "current_market_value": "log_current_market_value",
    "last_season_minutes_known_sum": "log_last_season_minutes_known_sum",
    "last_known_positive_transfer_fee": "log_last_known_positive_transfer_fee",
    "last_known_positive_value_at_transfer": "log_last_known_positive_value_at_transfer",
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

missing = [
    column for column in FEATURE_COLUMNS
    if column not in df.columns
]

if missing:
    raise ValueError(f"Missing features: {missing}")

X = df[FEATURE_COLUMNS].copy()

for column in FEATURE_COLUMNS:
    X[column] = pd.to_numeric(
        X[column],
        errors="coerce",
    )

X = X.replace([np.inf, -np.inf], np.nan)

current_value = df["current_market_value"]
future_value = df["target_market_value"]

y = pd.Series(
    np.log1p(future_value.to_numpy())
    - np.log1p(current_value.to_numpy()),
    index=df.index,
    name="log_value_change",
)

# ==================================================
# 5. CHRONOLOGICAL SPLIT
# ==================================================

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

validation_df = df.loc[validation_mask].copy()

print("\nTraining examples:", len(X_train))
print("Validation examples:", len(X_validation))

assert (
    validation_df["target_date"] < TEST_START
).all()


# ==================================================
# 6. TRAIN RELATIVE-CHANGE MODEL
# ==================================================

print("\nTraining relative-change model...")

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

model.fit(X_train, y_train)

predicted_log_change = model.predict(X_validation)

predicted_future_value = np.expm1(
    np.maximum(
        np.log1p(
            validation_df["current_market_value"].to_numpy()
        ) + predicted_log_change,
        0,
    )
)

actual_future_value = (
    validation_df["target_market_value"].to_numpy()
)

naive_prediction = (
    validation_df["current_market_value"].to_numpy()
)


# ==================================================
# 7. SAVE VALIDATION PREDICTIONS
# ==================================================

results = validation_df[
    [
        "player_id",
        "prediction_date",
        "target_date",
        "current_market_value",
        "target_market_value",
    ]
].copy()

results["naive_prediction"] = naive_prediction

results["relative_model_prediction"] = predicted_future_value

results["predicted_log_change"] = predicted_log_change

results["actual_log_change"] = (
    np.log1p(actual_future_value)
    - np.log1p(naive_prediction)
)

results["relative_error"] = np.abs(
    actual_future_value - predicted_future_value
)

results["naive_error"] = np.abs(
    actual_future_value - naive_prediction
)


# ==================================================
# 8. METRICS
# ==================================================

def calculate_metrics(group):

    actual = group["target_market_value"]

    predicted = group["relative_model_prediction"]

    naive = group["naive_prediction"]

    model_mae = mean_absolute_error(actual, predicted)

    naive_mae = mean_absolute_error(actual, naive)

    return {
        "examples": len(group),
        "model_MAE": model_mae,
        "naive_MAE": naive_mae,
        "improvement_pct": (
            (naive_mae - model_mae) / naive_mae * 100
            if naive_mae > 0 else np.nan
        ),
        "model_RMSE": np.sqrt(
            mean_squared_error(actual, predicted)
        ),
        "naive_RMSE": np.sqrt(
            mean_squared_error(actual, naive)
        ),
        "model_R2": r2_score(actual, predicted),
        "model_median_error": (
            group["relative_error"].median()
        ),
        "model_win_pct": (
            group["relative_error"] < group["naive_error"]
        ).mean() * 100,
        "mean_predicted_log_change": (
            group["predicted_log_change"].mean()
        ),
        "mean_actual_log_change": (
            group["actual_log_change"].mean()
        ),
    }


# ==================================================
# 9. OVERALL VALIDATION
# ==================================================

print("\n--- OVERALL VALIDATION RESULTS ---")

overall = calculate_metrics(results)

for key, value in overall.items():
    print(f"{key}: {value:.4f}" if isinstance(value, float) else f"{key}: {value}")


# ==================================================
# 10. PERFORMANCE BY APPRECIATION
# ==================================================

results["appreciation_multiple"] = (
    results["target_market_value"]
    / results["current_market_value"].replace(0, np.nan)
)

results["appreciation_band"] = pd.Series(
    "Current value is zero",
    index=results.index,
    dtype="string",
)

positive_current = results["current_market_value"] > 0

results.loc[
    positive_current,
    "appreciation_band"
] = pd.cut(
    results.loc[positive_current, "appreciation_multiple"],
    bins=[-np.inf, 0.5, 0.8, 1.25, 2.0, np.inf],
    labels=[
        "Value fell >50%",
        "Value fell 20-50%",
        "Relatively stable",
        "Value increased 25-100%",
        "Value more than doubled",
    ],
).astype("string")

print("\n--- VALIDATION BY APPRECIATION BAND ---")

band_results = []

for band, group in results.groupby(
    "appreciation_band",
    observed=True,
):
    metrics = calculate_metrics(group)
    metrics["appreciation_band"] = band
    band_results.append(metrics)

band_report = pd.DataFrame(band_results)

print(
    band_report.round(4).to_string(index=False)
)


# ==================================================
# 11. PERFORMANCE BY PREDICTION DATE
# ==================================================

print("\n--- VALIDATION BY PREDICTION DATE ---")

date_results = []

for date, group in results.groupby("prediction_date"):

    metrics = calculate_metrics(group)

    metrics["prediction_date"] = date

    date_results.append(metrics)

date_report = pd.DataFrame(date_results)

print(
    date_report.round(4).to_string(index=False)
)


# ==================================================
# 12. SAVE REPORTS
# ==================================================

Path("reports").mkdir(
    parents=True,
    exist_ok=True,
)

results.to_csv(
    OUTPUT_PATH,
    index=False,
)

band_report.to_csv(
    "reports/validation_by_appreciation.csv",
    index=False,
)

date_report.to_csv(
    "reports/validation_by_date.csv",
    index=False,
)

print("\nSaved validation analysis:")
print(OUTPUT_PATH)
print("reports/validation_by_appreciation.csv")
print("reports/validation_by_date.csv")

print("\nValidation segment analysis completed.")
