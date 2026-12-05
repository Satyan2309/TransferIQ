
import pandas as pd
from pathlib import Path

file_path = Path(
    "data/raw/transfermarkt/player_performances/player_performances.csv"
)

df = pd.read_csv(file_path, usecols=["season_name"])

seasons = df["season_name"].dropna().astype(str).str.strip()

print("Unique seasons:", seasons.nunique())

print("\nMost common seasons:")
print(seasons.value_counts().head(20))

print("\nExample season names:")
print(seasons.drop_duplicates().head(40).tolist())
