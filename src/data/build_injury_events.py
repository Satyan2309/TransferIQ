
import pandas as pd
from pathlib import Path

INJURY_PATH = Path(
    "data/raw/transfermarkt/player_injuries/"
    "player_injuries_updated_20260929.csv"
)

VALUATION_PATH = Path(
    "data/raw/transfermarkt/player_market_value/"
    "player_market_value.csv"
)

OUTPUT_PATH = Path(
    "data/interim/injury_events_clean.csv"
)

EXCLUDED_PATH = Path(
    "data/interim/injury_events_excluded.csv"
)

print("Loading injury history...")

df = pd.read_csv(INJURY_PATH)

print(f"Original injury records: {len(df):,}")

# --------------------------------------------------
# 1. Determine valuation observation end
# --------------------------------------------------

valuations = pd.read_csv(
    VALUATION_PATH,
    usecols=["date_unix"]
)

valuations["date_unix"] = pd.to_datetime(
    valuations["date_unix"],
    errors="coerce"
)

valuation_end = valuations["date_unix"].max()

if pd.isna(valuation_end):
    raise ValueError("Could not determine valuation end date.")

print(f"Valuation observation ends: {valuation_end.date()}")

# --------------------------------------------------
# 2. Parse dates and numerical columns
# --------------------------------------------------

df["from_date"] = pd.to_datetime(
    df["from_date"],
    errors="coerce"
)

df["end_date"] = pd.to_datetime(
    df["end_date"],
    errors="coerce"
)

for column in ["days_missed", "games_missed"]:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )

# --------------------------------------------------
# 3. Remove exact duplicates
# --------------------------------------------------

duplicate_count = df.duplicated().sum()

df = df.drop_duplicates().copy()

print(f"Exact duplicate rows removed: {duplicate_count:,}")

# --------------------------------------------------
# 4. Identify invalid records
# --------------------------------------------------

df["exclusion_reason"] = pd.Series(
    pd.NA,
    index=df.index,
    dtype="string"
)

missing_start = df["from_date"].isna()

invalid_interval = (
    df["from_date"].notna()
    & df["end_date"].notna()
    & (df["end_date"] < df["from_date"])
)

starts_after_window = (
    df["from_date"].notna()
    & (df["from_date"] > valuation_end)
)

df.loc[
    missing_start,
    "exclusion_reason"
] = "missing_start_date"

df.loc[
    invalid_interval,
    "exclusion_reason"
] = "end_before_start"

df.loc[
    starts_after_window,
    "exclusion_reason"
] = "starts_after_valuation_window"

# --------------------------------------------------
# 5. Separate valid and excluded records
# --------------------------------------------------

valid = df[
    df["exclusion_reason"].isna()
].copy()

excluded = df[
    df["exclusion_reason"].notna()
].copy()

# --------------------------------------------------
# 6. Add data-quality indicators
# --------------------------------------------------

valid["end_date_missing"] = valid["end_date"].isna()

valid["end_after_valuation_window"] = (
    valid["end_date"] > valuation_end
).fillna(False)

# Verify reported days against date interval
has_valid_dates = (
    valid["from_date"].notna()
    & valid["end_date"].notna()
)

valid["calculated_days"] = (
    valid["end_date"] - valid["from_date"]
).dt.days + 1

mismatch = (
    has_valid_dates
    & valid["days_missed"].notna()
    & (valid["calculated_days"] != valid["days_missed"])
)

if mismatch.any():
    raise ValueError(
        f"Found {mismatch.sum()} duration mismatches."
    )

# Keep original days_missed and games_missed.
# Do not use these full-duration values at historical
# prediction dates until the injury has ended.

valid = valid.sort_values(
    ["player_id", "from_date"]
).reset_index(drop=True)

# --------------------------------------------------
# 7. Save datasets
# --------------------------------------------------

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

valid.to_csv(OUTPUT_PATH, index=False)
excluded.to_csv(EXCLUDED_PATH, index=False)

# --------------------------------------------------
# 8. Quality report
# --------------------------------------------------

print("\n--- INJURY CLEANING SUMMARY ---")

print(f"Original records: {len(pd.read_csv(INJURY_PATH)):,}")
print(f"Duplicates removed: {duplicate_count:,}")
print(f"Valid injury records: {len(valid):,}")
print(f"Excluded records: {len(excluded):,}")

print("\nExclusion reasons:")
print(excluded["exclusion_reason"].value_counts())

print("\n--- CLEAN INJURY DATASET ---")

print(f"Unique players: {valid['player_id'].nunique():,}")

print("Date range:")
print(valid["from_date"].min())
print("to")
print(valid["from_date"].max())

print("\nMissing end dates:")
print(valid["end_date_missing"].sum())

print("\nInjuries ending after valuation window:")
print(valid["end_after_valuation_window"].sum())

print("\nDuration summary:")
print(valid["days_missed"].describe())

print("\nDuration mismatches:", mismatch.sum())

print("\nSaved files:")
print(OUTPUT_PATH)
print(EXCLUDED_PATH)
