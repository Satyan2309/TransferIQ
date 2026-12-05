
import pandas as pd
from pathlib import Path

DATA_PATH = Path(
    "data/raw/transfermarkt/player_market_value/player_market_value.csv"
)

print("Loading market value dataset...")
df = pd.read_csv(DATA_PATH)

print("\n--- DATASET SHAPE ---")
print(f"Rows: {df.shape[0]:,}")
print(f"Columns: {df.shape[1]}")

print("\n--- COLUMN NAMES ---")
print(df.columns.tolist())

print("\n--- FIRST 5 RECORDS ---")
print(df.head())

print("\n--- DATA TYPES ---")
print(df.dtypes)

print("\n--- MISSING VALUES ---")
print(df.isnull().sum())

print("\n--- DUPLICATE ROWS ---")
print(df.duplicated().sum())

print("\n--- NUMERICAL SUMMARY ---")
print(df.describe())

print("\n--- UNIQUE PLAYERS ---")
print(df["player_id"].nunique())

print("\n--- DATE RANGE ---")
print(df["date_unix"].min(), "to", df["date_unix"].max())

print("\n--- MARKET VALUE DISTRIBUTION ---")
print(df["value"].describe())
