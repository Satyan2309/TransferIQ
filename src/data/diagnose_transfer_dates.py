
import pandas as pd
from pathlib import Path

FILE_PATH = Path(
    "data/raw/transfermarkt/transfer_history/transfer_history.csv"
)

df = pd.read_csv(FILE_PATH)

df["transfer_date"] = pd.to_datetime(
    df["transfer_date"],
    errors="coerce"
)

print("\n--- DATE QUALITY SUMMARY ---")

print("Total records:", len(df))
print("Missing or invalid dates:", df["transfer_date"].isna().sum())

print("\n--- RECORDS PER YEAR ---")

year_counts = (
    df["transfer_date"]
    .dt.year
    .value_counts()
    .sort_index()
)

print("\nYears before 1950:")
print(year_counts[year_counts.index < 1950].to_string())

print("\nYears after September 2025:")
print(
    year_counts[year_counts.index >= 2026].to_string()
)

print("\n--- EARLIEST 20 DATES ---")

print(
    df.sort_values("transfer_date")
    .head(20)
    .to_string(index=False)
)

print("\n--- LATEST 20 DATES ---")

print(
    df.sort_values("transfer_date", ascending=False)
    .head(20)
    .to_string(index=False)
)

print("\n--- RECORDS BEFORE 1950 ---")

print(
    df[df["transfer_date"].dt.year < 1950]
    .to_string(index=False)
)

print("\n--- RECORDS AFTER SEPTEMBER 2025 ---")

print(
    df[
        df["transfer_date"] > pd.Timestamp("2025-09-11")
    ]
    .sort_values("transfer_date")
    .head(30)
    .to_string(index=False)
)

print("\n--- DUPLICATE RECORDS ---")

duplicates = df[df.duplicated(keep=False)]

print("Rows belonging to duplicate groups:", len(duplicates))
print(duplicates.head(20).to_string(index=False))
