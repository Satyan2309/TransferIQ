
import pandas as pd
from pathlib import Path

FILE_PATH = Path(
    "data/raw/transfermarkt/transfer_history/transfer_history.csv"
)

columns = [
    "player_id",
    "season_name",
    "transfer_date",
    "from_team_id",
    "to_team_id",
    "transfer_type",
    "value_at_transfer",
    "transfer_fee",
]

print("Loading transfer history...")

df = pd.read_csv(FILE_PATH, usecols=columns)

print(f"\nTotal transfer records: {len(df):,}")
print(f"Unique players: {df['player_id'].nunique():,}")

# Convert dates and numerical fields for inspection
df["transfer_date"] = pd.to_datetime(
    df["transfer_date"],
    errors="coerce"
)

for column in ["value_at_transfer", "transfer_fee"]:
    df[column] = pd.to_numeric(df[column], errors="coerce")

print("\n--- DATE RANGE ---")
print(df["transfer_date"].min())
print("to")
print(df["transfer_date"].max())

print("\n--- MISSING VALUES ---")
print(df.isna().sum())

print("\n--- TRANSFER TYPES ---")
print(df["transfer_type"].value_counts(dropna=False).head(20))

print("\n--- ZERO VALUE COUNTS ---")
print("Zero transfer fees:", (df["transfer_fee"] == 0).sum())
print("Zero values at transfer:", (df["value_at_transfer"] == 0).sum())

print("\n--- NUMERICAL SUMMARY ---")
print(df[["value_at_transfer", "transfer_fee"]].describe())

print("\n--- EXACT DUPLICATE RECORDS ---")
print(df.duplicated().sum())

print("\n--- LATEST 10 TRANSFERS ---")
print(
    df.sort_values("transfer_date", ascending=False)
    .head(10)
    .to_string(index=False)
)

print("\n--- SAMPLE TRANSFERS ---")
print(df.head(10).to_string(index=False))
