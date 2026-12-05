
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

print("Loading updated injury dataset...")

columns = [
    "player_id",
    "season_name",
    "injury_reason",
    "from_date",
    "end_date",
    "days_missed",
    "games_missed",
]

df = pd.read_csv(INJURY_PATH, usecols=columns)

print(f"\nTotal injury records: {len(df):,}")
print(f"Unique players: {df['player_id'].nunique():,}")

# Parse dates
df["from_date"] = pd.to_datetime(
    df["from_date"], errors="coerce"
)

df["end_date"] = pd.to_datetime(
    df["end_date"], errors="coerce"
)

# Convert numerical columns
for col in ["days_missed", "games_missed"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# Get valuation observation end
valuations = pd.read_csv(
    VALUATION_PATH,
    usecols=["date_unix"]
)

valuations["date_unix"] = pd.to_datetime(
    valuations["date_unix"], errors="coerce"
)

valuation_end = valuations["date_unix"].max()

print("\n--- VALUATION OBSERVATION WINDOW ---")
print("Last valuation date:", valuation_end)

print("\n--- MISSING VALUES ---")
print(df.isna().sum())

print("\n--- INJURY DATE RANGE ---")
print("Start:", df["from_date"].min())
print("End:", df["end_date"].max())

print("\n--- RECORDS AFTER VALUATION WINDOW ---")
print(
    "Injury starts after valuation end:",
    (df["from_date"] > valuation_end).sum()
)

print(
    "Injury ends after valuation end:",
    (df["end_date"] > valuation_end).sum()
)

print("\n--- INVALID DATE RECORDS ---")
print(
    "End before start:",
    (df["end_date"] < df["from_date"]).sum()
)

print("\n--- DUPLICATE RECORDS ---")
print("Exact duplicates:", df.duplicated().sum())

print("\n--- NUMERICAL SUMMARY ---")
print(df[["days_missed", "games_missed"]].describe())

print("\n--- NEGATIVE VALUES ---")
print(
    "Negative days missed:",
    (df["days_missed"] < 0).sum()
)

print(
    "Negative games missed:",
    (df["games_missed"] < 0).sum()
)

# Compare reported days with date interval.
valid_interval = (
    df["from_date"].notna()
    & df["end_date"].notna()
    & (df["end_date"] >= df["from_date"])
)

df["calculated_interval_days"] = (
    df["end_date"] - df["from_date"]
).dt.days + 1

comparison = df.loc[
    valid_interval & df["days_missed"].notna()
].copy()

comparison["days_difference"] = (
    comparison["days_missed"]
    - comparison["calculated_interval_days"]
)

print("\n--- REPORTED DAYS VS DATE INTERVAL ---")
print(
    comparison["days_difference"]
    .describe()
)

print(
    "Exact matches:",
    (comparison["days_difference"] == 0).sum()
)

print(
    "Differences:",
    (comparison["days_difference"] != 0).sum()
)

print("\n--- MOST COMMON INJURY REASONS ---")
print(df["injury_reason"].value_counts().head(15))

print("\n--- SAMPLE RECORDS ---")
print(df.head(10).to_string(index=False))
