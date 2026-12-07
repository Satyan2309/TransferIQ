from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"

VALUATION_PATH = (
    DATA_DIR / "raw" / "transfermarkt" / "player_market_value"
    / "player_market_value.csv"
)
PROFILE_PATH = DATA_DIR / "interim" / "player_profile_features.csv"
PERFORMANCE_PATH = DATA_DIR / "interim" / "performance_season_features.csv"
TRANSFER_PATH = DATA_DIR / "interim" / "transfer_event_features.csv"


FEATURE_COLUMNS = [
    "log_current_market_value",
    "current_value_age_days",
    "current_value_is_zero",
    "age_years",
    "days_since_last_season_available",
    "last_season_appearances",
    "last_season_squad_selections",
    "last_season_competition_count",
    "last_season_team_count",
    "last_season_goals",
    "last_season_assists",
    "last_season_own_goals",
    "last_season_yellow_cards",
    "last_season_red_cards",
    "last_season_penalty_goals",
    "log_last_season_minutes_known_sum",
    "last_season_minutes_record_coverage",
    "last_season_minutes_complete",
    "last_season_goals_per_90",
    "last_season_assists_per_90",
    "last_season_goal_contributions_per_90",
    "has_performance_history",
    "cumulative_event_count",
    "cumulative_permanent_transfer_count",
    "cumulative_loan_count",
    "cumulative_loan_return_count",
    "cumulative_draft_count",
    "log_last_known_positive_transfer_fee",
    "log_last_known_positive_value_at_transfer",
    "days_since_last_transfer_event",
    "days_since_last_known_positive_fee",
    "days_since_last_known_positive_transfer_value",
    "has_transfer_history",
]


PERFORMANCE_SOURCE_TO_FEATURE = {
    "appearances": "last_season_appearances",
    "squad_selections": "last_season_squad_selections",
    "competition_count": "last_season_competition_count",
    "team_count": "last_season_team_count",
    "goals": "last_season_goals",
    "assists": "last_season_assists",
    "own_goals": "last_season_own_goals",
    "yellow_cards": "last_season_yellow_cards",
    "red_cards": "last_season_red_cards",
    "penalty_goals": "last_season_penalty_goals",
    "minutes_known_sum": "last_season_minutes_known_sum",
    "minutes_record_coverage": "last_season_minutes_record_coverage",
    "minutes_complete": "last_season_minutes_complete",
    "goals_per_90": "last_season_goals_per_90",
    "assists_per_90": "last_season_assists_per_90",
    "goal_contributions_per_90": "last_season_goal_contributions_per_90",
}


TRANSFER_COUNT_COLUMNS = [
    "cumulative_event_count",
    "cumulative_permanent_transfer_count",
    "cumulative_loan_count",
    "cumulative_loan_return_count",
    "cumulative_draft_count",
]


def _require_columns(
    dataframe: pd.DataFrame,
    required_columns: list[str],
    source_name: str,
) -> None:
    missing = sorted(set(required_columns) - set(dataframe.columns))

    if missing:
        raise ValueError(
            f"{source_name} is missing required columns: {missing}"
        )


def _days_between(
    later_date: pd.Timestamp,
    earlier_date: Any,
) -> float:
    if pd.isna(earlier_date):
        return np.nan

    return float((later_date - earlier_date).days)


@lru_cache(maxsize=1)
def _load_valuation_data() -> pd.DataFrame:
    df = pd.read_csv(
        VALUATION_PATH,
        usecols=["player_id", "date_unix", "value"],
    )

    df["date_unix"] = pd.to_datetime(
        df["date_unix"],
        errors="coerce",
    )
    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    df = df.dropna(subset=["player_id", "date_unix", "value"])

    if (df["value"] < 0).any():
        raise ValueError("Valuation data contains negative market values.")

    df = df.rename(
        columns={
            "date_unix": "valuation_date",
            "value": "market_value",
        }
    )

    if df.duplicated(["player_id", "valuation_date"]).any():
        raise ValueError(
            "Duplicate player/date valuations found in raw valuation data."
        )

    return df.sort_values(
        ["player_id", "valuation_date"]
    ).reset_index(drop=True)


@lru_cache(maxsize=1)
def _load_profile_data() -> pd.DataFrame:
    df = pd.read_csv(
        PROFILE_PATH,
        usecols=["player_id", "date_of_birth"],
    )

    df["date_of_birth"] = pd.to_datetime(
        df["date_of_birth"],
        errors="coerce",
    )

    return (
        df.drop_duplicates("player_id", keep="last")
        .set_index("player_id")
    )


@lru_cache(maxsize=1)
def _load_performance_data() -> pd.DataFrame:
    required = [
        "player_id",
        "season_type",
        "available_from",
        "performance_rows",
        *PERFORMANCE_SOURCE_TO_FEATURE.keys(),
    ]

    df = pd.read_csv(
        PERFORMANCE_PATH,
        usecols=required,
    )

    df["available_from"] = pd.to_datetime(
        df["available_from"],
        errors="coerce",
    )
    df["performance_rows"] = pd.to_numeric(
        df["performance_rows"],
        errors="coerce",
    )

    df["_season_priority"] = (
        df["season_type"].eq("football_season").astype("int8")
    )

    df = df.dropna(
        subset=["player_id", "available_from"]
    )

    # Match the ordering and duplicate-resolution logic used
    # when the original training dataset was constructed.
    df = df.sort_values(
        [
            "player_id",
            "available_from",
            "performance_rows",
            "_season_priority",
        ]
    )

    df = df.drop_duplicates(
        ["player_id", "available_from"],
        keep="last",
    )

    return df.reset_index(drop=True)


@lru_cache(maxsize=1)
def _load_transfer_data() -> pd.DataFrame:
    required = [
        "player_id",
        "transfer_date",
        "event_sequence",
        *TRANSFER_COUNT_COLUMNS,
        "last_known_positive_transfer_fee",
        "last_known_positive_fee_date",
        "last_known_positive_value_at_transfer",
        "last_known_positive_value_date",
    ]

    df = pd.read_csv(
        TRANSFER_PATH,
        usecols=required,
    )

    date_columns = [
        "transfer_date",
        "last_known_positive_fee_date",
        "last_known_positive_value_date",
    ]

    for column in date_columns:
        df[column] = pd.to_datetime(
            df[column],
            errors="coerce",
        )

    df["event_sequence"] = pd.to_numeric(
        df["event_sequence"],
        errors="coerce",
    )

    df = df.dropna(
        subset=["player_id", "transfer_date"]
    )

    # Match the training dataset's same-day event handling.
    df = df.sort_values(
        ["player_id", "transfer_date", "event_sequence"]
    )

    df = df.drop_duplicates(
        ["player_id", "transfer_date"],
        keep="last",
    )

    return df.reset_index(drop=True)


class FeatureService:
    """Build leakage-safe model features for one player and date."""

    def build_feature_row(
        self,
        player_id: int,
        prediction_date: str | pd.Timestamp,
    ) -> pd.DataFrame:
        try:
            player_id = int(player_id)
        except (TypeError, ValueError):
            raise ValueError("player_id must be a valid integer.")

        prediction_date = pd.to_datetime(
            prediction_date,
            errors="coerce",
        )

        if pd.isna(prediction_date):
            raise ValueError("prediction_date is not a valid date.")

        prediction_date = pd.Timestamp(prediction_date).normalize()

        raw_features: dict[str, Any] = {
            column: np.nan for column in FEATURE_COLUMNS
        }

        # --------------------------------------------------
        # 1. Current market valuation
        # --------------------------------------------------
        valuations = _load_valuation_data()
        player_valuations = valuations[
            valuations["player_id"] == player_id
        ]

        eligible_valuations = player_valuations[
            player_valuations["valuation_date"] <= prediction_date
        ]

        if eligible_valuations.empty:
            raise ValueError(
                f"No market valuation exists for player {player_id} "
                f"on or before {prediction_date.date()}."
            )

        current = eligible_valuations.iloc[-1]

        current_value = float(current["market_value"])
        current_value_age = _days_between(
            prediction_date,
            current["valuation_date"],
        )

        if current_value_age > 90:
            raise ValueError(
                f"The latest valuation is {int(current_value_age)} days old. "
                "The model requires a valuation no more than 90 days old."
            )

        raw_features["current_market_value"] = current_value
        raw_features["current_value_age_days"] = current_value_age
        raw_features["current_value_is_zero"] = int(
            current_value == 0
        )

        # --------------------------------------------------
        # 2. Player age
        # --------------------------------------------------
        profiles = _load_profile_data()

        if player_id in profiles.index:
            date_of_birth = profiles.loc[
                player_id, "date_of_birth"
            ]

            if pd.notna(date_of_birth):
                age = (
                    prediction_date - date_of_birth
                ).days / 365.2425

                if age >= 0:
                    raw_features["age_years"] = float(age)

        # --------------------------------------------------
        # 3. Latest eligible performance season
        # --------------------------------------------------
        performances = _load_performance_data()

        player_performances = performances[
            performances["player_id"] == player_id
        ]

        eligible_performances = player_performances[
            player_performances["available_from"] <= prediction_date
        ]

        if not eligible_performances.empty:
            performance = eligible_performances.iloc[-1]

            raw_features["days_since_last_season_available"] = (
                prediction_date - performance["available_from"]
            ).days

            for source_column, feature_column in (
                PERFORMANCE_SOURCE_TO_FEATURE.items()
            ):
                raw_features[feature_column] = performance[
                    source_column
                ]

            raw_features["has_performance_history"] = 1
        else:
            raw_features["has_performance_history"] = 0

        # --------------------------------------------------
        # 4. Latest eligible transfer state
        # --------------------------------------------------
        transfers = _load_transfer_data()

        player_transfers = transfers[
            transfers["player_id"] == player_id
        ]

        # Strictly earlier than prediction_date:
        # transfers on the prediction date are excluded.
        eligible_transfers = player_transfers[
            player_transfers["transfer_date"] < prediction_date
        ]

        if not eligible_transfers.empty:
            transfer = eligible_transfers.iloc[-1]

            for column in TRANSFER_COUNT_COLUMNS:
                value = pd.to_numeric(
                    pd.Series([transfer[column]]),
                    errors="coerce",
                ).iloc[0]

                raw_features[column] = (
                    0.0 if pd.isna(value) else float(value)
                )

            raw_features["days_since_last_transfer_event"] = (
                prediction_date - transfer["transfer_date"]
            ).days

            raw_features["last_known_positive_transfer_fee"] = (
                transfer["last_known_positive_transfer_fee"]
            )

            raw_features["last_known_positive_value_at_transfer"] = (
                transfer["last_known_positive_value_at_transfer"]
            )

            raw_features["days_since_last_known_positive_fee"] = (
                _days_between(
                    prediction_date,
                    transfer["last_known_positive_fee_date"],
                )
            )

            raw_features[
                "days_since_last_known_positive_transfer_value"
            ] = _days_between(
                prediction_date,
                transfer["last_known_positive_value_date"],
            )

            raw_features["has_transfer_history"] = 1

        else:
            for column in TRANSFER_COUNT_COLUMNS:
                raw_features[column] = 0.0

            raw_features["has_transfer_history"] = 0

        # --------------------------------------------------
        # 5. Apply the exact log1p transformations used
        #    during Experiment C training
        # --------------------------------------------------
        log_sources = {
            "log_current_market_value": "current_market_value",
            "log_last_season_minutes_known_sum": (
                "last_season_minutes_known_sum"
            ),
            "log_last_known_positive_transfer_fee": (
                "last_known_positive_transfer_fee"
            ),
            "log_last_known_positive_value_at_transfer": (
                "last_known_positive_value_at_transfer"
            ),
        }

        for feature_column, source_column in log_sources.items():
            value = raw_features.get(source_column, np.nan)

            if pd.isna(value):
                raw_features[feature_column] = np.nan
                continue

            value = float(value)

            if value < 0:
                raise ValueError(
                    f"Negative value encountered for {source_column}."
                )

            raw_features[feature_column] = float(np.log1p(value))

        # Preserve the model's exact feature order.
        feature_row = pd.DataFrame(
            [[raw_features[column] for column in FEATURE_COLUMNS]],
            columns=FEATURE_COLUMNS,
        )

        # Convert values to numeric and replace infinities.
        feature_row = feature_row.apply(
            pd.to_numeric,
            errors="coerce",
        )

        feature_row = feature_row.replace(
            [np.inf, -np.inf],
            np.nan,
        )

        return feature_row


feature_service = FeatureService()