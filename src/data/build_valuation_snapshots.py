
import pandas as pd
import numpy as np
from pathlib import Path

INPUT_PATH = Path(
    "data/raw/transfermarkt/player_market_value/player_market_value.csv"
)

OUTPUT_PATH = Path(
    "data/interim/valuation_snapshots.csv"
)

CURRENT_VALUE_MAX_AGE_DAYS = 90
TARGET_MIN_DAYS = 365
TARGET_MAX_DAYS = 410

print("Loading market valuations...")

df = pd.read_csv(INPUT_PATH)

df["date_unix"] = pd.to_datetime(
    df["date_unix"],
    errors="coerce"
)

df["value"] = pd.to_numeric(
    df["value"],
    errors="coerce"
)

if df[["player_id", "date_unix", "value"]].isna().any().any():
    raise ValueError("Missing or invalid valuation records found.")

if (df["value"] < 0).any():
    raise ValueError("Negative market values found.")

# A player should have one valuation per date.
duplicates = df.duplicated(
    subset=["player_id", "date_unix"],
    keep=False
)

if duplicates.any():
    print("\nDuplicate player-date valuation examples:")
    print(df.loc[duplicates].head(20).to_string(index=False))

    raise ValueError(
        "Multiple valuations found for the same player and date. "
        "Resolve before building snapshots."
    )

df = df.sort_values(
    ["player_id", "date_unix"]
)

# --------------------------------------------------
# Prediction date schedule
# --------------------------------------------------

prediction_dates = []

for year in range(2004, 2025):
    for month in [1, 7]:
        date = pd.Timestamp(year, month, 1)

        if date <= pd.Timestamp("2024-07-01"):
            prediction_dates.append(date)

print(f"\nPrediction dates: {len(prediction_dates)}")
print(prediction_dates)

# --------------------------------------------------
# Build player-level historical examples
# --------------------------------------------------

print("\nBuilding historical valuation snapshots...")

records = []

for player_id, player_data in df.groupby(
    "player_id",
    sort=False
):
    dates = player_data["date_unix"].to_numpy()
    values = player_data["value"].to_numpy()

    for prediction_date in prediction_dates:

        prediction_np = np.datetime64(prediction_date)

        # Latest valuation on or before prediction date.
        current_idx = (
            np.searchsorted(
                dates,
                prediction_np,
                side="right"
            ) - 1
        )

        if current_idx < 0:
            continue

        current_date = pd.Timestamp(dates[current_idx])

        current_age = (
            prediction_date - current_date
        ).days

        if current_age > CURRENT_VALUE_MAX_AGE_DAYS:
            continue

        # Future target valuation window.
        target_start = (
            prediction_date
            + pd.Timedelta(days=TARGET_MIN_DAYS)
        )

        target_end = (
            prediction_date
            + pd.Timedelta(days=TARGET_MAX_DAYS)
        )

        target_idx = np.searchsorted(
            dates,
            np.datetime64(target_start),
            side="left"
        )

        if target_idx >= len(dates):
            continue

        target_date = pd.Timestamp(dates[target_idx])

        if target_date > target_end:
            continue

        target_horizon = (
            target_date - prediction_date
        ).days

        records.append({
            "player_id": player_id,
            "prediction_date": prediction_date,

            "current_value_date": current_date,
            "current_market_value": values[current_idx],
            "current_value_age_days": current_age,

            "target_date": target_date,
            "target_market_value": values[target_idx],
            "actual_horizon_days": target_horizon,
        })

# --------------------------------------------------
# Save
# --------------------------------------------------

snapshots = pd.DataFrame(records)

if snapshots.empty:
    raise ValueError(
        "No historical prediction examples were generated."
    )

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

snapshots.to_csv(
    OUTPUT_PATH,
    index=False
)

# --------------------------------------------------
# Report
# --------------------------------------------------

print("\n--- VALUATION SNAPSHOT SUMMARY ---")

print(f"Total training examples: {len(snapshots):,}")
print(f"Unique players: {snapshots['player_id'].nunique():,}")

print("\nPrediction date range:")
print(snapshots["prediction_date"].min())
print("to")
print(snapshots["prediction_date"].max())

print("\nTarget date range:")
print(snapshots["target_date"].min())
print("to")
print(snapshots["target_date"].max())

print("\nExamples per prediction date:")
print(
    snapshots.groupby("prediction_date")
    .size()
    .to_string()
)

print("\nCurrent market value:")
print(snapshots["current_market_value"].describe())

print("\nFuture market value:")
print(snapshots["target_market_value"].describe())

print("\nActual prediction horizon:")
print(snapshots["actual_horizon_days"].describe())

print("\nValidation checks:")

print(
    "Current valuation age within 90 days:",
    snapshots["current_value_age_days"].between(0, 90).all()
)

print(
    "Target horizon between 365 and 410 days:",
    snapshots["actual_horizon_days"].between(365, 410).all()
)

print(
    "Target always after prediction date:",
    (snapshots["target_date"] > snapshots["prediction_date"]).all()
)

print("\nFirst 10 examples:")
print(snapshots.head(10).to_string(index=False))

print(f"\nSaved successfully: {OUTPUT_PATH}")
