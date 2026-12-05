
import pandas as pd
import numpy as np
from pathlib import Path

INPUT_PATH = Path(
    "data/interim/transfer_events_clean.csv"
)

OUTPUT_PATH = Path(
    "data/interim/transfer_event_features.csv"
)

print("Loading cleaned transfer events...")

df = pd.read_csv(INPUT_PATH)

df["transfer_date"] = pd.to_datetime(
    df["transfer_date"],
    errors="coerce"
)

# Validate required columns
required_columns = [
    "player_id",
    "transfer_date",
    "transfer_type",
    "value_at_transfer",
    "transfer_fee",
]

missing_columns = [
    col for col in required_columns if col not in df.columns
]

if missing_columns:
    raise ValueError(f"Missing columns: {missing_columns}")

if df[required_columns].isna().any().any():
    raise ValueError("Missing values found in required event columns.")

# Normalize transfer types
df["transfer_type"] = (
    df["transfer_type"].astype(str).str.strip()
)

allowed_types = {
    "Transfer",
    "Loan",
    "Return from loan",
    "Draft",
}

unexpected_types = set(df["transfer_type"].unique()) - allowed_types

if unexpected_types:
    raise ValueError(f"Unexpected transfer types: {unexpected_types}")

# Convert financial values
for col in ["value_at_transfer", "transfer_fee"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

if df[["value_at_transfer", "transfer_fee"]].isna().any().any():
    raise ValueError("Invalid financial values found.")

# Preserve original order for deterministic sorting of same-day events.
df["_source_order"] = np.arange(len(df))

# Sort events chronologically per player.
df = df.sort_values(
    ["player_id", "transfer_date", "_source_order"],
    kind="stable"
).reset_index(drop=True)

print(f"Loaded events: {len(df):,}")
print(f"Unique players: {df['player_id'].nunique():,}")

# --------------------------------------------------
# 1. Classify event types
# --------------------------------------------------

is_transfer = df["transfer_type"].eq("Transfer")
is_loan = df["transfer_type"].eq("Loan")
is_loan_return = df["transfer_type"].eq("Return from loan")
is_draft = df["transfer_type"].eq("Draft")

# --------------------------------------------------
# 2. Cumulative historical event counts
# --------------------------------------------------

grouped = df.groupby("player_id", sort=False)

df["event_sequence"] = grouped.cumcount() + 1

df["cumulative_event_count"] = df["event_sequence"]

df["cumulative_permanent_transfer_count"] = (
    is_transfer.astype(int)
    .groupby(df["player_id"], sort=False)
    .cumsum()
)

df["cumulative_loan_count"] = (
    is_loan.astype(int)
    .groupby(df["player_id"], sort=False)
    .cumsum()
)

df["cumulative_loan_return_count"] = (
    is_loan_return.astype(int)
    .groupby(df["player_id"], sort=False)
    .cumsum()
)

df["cumulative_draft_count"] = (
    is_draft.astype(int)
    .groupby(df["player_id"], sort=False)
    .cumsum()
)

# --------------------------------------------------
# 3. Last known positive transfer fee
# --------------------------------------------------

# Zero fees are not interpreted as free transfers.
# Only positive fees attached to permanent transfers
# are considered known recorded fees.

known_fee = df["transfer_fee"].where(
    is_transfer & (df["transfer_fee"] > 0)
)

fee_date = df["transfer_date"].where(
    known_fee.notna()
)

df["last_known_positive_transfer_fee"] = (
    known_fee.groupby(df["player_id"], sort=False).ffill()
)

df["last_known_positive_fee_date"] = (
    fee_date.groupby(df["player_id"], sort=False).ffill()
)

# --------------------------------------------------
# 4. Last known positive value at transfer
# --------------------------------------------------

known_value = df["value_at_transfer"].where(
    is_transfer & (df["value_at_transfer"] > 0)
)

value_date = df["transfer_date"].where(
    known_value.notna()
)

df["last_known_positive_value_at_transfer"] = (
    known_value.groupby(df["player_id"], sort=False).ffill()
)

df["last_known_positive_value_date"] = (
    value_date.groupby(df["player_id"], sort=False).ffill()
)

# --------------------------------------------------
# 5. Event-date state
# --------------------------------------------------

# The latest event date is the point from which
# days-since-last-event will be calculated later,
# relative to each prediction date.

df["last_event_date"] = df["transfer_date"]

# Remove temporary sorting column
df = df.drop(columns=["_source_order"])

# --------------------------------------------------
# 6. Save event-level feature dataset
# --------------------------------------------------

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

df.to_csv(OUTPUT_PATH, index=False)

# --------------------------------------------------
# 7. Report
# --------------------------------------------------

print("\n--- TRANSFER FEATURE SUMMARY ---")

print(f"Event rows: {len(df):,}")
print(f"Unique players: {df['player_id'].nunique():,}")

print("\nEvent type counts:")
print(df["transfer_type"].value_counts())

print("\nCumulative event totals:")

latest_state = df.groupby("player_id").tail(1)

for column in [
    "cumulative_event_count",
    "cumulative_permanent_transfer_count",
    "cumulative_loan_count",
    "cumulative_loan_return_count",
    "cumulative_draft_count",
]:
    print(f"{column}: {latest_state[column].sum():,}")

print("\n--- KNOWN POSITIVE FINANCIAL VALUES ---")

print(
    "Events with a positive recorded transfer fee:",
    (known_fee.notna()).sum()
)

print(
    "Players with a known positive transfer fee:",
    df.loc[
        df["last_known_positive_transfer_fee"].notna(),
        "player_id"
    ].nunique()
)

print(
    "Events with a positive value at transfer:",
    known_value.notna().sum()
)

print(
    "Players with a known positive value at transfer:",
    df.loc[
        df["last_known_positive_value_at_transfer"].notna(),
        "player_id"
    ].nunique()
)

print("\n--- SAMPLE EVENT FEATURES ---")

sample_columns = [
    "player_id",
    "transfer_date",
    "transfer_type",
    "transfer_fee",
    "value_at_transfer",
    "cumulative_event_count",
    "cumulative_permanent_transfer_count",
    "cumulative_loan_count",
    "last_known_positive_transfer_fee",
    "last_known_positive_value_at_transfer",
]

print(
    df[sample_columns].head(10).to_string(index=False)
)

print("\nDate range:")
print(df["transfer_date"].min(), "to", df["transfer_date"].max())

print(f"\nSaved successfully: {OUTPUT_PATH}")
