
import pandas as pd
import numpy as np
from pathlib import Path


# ==================================================
# FILE PATHS
# ==================================================

BASE = Path("data")

SNAPSHOT_PATH = BASE / "interim/valuation_snapshots.csv"
PROFILE_PATH = BASE / "interim/player_profile_features.csv"
PERFORMANCE_PATH = BASE / "interim/performance_season_features.csv"
TRANSFER_PATH = BASE / "interim/transfer_event_features.csv"
INJURY_PATH = BASE / "interim/injury_events_clean.csv"

OUTPUT_ALL = BASE / "processed/training_dataset_all.csv"
OUTPUT_REGRESSION = BASE / "processed/training_dataset.csv"


# ==================================================
# 1. LOAD VALUATION SNAPSHOTS
# ==================================================

print("Loading valuation snapshots...")

data = pd.read_csv(
    SNAPSHOT_PATH,
    parse_dates=[
        "prediction_date",
        "current_value_date",
        "target_date",
    ],
)

data["player_id"] = data["player_id"].astype("int64")

data["current_value_is_zero"] = (
    data["current_market_value"] == 0
).astype("int8")

data["target_has_positive_value"] = (
    data["target_market_value"] > 0
).astype("int8")

print(f"Initial examples: {len(data):,}")


# ==================================================
# 2. PLAYER AGE
# ==================================================

print("\nJoining player birth dates...")

profiles = pd.read_csv(
    PROFILE_PATH,
    usecols=["player_id", "date_of_birth"],
    parse_dates=["date_of_birth"],
)

profiles["player_id"] = profiles["player_id"].astype("int64")

if profiles["player_id"].duplicated().any():
    raise ValueError("Duplicate player IDs in profile dataset.")

data = data.merge(
    profiles,
    on="player_id",
    how="left",
    validate="many_to_one",
)

# Calculate age at the historical prediction date.
data["age_years"] = (
    (data["prediction_date"] - data["date_of_birth"]).dt.days
    / 365.2425
)

# A birth date later than the prediction date is invalid.
data.loc[data["age_years"] < 0, "age_years"] = np.nan

data = data.drop(columns=["date_of_birth"])


# ==================================================
# 3. MOST RECENT AVAILABLE PERFORMANCE SEASON
# ==================================================

print("\nJoining historical performance features...")

performance = pd.read_csv(
    PERFORMANCE_PATH,
    parse_dates=["available_from"],
)

performance["player_id"] = (
    performance["player_id"].astype("int64")
)

# If different season formats have the same availability
# date, prefer the record with more source rows.
# Prefer football-season records when source-row counts tie.
performance["_season_priority"] = (
    performance["season_type"]
    .eq("football_season")
    .astype("int8")
)

performance = performance.sort_values(
    [
        "player_id",
        "available_from",
        "performance_rows",
        "_season_priority",
    ]
)

# Keep one record per player and availability date.
performance = performance.drop_duplicates(
    ["player_id", "available_from"],
    keep="last",
)

performance_columns = [
    "season_name",
    "season_type",
    "appearances",
    "squad_selections",
    "competition_count",
    "team_count",
    "goals",
    "assists",
    "own_goals",
    "yellow_cards",
    "red_cards",
    "penalty_goals",
    "minutes_known_sum",
    "minutes_played",
    "minutes_record_coverage",
    "minutes_complete",
    "goal_contributions",
    "goals_per_90",
    "assists_per_90",
    "goal_contributions_per_90",
]

performance = performance[
    [
        "player_id",
        "available_from",
        *performance_columns,
    ]
].copy()

performance = performance.rename(
    columns={
        "available_from": "last_season_available_from",
        **{
            col: f"last_season_{col}"
            for col in performance_columns
        },
    }
)

# merge_asof requires sorting by the date key globally.
left = data.sort_values(
    ["prediction_date", "player_id"]
)

right = performance.sort_values(
    ["last_season_available_from", "player_id"]
)

data = pd.merge_asof(
    left,
    right,
    left_on="prediction_date",
    right_on="last_season_available_from",
    by="player_id",
    direction="backward",
    allow_exact_matches=True,
)

data["days_since_last_season_available"] = (
    data["prediction_date"]
    - data["last_season_available_from"]
).dt.days


# ==================================================
# 4. HISTORICAL TRANSFER FEATURES
# ==================================================

print("\nJoining historical transfer features...")

transfers = pd.read_csv(
    TRANSFER_PATH,
    parse_dates=[
        "transfer_date",
        "last_known_positive_fee_date",
        "last_known_positive_value_date",
    ],
)

transfers["player_id"] = (
    transfers["player_id"].astype("int64")
)

# Keep the final event for each player-date.
# Its cumulative counts include every event on that date.
transfers = transfers.sort_values(
    ["player_id", "transfer_date", "event_sequence"]
)

transfers = transfers.drop_duplicates(
    ["player_id", "transfer_date"],
    keep="last",
)

transfer_columns = [
    "cumulative_event_count",
    "cumulative_permanent_transfer_count",
    "cumulative_loan_count",
    "cumulative_loan_return_count",
    "cumulative_draft_count",
    "last_known_positive_transfer_fee",
    "last_known_positive_fee_date",
    "last_known_positive_value_at_transfer",
    "last_known_positive_value_date",
]

transfers = transfers[
    [
        "player_id",
        "transfer_date",
        *transfer_columns,
    ]
].copy()

left = data.sort_values(
    ["prediction_date", "player_id"]
)

right = transfers.sort_values(
    ["transfer_date", "player_id"]
)

# Strictly exclude transfers occurring on the prediction date.
data = pd.merge_asof(
    left,
    right,
    left_on="prediction_date",
    right_on="transfer_date",
    by="player_id",
    direction="backward",
    allow_exact_matches=False,
)

data = data.rename(
    columns={
        "transfer_date": "last_transfer_event_date",
    }
)

# Time since the most recent historical transfer event.
data["days_since_last_transfer_event"] = (
    data["prediction_date"]
    - data["last_transfer_event_date"]
).dt.days

# Time since the last known positive transfer fee.
data["days_since_last_known_positive_fee"] = (
    data["prediction_date"]
    - data["last_known_positive_fee_date"]
).dt.days

# Time since the last known positive value at transfer.
data["days_since_last_known_positive_transfer_value"] = (
    data["prediction_date"]
    - data["last_known_positive_value_date"]
).dt.days

# Players without previous transfer events receive zero counts.
transfer_count_columns = [
    "cumulative_event_count",
    "cumulative_permanent_transfer_count",
    "cumulative_loan_count",
    "cumulative_loan_return_count",
    "cumulative_draft_count",
]

data[transfer_count_columns] = (
    data[transfer_count_columns].fillna(0)
)


# ==================================================
# 5. HISTORICAL INJURY FEATURES
# ==================================================

print("\nBuilding injury features as of each prediction date...")

injuries = pd.read_csv(
    INJURY_PATH,
    parse_dates=["from_date", "end_date"],
)

injuries["player_id"] = (
    injuries["player_id"].astype("int64")
)

for column in ["days_missed", "games_missed"]:
    injuries[column] = pd.to_numeric(
        injuries[column],
        errors="coerce",
    )

# Store each player's injury history in chronological order.
injury_groups = {}

for player_id, group in injuries.groupby(
    "player_id",
    sort=False,
):
    group = group.sort_values("from_date")

    injury_groups[int(player_id)] = {
        "starts": group["from_date"].to_numpy(
            dtype="datetime64[ns]"
        ),
        "ends": group["end_date"].to_numpy(
            dtype="datetime64[ns]"
        ),
        "days": group["days_missed"].fillna(0).to_numpy(
            dtype="float64"
        ),
        "games": group["games_missed"].fillna(0).to_numpy(
            dtype="float64"
        ),
    }


injury_features = {
    "previous_injury_count": [],
    "completed_injury_count": [],
    "completed_days_missed": [],
    "completed_games_missed": [],
    "active_known_injury_count": [],
    "active_injury_days_asof": [],
    "unknown_end_injury_count": [],
    "injuries_started_last_365d": [],
    "days_since_last_injury_start": [],
}


def append_empty_injury_features():
    """
    No previous injury records:
    - Counts and totals are zero.
    - Days since last injury start is missing because
      there is no previous injury date to calculate from.
    """
    for name, values in injury_features.items():
        if name == "days_since_last_injury_start":
            values.append(np.nan)
        else:
            values.append(0)


print(f"Calculating injury features for {len(data):,} examples...")

for row in data[
    ["player_id", "prediction_date"]
].itertuples(index=False):

    player_id = int(row.player_id)
    prediction_date = row.prediction_date.to_datetime64()

    history = injury_groups.get(player_id)

    # Player has no injury records at all.
    if history is None:
        append_empty_injury_features()
        continue

    starts = history["starts"]
    ends = history["ends"]
    days = history["days"]
    games = history["games"]

    # Only injury episodes that started strictly before
    # the prediction date are included.
    prior_count = np.searchsorted(
        starts,
        prediction_date,
        side="left",
    )

    # Player has injury records, but none began before
    # this particular prediction date.
    if prior_count == 0:
        append_empty_injury_features()
        continue

    prior_starts = starts[:prior_count]
    prior_ends = ends[:prior_count]
    prior_days = days[:prior_count]
    prior_games = games[:prior_count]

    known_end = ~np.isnat(prior_ends)

    # Injury is completed only when its end date is
    # strictly earlier than the prediction date.
    completed = (
        known_end
        & (prior_ends < prediction_date)
    )

    # Injury interval includes the prediction date.
    active = (
        known_end
        & (prior_ends >= prediction_date)
    )

    # Missing end date means the injury's status is unknown.
    unknown_end = ~known_end

    # Injuries that began in the preceding 365 days.
    recent_cutoff = (
        prediction_date - np.timedelta64(365, "D")
    )

    recent_count = np.sum(
        prior_starts >= recent_cutoff
    )

    # For active injuries, calculate elapsed days only
    # up to the prediction date. Never use eventual
    # full injury duration as a feature.
    active_days = (
        (
            prediction_date - prior_starts[active]
        ) / np.timedelta64(1, "D")
    ) + 1

    last_start = prior_starts[-1]

    injury_features["previous_injury_count"].append(
        prior_count
    )

    injury_features["completed_injury_count"].append(
        int(completed.sum())
    )

    injury_features["completed_days_missed"].append(
        prior_days[completed].sum()
    )

    injury_features["completed_games_missed"].append(
        prior_games[completed].sum()
    )

    injury_features["active_known_injury_count"].append(
        int(active.sum())
    )

    injury_features["active_injury_days_asof"].append(
        active_days.sum()
    )

    injury_features["unknown_end_injury_count"].append(
        int(unknown_end.sum())
    )

    injury_features["injuries_started_last_365d"].append(
        int(recent_count)
    )

    injury_features["days_since_last_injury_start"].append(
        int(
            (
                prediction_date - last_start
            ) / np.timedelta64(1, "D")
        )
    )


# Attach injury features to the main dataset.
for column, values in injury_features.items():
    data[column] = values


# ==================================================
# 6. HISTORY AVAILABILITY FLAGS
# ==================================================

data["has_performance_history"] = (
    data["last_season_available_from"].notna().astype("int8")
)

data["has_transfer_history"] = (
    data["last_transfer_event_date"].notna().astype("int8")
)

data["has_injury_history"] = (
    data["previous_injury_count"] > 0
).astype("int8")


# ==================================================
# 7. TEMPORAL VALIDATION
# ==================================================

print("\nValidating temporal cutoffs...")

# Current valuation must be on or before prediction date.
if not (
    data["current_value_date"] <= data["prediction_date"]
).all():
    raise ValueError("Current valuation leakage detected.")

# Target valuation must be after prediction date.
if not (
    data["target_date"] > data["prediction_date"]
).all():
    raise ValueError("Target valuation date is invalid.")

# Current valuation must be no more than 90 days old.
if not (
    data["current_value_age_days"].between(0, 90)
).all():
    raise ValueError("Current valuation age rule violated.")

# Performance must have been available by prediction date.
performance_matched = (
    data["last_season_available_from"].notna()
)

if not (
    data.loc[
        performance_matched,
        "last_season_available_from",
    ]
    <= data.loc[
        performance_matched,
        "prediction_date",
    ]
).all():
    raise ValueError("Future performance data leakage detected.")

# Transfer events must strictly precede prediction date.
transfer_matched = (
    data["last_transfer_event_date"].notna()
)

if not (
    data.loc[
        transfer_matched,
        "last_transfer_event_date",
    ]
    < data.loc[
        transfer_matched,
        "prediction_date",
    ]
).all():
    raise ValueError("Transfer history leakage detected.")

# Positive financial transfer information must also
# come from events before the prediction date.
for date_column in [
    "last_known_positive_fee_date",
    "last_known_positive_value_date",
]:
    matched = data[date_column].notna()

    if not (
        data.loc[matched, date_column]
        < data.loc[matched, "prediction_date"]
    ).all():
        raise ValueError(
            f"Future transfer financial information detected: {date_column}"
        )

# Injury start dates used in the history must precede
# the prediction date. This is enforced in the injury
# feature calculation using searchsorted(side='left').

print("All temporal validation checks passed.")


# ==================================================
# 8. SAVE COMPLETE SNAPSHOTS AND REGRESSION DATASET
# ==================================================

OUTPUT_ALL.parent.mkdir(
    parents=True,
    exist_ok=True,
)

# Keep all snapshots, including zero targets.
data = data.sort_values(
    ["prediction_date", "player_id"]
).reset_index(drop=True)

data.to_csv(
    OUTPUT_ALL,
    index=False,
)

# Regression dataset includes only positive future targets.
regression_data = data[
    data["target_market_value"] > 0
].copy()

regression_data.to_csv(
    OUTPUT_REGRESSION,
    index=False,
)


# ==================================================
# 9. FINAL REPORT
# ==================================================

print("\n" + "=" * 60)
print("TRANSFERIQ TRAINING DATASET SUMMARY")
print("=" * 60)

print(f"All historical examples: {len(data):,}")

print(
    "Positive target examples:",
    f"{len(regression_data):,}",
)

print(
    "Zero target examples:",
    int((data["target_market_value"] == 0).sum()),
)

print(
    "Unique players:",
    data["player_id"].nunique(),
)

print("\n--- FEATURE COVERAGE ---")

coverage_columns = [
    "age_years",
    "last_season_available_from",
    "has_performance_history",
    "has_transfer_history",
    "has_injury_history",
    "previous_injury_count",
]

for column in coverage_columns:
    print(
        f"{column}: "
        f"{data[column].notna().sum():,} non-missing"
    )

print("\n--- HISTORY COUNTS ---")

print(
    "Examples with performance:",
    int(data["has_performance_history"].sum()),
)

print(
    "Examples with transfer history:",
    int(data["has_transfer_history"].sum()),
)

print(
    "Examples with injury history:",
    int(data["has_injury_history"].sum()),
)

print("\n--- INJURY FEATURE CHECK ---")

print(
    "Missing days since last injury:",
    data["days_since_last_injury_start"].isna().sum(),
)

print(
    "Examples with no injury history:",
    int((data["has_injury_history"] == 0).sum()),
)

print("\n--- TRANSFER FEATURE CHECK ---")

print(
    "Missing days since last positive fee:",
    data["days_since_last_known_positive_fee"].isna().sum(),
)

print(
    "Missing days since last positive transfer value:",
    data["days_since_last_known_positive_transfer_value"].isna().sum(),
)

print("\n--- TARGET DISTRIBUTION ---")

print(
    regression_data["target_market_value"].describe()
)

print("\n--- FINAL DATASET SHAPES ---")

print("All snapshots:", data.shape)
print("Regression dataset:", regression_data.shape)

print("\nSaved:")
print(OUTPUT_ALL)
print(OUTPUT_REGRESSION)
