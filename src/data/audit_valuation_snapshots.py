
import pandas as pd
from pathlib import Path

FILE_PATH = Path(
    "data/interim/valuation_snapshots.csv"
)

df = pd.read_csv(FILE_PATH)

print("--- DATASET INTEGRITY ---")

print("Total rows:", len(df))
print("Duplicate player-date examples:",
      df.duplicated(["player_id", "prediction_date"]).sum())

print("\n--- ZERO MARKET VALUES ---")

print("Current value is zero:", (df["current_market_value"] == 0).sum())
print("Target value is zero:", (df["target_market_value"] == 0).sum())

print("\nCurrent value zero percentage:",
      round((df["current_market_value"] == 0).mean() * 100, 2), "%")

print("Target value zero percentage:",
      round((df["target_market_value"] == 0).mean() * 100, 2), "%")

print("\n--- ZERO VALUE COMBINATIONS ---")

print(pd.crosstab(
    df["current_market_value"].eq(0),
    df["target_market_value"].eq(0),
    rownames=["Current value is zero"],
    colnames=["Target value is zero"]
))

print("\n--- COHORT SIZES ---")

cohorts = (
    df.groupby("prediction_date")
    .agg(
        examples=("player_id", "size"),
        unique_players=("player_id", "nunique"),
        zero_targets=("target_market_value", lambda x: (x == 0).sum()),
    )
)

print(cohorts.to_string())

print("\n--- MARKET VALUE CHANGES ---")

df["value_change"] = (
    df["target_market_value"] - df["current_market_value"]
)

df["percentage_change"] = (
    df["value_change"]
    / df["current_market_value"].replace(0, pd.NA)
) * 100

print(df["value_change"].describe())

print("\n--- PREDICTION HORIZON ---")
print(df["actual_horizon_days"].describe())

print("\n--- FINAL CHECKS ---")

print("Negative values:",
      (df[["current_market_value", "target_market_value"]] < 0).any().any())

print("Target after prediction:",
      (pd.to_datetime(df["target_date"])
       > pd.to_datetime(df["prediction_date"])).all())
