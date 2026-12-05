
import pandas as pd
from pathlib import Path

RAW_PATH = Path(
    "data/raw/transfermarkt/player_profiles/player_profiles.csv"
)

CLEAN_PATH = Path(
    "data/interim/player_profile_features.csv"
)

raw = pd.read_csv(RAW_PATH, usecols=["player_id", "height"])
clean = pd.read_csv(CLEAN_PATH, usecols=["player_id", "height"])

raw["height"] = pd.to_numeric(raw["height"], errors="coerce")
clean["height"] = pd.to_numeric(clean["height"], errors="coerce")

# Invalid means a present numeric value outside the allowed range.
invalid = (
    raw["height"].notna()
    & ~raw["height"].between(100, 230)
)

print("--- RAW HEIGHT DATA ---")
print("Total rows:", len(raw))
print("Originally missing:", raw["height"].isna().sum())
print("Present but invalid:", invalid.sum())
print("Expected missing after cleaning:",
      raw["height"].isna().sum() + invalid.sum())

print("\n--- CLEANED HEIGHT DATA ---")
print("Missing:", clean["height"].isna().sum())
print("Minimum:", clean["height"].min())
print("Maximum:", clean["height"].max())

remaining_invalid = (
    clean["height"].notna()
    & ~clean["height"].between(100, 230)
)

print("Remaining invalid values:", remaining_invalid.sum())

print("\n--- INVALID RAW VALUES ---")
print(raw.loc[invalid, "height"].value_counts().head(20))

print("\n--- CLEANING CHECK ---")
expected = raw["height"].isna().sum() + invalid.sum()
actual = clean["height"].isna().sum()

print("Expected missing:", expected)
print("Actual missing:", actual)
print("Cleaning consistent:", expected == actual)
