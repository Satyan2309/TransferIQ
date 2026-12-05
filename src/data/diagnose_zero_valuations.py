
import pandas as pd
import numpy as np
from pathlib import Path

RAW_PATH = Path(
    "data/raw/transfermarkt/player_market_value/player_market_value.csv"
)

SNAPSHOT_PATH = Path(
    "data/interim/valuation_snapshots.csv"
)

PROFILE_PATH = Path(
    "data/interim/player_profile_features.csv"
)

print("Loading valuation data...")

raw = pd.read_csv(RAW_PATH)
snapshots = pd.read_csv(SNAPSHOT_PATH)
profiles = pd.read_csv(PROFILE_PATH)

raw["date_unix"] = pd.to_datetime(raw["date_unix"])
snapshots["prediction_date"] = pd.to_datetime(
    snapshots["prediction_date"]
)
snapshots["target_date"] = pd.to_datetime(
    snapshots["target_date"]
)

# --------------------------------------------------
# 1. Zero valuation frequency by calendar year
# --------------------------------------------------

raw["year"] = raw["date_unix"].dt.year
raw["is_zero"] = raw["value"].eq(0)

yearly = raw.groupby("year").agg(
    valuation_records=("value", "size"),
    zero_records=("is_zero", "sum"),
)

yearly["zero_percentage"] = (
    yearly["zero_records"]
    / yearly["valuation_records"] * 100
)

print("\n--- ZERO VALUATIONS BY YEAR ---")
print(yearly.tail(20).to_string())

# --------------------------------------------------
# 2. Future zero targets by prediction cohort
# --------------------------------------------------

zero_targets = snapshots[
    snapshots["target_market_value"] == 0
].copy()

print("\n--- ZERO TARGETS BY COHORT ---")

cohorts = snapshots.groupby("prediction_date").agg(
    examples=("player_id", "size"),
    zero_targets=("target_market_value", lambda x: (x == 0).sum()),
)

cohorts["zero_percentage"] = (
    cohorts["zero_targets"] / cohorts["examples"] * 100
)

print(cohorts.tail(12).to_string())

# --------------------------------------------------
# 3. Check whether zero-valued players later
#    receive a positive valuation
# --------------------------------------------------

zero_player_ids = zero_targets["player_id"].unique()

relevant = raw[
    raw["player_id"].isin(zero_player_ids)
].sort_values(["player_id", "date_unix"])

history = {
    player_id: group
    for player_id, group in relevant.groupby("player_id")
}

next_positive_dates = []
next_positive_values = []

for row in zero_targets.itertuples():
    player_history = history.get(row.player_id)

    next_date = pd.NaT
    next_value = np.nan

    if player_history is not None:
        future = player_history[
            (player_history["date_unix"] > row.target_date)
            & (player_history["value"] > 0)
        ]

        if not future.empty:
            next_record = future.iloc[0]
            next_date = next_record["date_unix"]
            next_value = next_record["value"]

    next_positive_dates.append(next_date)
    next_positive_values.append(next_value)

zero_targets["next_positive_date"] = next_positive_dates
zero_targets["next_positive_value"] = next_positive_values

zero_targets["days_until_positive"] = (
    zero_targets["next_positive_date"]
    - zero_targets["target_date"]
).dt.days

print("\n--- WHAT HAPPENS AFTER A ZERO TARGET? ---")

print("Zero target records:", len(zero_targets))

print(
    "Later positive valuation:",
    zero_targets["next_positive_value"].notna().sum()
)

print(
    "Positive valuation within 180 days:",
    zero_targets["days_until_positive"].between(1, 180).sum()
)

print(
    "Positive valuation within 365 days:",
    zero_targets["days_until_positive"].between(1, 365).sum()
)

# --------------------------------------------------
# 4. Inspect examples with profile information
# --------------------------------------------------

sample = zero_targets.sort_values(
    ["prediction_date", "player_id"]
).tail(20)

sample = sample.merge(
    profiles[["player_id", "main_position", "date_of_birth"]],
    on="player_id",
    how="left",
)

print("\n--- SAMPLE ZERO TARGET PLAYERS ---")

print(
    sample[
        [
            "player_id",
            "prediction_date",
            "current_market_value",
            "target_date",
            "target_market_value",
            "main_position",
            "date_of_birth",
            "next_positive_date",
            "next_positive_value",
            "days_until_positive",
        ]
    ].to_string(index=False)
)

print("\nDiagnosis completed.")
