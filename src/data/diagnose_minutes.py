
import pandas as pd
from pathlib import Path

FILE_PATH = Path(
    "data/interim/performance_season_features.csv"
)

df = pd.read_csv(FILE_PATH)

missing = df["minutes_missing_rows"]
total = df["performance_rows"]

complete = missing == 0
partially_missing = (missing > 0) & (missing < total)
fully_missing = missing == total

print("\n--- MINUTES DATA QUALITY ---")

print(f"Total player-seasons: {len(df):,}")

print(
    f"Completely available: "
    f"{complete.sum():,}"
)

print(
    f"Partially missing: "
    f"{partially_missing.sum():,}"
)

print(
    f"Completely missing: "
    f"{fully_missing.sum():,}"
)

total_source_rows = total.sum()
missing_source_rows = missing.sum()
known_source_rows = total_source_rows - missing_source_rows

print("\n--- SOURCE RECORD COVERAGE ---")

print(f"Total source records: {total_source_rows:,}")
print(f"Records with missing minutes: {missing_source_rows:,}")
print(f"Records with known minutes: {known_source_rows:,}")

print(
    f"Missing percentage: "
    f"{missing_source_rows / total_source_rows * 100:.2f}%"
)

print("\n--- BY SEASON TYPE ---")

df["minutes_coverage"] = (
    (total - missing) / total
)

print(
    df.groupby("season_type").agg(
        player_seasons=("player_id", "size"),
        complete=("minutes_missing_rows", lambda x: (x == 0).sum()),
        partial=("minutes_missing_rows", lambda x: (
            (x > 0) & (x < df.loc[x.index, "performance_rows"])
        ).sum()),
        fully_missing=("minutes_missing_rows", lambda x: (
            x == df.loc[x.index, "performance_rows"]
        ).sum()),
        average_coverage=("minutes_coverage", "mean"),
    ).to_string()
)

print("\n--- EXAMPLES OF PARTIALLY MISSING RECORDS ---")

examples = df.loc[
    partially_missing,
    [
        "player_id",
        "season_name",
        "performance_rows",
        "minutes_missing_rows",
        "minutes_played",
    ]
].head(15)

print(examples.to_string(index=False))
