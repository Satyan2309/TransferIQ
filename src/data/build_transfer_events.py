
import pandas as pd
from pathlib import Path

TRANSFER_PATH = Path(
    "data/raw/transfermarkt/transfer_history/transfer_history.csv"
)

VALUATION_PATH = Path(
    "data/raw/transfermarkt/player_market_value/player_market_value.csv"
)

OUTPUT_PATH = Path(
    "data/interim/transfer_events_clean.csv"
)

EXCLUDED_PATH = Path(
    "data/interim/transfer_events_excluded.csv"
)

# --------------------------------------------------
# 1. Load source data
# --------------------------------------------------

print("Loading transfer history...")
transfers = pd.read_csv(TRANSFER_PATH, low_memory=False)

print(f"Original records: {len(transfers):,}")

print("\nLoading valuation dates...")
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
    raise ValueError("Could not determine the valuation observation end date.")

print(f"Valuation observation ends: {valuation_end.date()}")

# --------------------------------------------------
# 2. Remove exact duplicate rows
# --------------------------------------------------

duplicate_count = transfers.duplicated().sum()

transfers = transfers.drop_duplicates().copy()

print(f"\nExact duplicate rows removed: {duplicate_count:,}")

# --------------------------------------------------
# 3. Parse transfer dates
# --------------------------------------------------

transfers["transfer_date"] = pd.to_datetime(
    transfers["transfer_date"],
    errors="coerce"
)

# --------------------------------------------------
# 4. Classify records for the modelling dataset
# --------------------------------------------------

transfers["exclusion_reason"] = pd.NA

missing_date = transfers["transfer_date"].isna()

before_1950 = (
    transfers["transfer_date"].notna()
    & (transfers["transfer_date"] < pd.Timestamp("1950-01-01"))
)

after_valuation_end = (
    transfers["transfer_date"].notna()
    & (transfers["transfer_date"] > valuation_end)
)

transfers.loc[
    missing_date, "exclusion_reason"
] = "missing_or_invalid_date"

transfers.loc[
    before_1950, "exclusion_reason"
] = "date_before_1950"

transfers.loc[
    after_valuation_end, "exclusion_reason"
] = "after_valuation_observation_end"

# --------------------------------------------------
# 5. Separate usable and excluded events
# --------------------------------------------------

valid_events = transfers[
    transfers["exclusion_reason"].isna()
].copy()

excluded_events = transfers[
    transfers["exclusion_reason"].notna()
].copy()

# Sort events chronologically
valid_events = valid_events.sort_values(
    ["player_id", "transfer_date"]
).reset_index(drop=True)

excluded_events = excluded_events.sort_values(
    ["player_id", "transfer_date"]
).reset_index(drop=True)

# --------------------------------------------------
# 6. Save separate datasets
# --------------------------------------------------

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

valid_events.to_csv(OUTPUT_PATH, index=False)
excluded_events.to_csv(EXCLUDED_PATH, index=False)

# --------------------------------------------------
# 7. Quality report
# --------------------------------------------------

print("\n--- TRANSFER EVENT CLEANING SUMMARY ---")

print(f"Original rows: {len(pd.read_csv(TRANSFER_PATH)):,}")
print(f"Duplicate rows removed: {duplicate_count:,}")
print(f"Unique valid event rows: {len(valid_events):,}")
print(f"Excluded rows: {len(excluded_events):,}")

print("\nExclusion reasons:")
print(
    excluded_events["exclusion_reason"]
    .value_counts(dropna=False)
)

print("\n--- CLEAN DATASET DETAILS ---")

print(
    "Unique players:",
    valid_events["player_id"].nunique()
)

print(
    "Date range:",
    valid_events["transfer_date"].min(),
    "to",
    valid_events["transfer_date"].max()
)

print("\nTransfer type distribution:")
print(valid_events["transfer_type"].value_counts())

print("\nZero transfer fees:")
print((valid_events["transfer_fee"] == 0).sum())

print("\nPositive transfer fees:")
print((valid_events["transfer_fee"] > 0).sum())

print("\nZero values at transfer:")
print((valid_events["value_at_transfer"] == 0).sum())

print("\nRemaining exact duplicates:")
print(valid_events.duplicated().sum())

print("\nSaved files:")
print(OUTPUT_PATH)
print(EXCLUDED_PATH)
