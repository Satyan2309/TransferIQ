
import pandas as pd
from pathlib import Path

RAW_PATH = Path(
    "data/raw/transfermarkt/player_profiles/player_profiles.csv"
)

OUTPUT_PATH = Path(
    "data/interim/player_profile_features.csv"
)

columns = [
    "player_id",
    "date_of_birth",
    "height",
    "citizenship",
    "position",
    "main_position",
    "foot",
]

print("Loading player profiles...")

df = pd.read_csv(RAW_PATH, usecols=columns)

print(f"Raw profile records: {len(df):,}")

if df["player_id"].isna().any():
    raise ValueError("Missing player IDs found.")

if df["player_id"].duplicated().any():
    raise ValueError("Duplicate player IDs found.")

# Parse date of birth
df["date_of_birth"] = pd.to_datetime(
    df["date_of_birth"],
    errors="coerce"
)

# Clean height
df["height"] = pd.to_numeric(
    df["height"],
    errors="coerce"
)

# Broad plausibility check:
# Heights below 100 cm or above 230 cm are treated as invalid.
invalid_height = (
    (df["height"] < 100)
    | (df["height"] > 230)
)

invalid_height_count = invalid_height.sum()

df.loc[invalid_height, "height"] = pd.NA

# Clean categorical features
categorical_columns = [
    "citizenship",
    "position",
    "main_position",
    "foot",
]

for column in categorical_columns:
    df[column] = (
        df[column]
        .astype("string")
        .str.strip()
        .replace("", pd.NA)
    )

print("\n--- FINAL PROFILE QUALITY ---")

print(f"Unique players: {df['player_id'].nunique():,}")
print(f"Invalid heights converted to missing: {invalid_height_count:,}")

print("\nMissing values:")
print(df.isna().sum())

print("\nHeight summary:")
print(df["height"].describe())

print("\nMain position distribution:")
print(df["main_position"].value_counts(dropna=False))

print("\nPreferred foot distribution:")
print(df["foot"].value_counts(dropna=False))

# Save cleaned profiles
OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT_PATH, index=False)

print(f"\nSaved: {OUTPUT_PATH}")
