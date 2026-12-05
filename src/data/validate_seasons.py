import re
import pandas as pd
from pathlib import Path

FILE_PATH = Path(
    "data/raw/transfermarkt/player_performances/player_performances.csv"
)


def parse_season(value):
    season = str(value).strip()

    # Format: 2023, 2024, 2025
    if re.fullmatch(r"\d{4}", season):
        year = int(season)
        return "calendar_year", year, year

    # Format: 08/09, 22/23, 99/00
    match = re.fullmatch(r"(\d{2})/(\d{2})", season)

    if match:
        start_short = int(match.group(1))
        end_short = int(match.group(2))

        # Convert two-digit years into four-digit years.
        start_year = (
            1900 + start_short if start_short >= 50
            else 2000 + start_short
        )
        end_year = start_year + 1

        if end_year % 100 != end_short:
            return "invalid_season", None, None

        return "football_season", start_year, end_year

    return "unrecognized", None, None


df = pd.read_csv(FILE_PATH, usecols=["season_name"])

counts = df["season_name"].value_counts().reset_index()
counts.columns = ["season_name", "record_count"]

parsed = counts["season_name"].apply(parse_season)

counts["season_type"] = parsed.apply(lambda x: x[0])
counts["start_year"] = parsed.apply(lambda x: x[1])
counts["end_year"] = parsed.apply(lambda x: x[2])

print("\n--- SEASON FORMAT SUMMARY ---")
print(counts["season_type"].value_counts())

print("\n--- ALL MAPPED SEASONS ---")
print(
    counts.sort_values(
        ["start_year", "season_name"],
        na_position="last"
    ).to_string(index=False)
)

print("\n--- UNRECOGNIZED OR INVALID LABELS ---")
print(
    counts[
        counts["season_type"].isin(["unrecognized", "invalid_season"])
    ].to_string(index=False)
)