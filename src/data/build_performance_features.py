
import pandas as pd
import re
from pathlib import Path

RAW_PATH = Path(
    "data/raw/transfermarkt/player_performances/player_performances.csv"
)

OUTPUT_PATH = Path(
    "data/interim/performance_season_features.csv"
)


def parse_season(value):
    season = str(value).strip()

    if re.fullmatch(r"\d{4}", season):
        year = int(season)
        return "calendar_year", year, year

    match = re.fullmatch(r"(\d{2})/(\d{2})", season)

    if match:
        start_short = int(match.group(1))
        end_short = int(match.group(2))

        start_year = (
            1900 + start_short
            if start_short >= 50
            else 2000 + start_short
        )

        end_year = start_year + 1

        if end_year % 100 != end_short:
            return "invalid", None, None

        return "football_season", start_year, end_year

    return "invalid", None, None


print("Loading performance data...")

columns = [
    "player_id",
    "season_name",
    "competition_id",
    "team_id",
    "nb_in_group",
    "nb_on_pitch",
    "goals",
    "assists",
    "own_goals",
    "yellow_cards",
    "second_yellow_cards",
    "direct_red_cards",
    "penalty_goals",
    "minutes_played",
    "goals_conceded",
    "clean_sheets",
]

df = pd.read_csv(RAW_PATH, usecols=columns)

print(f"Raw records: {len(df):,}")

numeric_columns = [
    "nb_in_group",
    "nb_on_pitch",
    "goals",
    "assists",
    "own_goals",
    "yellow_cards",
    "second_yellow_cards",
    "direct_red_cards",
    "penalty_goals",
    "minutes_played",
    "goals_conceded",
    "clean_sheets",
]

for column in numeric_columns:
    df[column] = pd.to_numeric(df[column], errors="coerce")

# Parse seasons
parsed = df["season_name"].apply(parse_season)

df["season_type"] = parsed.apply(lambda x: x[0])
df["season_start_year"] = parsed.apply(lambda x: x[1])
df["season_end_year"] = parsed.apply(lambda x: x[2])

if (df["season_type"] == "invalid").any():
    raise ValueError("Invalid season labels detected.")

# Conservative availability date:
# January 1 after the season-ending year.
df["available_from"] = pd.to_datetime(
    (df["season_end_year"] + 1).astype(int).astype(str)
    + "-01-01"
)

df["red_cards"] = (
    df["second_yellow_cards"].fillna(0)
    + df["direct_red_cards"].fillna(0)
)

print("Aggregating player-season statistics...")

group_keys = [
    "player_id",
    "season_name",
    "season_type",
    "season_start_year",
    "season_end_year",
    "available_from",
]

grouped = df.groupby(group_keys, as_index=False)

features = grouped.agg(
    performance_rows=("player_id", "size"),

    competition_count=("competition_id", "nunique"),
    team_count=("team_id", "nunique"),

    appearances=("nb_on_pitch", "sum"),
    squad_selections=("nb_in_group", "sum"),

    goals=("goals", lambda x: x.sum(min_count=1)),
    assists=("assists", lambda x: x.sum(min_count=1)),
    own_goals=("own_goals", lambda x: x.sum(min_count=1)),

    yellow_cards=("yellow_cards", lambda x: x.sum(min_count=1)),
    red_cards=("red_cards", lambda x: x.sum(min_count=1)),
    penalty_goals=("penalty_goals", lambda x: x.sum(min_count=1)),

    minutes_missing_rows=(
        "minutes_played",
        lambda x: x.isna().sum()
    ),

    # Sum of all known minutes, even if some records are missing.
    minutes_known_sum=(
        "minutes_played",
        lambda x: x.sum(min_count=1)
    ),

    # Only considered complete when every source row has minutes.
    minutes_played=(
        "minutes_played",
        lambda x: x.sum() if x.notna().all() else float("nan")
    ),

    goals_conceded=(
        "goals_conceded",
        lambda x: x.sum(min_count=1)
    ),
    clean_sheets=(
        "clean_sheets",
        lambda x: x.sum(min_count=1)
    ),
)

# Coverage indicators
features["minutes_known_rows"] = (
    features["performance_rows"]
    - features["minutes_missing_rows"]
)

features["minutes_record_coverage"] = (
    features["minutes_known_rows"]
    / features["performance_rows"]
)

features["minutes_complete"] = (
    features["minutes_missing_rows"] == 0
)

# Derived performance metrics
features["goal_contributions"] = (
    features["goals"] + features["assists"]
)

# Per-90 features are calculated only when total minutes are complete.
valid_minutes = features["minutes_played"].where(
    features["minutes_complete"]
    & (features["minutes_played"] > 0)
)

features["goals_per_90"] = (
    features["goals"] * 90 / valid_minutes
)

features["assists_per_90"] = (
    features["assists"] * 90 / valid_minutes
)

features["goal_contributions_per_90"] = (
    features["goal_contributions"] * 90 / valid_minutes
)

features = features.sort_values(
    ["player_id", "available_from"]
).reset_index(drop=True)

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
features.to_csv(OUTPUT_PATH, index=False)

print("\n--- FINAL PERFORMANCE FEATURE SUMMARY ---")

print(f"Player-season rows: {len(features):,}")
print(f"Unique players: {features['player_id'].nunique():,}")

print("\nMinutes coverage:")
print(features["minutes_record_coverage"].describe())

print("\nComplete player-season minutes:")
print(features["minutes_complete"].sum())

print("\nPartial player-season minutes:")
print(
    (
        (features["minutes_known_rows"] > 0)
        & (~features["minutes_complete"])
    ).sum()
)

print("\nNo available minutes:")
print(features["minutes_known_sum"].isna().sum())

print("\nPer-90 feature availability:")
print(features["goal_contributions_per_90"].notna().sum())

print("\nSample records:")
print(features.head().to_string(index=False))

print(f"\nSaved: {OUTPUT_PATH}")
