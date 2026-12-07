from __future__ import annotations

import json
import math
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from api.services.feature_service import _load_valuation_data


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
REPORTS_DIR = ROOT_DIR / "reports"

PLAYER_PROFILES_PATH = (
    DATA_DIR
    / "raw"
    / "transfermarkt"
    / "player_profiles"
    / "player_profiles.csv"
)
PERFORMANCE_PATH = DATA_DIR / "interim" / "performance_season_features.csv"
TRANSFER_PATH = DATA_DIR / "interim" / "transfer_event_features.csv"
INJURY_PATH = DATA_DIR / "interim" / "injury_events_clean.csv"

PROFILE_COLUMNS = [
    "player_id",
    "player_slug",
    "player_name",
    "player_image_url",
    "name_in_home_country",
    "date_of_birth",
    "place_of_birth",
    "country_of_birth",
    "height",
    "citizenship",
    "position",
    "main_position",
    "foot",
    "current_club_id",
    "current_club_name",
    "joined",
    "contract_expires",
    "player_agent_name",
    "on_loan_from_club_name",
]


def _clean_scalar(value: Any) -> Any:
    """Convert pandas/numpy scalars and non-finite floats into JSON-safe Python values."""
    if value is None:
        return None

    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            return None
        return value.date().isoformat()

    if isinstance(value, (float, np.floating)):
        fval = float(value)
        if not math.isfinite(fval):
            return None
        return fval

    if isinstance(value, (int, np.integer)):
        return int(value)

    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    if hasattr(value, "item"):
        return _clean_scalar(value.item())

    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None

    return value


def _serialize_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    records = df.to_dict(orient="records")
    return [
        {key: _clean_scalar(val) for key, val in row.items()}
        for row in records
    ]


def _normalize_main_position(main_pos: Any, pos: Any) -> str:
    text = f"{main_pos or ''} {pos or ''}".lower()
    if "goalkeeper" in text:
        return "Goalkeeper"
    if "defend" in text or "back" in text:
        return "Defender"
    if "midfield" in text:
        return "Midfield"
    if "attack" in text or "winger" in text or "striker" in text or "forward" in text:
        return "Attack"
    return "Other"


@lru_cache(maxsize=1)
def load_profiles_df() -> pd.DataFrame:
    if not PLAYER_PROFILES_PATH.exists():
        raise FileNotFoundError(f"Player profiles dataset not found: {PLAYER_PROFILES_PATH}")

    df = pd.read_csv(
        PLAYER_PROFILES_PATH,
        usecols=PROFILE_COLUMNS,
        low_memory=False,
    )
    df["player_id"] = pd.to_numeric(df["player_id"], errors="coerce")
    df = df.dropna(subset=["player_id", "player_name"]).copy()
    df["player_id"] = df["player_id"].astype(int)
    df = df.drop_duplicates(subset=["player_id"], keep="first").reset_index(drop=True)

    # Clean height using the same plausibility bounds as build_profile_features.py
    height = pd.to_numeric(df["height"], errors="coerce")
    height = height.where((height >= 100) & (height <= 230), np.nan)
    df["height"] = height

    # Clean foot placeholder
    df["foot"] = (
        df["foot"]
        .astype("string")
        .str.strip()
        .replace({"N/A": pd.NA, "": pd.NA, "nan": pd.NA})
    )

    dob = pd.to_datetime(df["date_of_birth"], errors="coerce")
    today_ts = pd.Timestamp(date.today())
    age_years = ((today_ts - dob).dt.days / 365.2425)
    df["age_years"] = age_years.where((age_years >= 14) & (age_years <= 55), np.nan)

    df["main_position_group"] = [
        _normalize_main_position(mp, p)
        for mp, p in zip(df["main_position"], df["position"])
    ]
    return df


@lru_cache(maxsize=1)
def _load_seasons_df() -> pd.DataFrame:
    cols = [
        "player_id",
        "season_name",
        "season_type",
        "season_start_year",
        "season_end_year",
        "available_from",
        "competition_count",
        "team_count",
        "appearances",
        "squad_selections",
        "goals",
        "assists",
        "own_goals",
        "yellow_cards",
        "red_cards",
        "penalty_goals",
        "minutes_played",
        "minutes_known_sum",
        "minutes_record_coverage",
        "goals_conceded",
        "clean_sheets",
        "goal_contributions",
        "goals_per_90",
        "assists_per_90",
        "goal_contributions_per_90",
    ]
    df = pd.read_csv(PERFORMANCE_PATH, usecols=cols, low_memory=False)
    df["player_id"] = pd.to_numeric(df["player_id"], errors="coerce")
    df = df.dropna(subset=["player_id"]).copy()
    df["player_id"] = df["player_id"].astype(int)
    df["season_end_year"] = pd.to_numeric(df["season_end_year"], errors="coerce").fillna(0).astype(int)
    df["available_from_dt"] = pd.to_datetime(df["available_from"], errors="coerce")
    return df


@lru_cache(maxsize=1)
def _load_transfers_df() -> pd.DataFrame:
    cols = [
        "player_id",
        "season_name",
        "transfer_date",
        "from_team_name",
        "to_team_name",
        "transfer_type",
        "value_at_transfer",
        "transfer_fee",
        "event_sequence",
    ]
    df = pd.read_csv(TRANSFER_PATH, usecols=cols, low_memory=False)
    df["player_id"] = pd.to_numeric(df["player_id"], errors="coerce")
    df = df.dropna(subset=["player_id"]).copy()
    df["player_id"] = df["player_id"].astype(int)
    df["transfer_date_dt"] = pd.to_datetime(df["transfer_date"], errors="coerce")
    return df


@lru_cache(maxsize=1)
def _load_injuries_df() -> pd.DataFrame:
    cols = [
        "player_id",
        "season_name",
        "injury_reason",
        "from_date",
        "end_date",
        "days_missed",
        "games_missed",
    ]
    df = pd.read_csv(INJURY_PATH, usecols=cols, low_memory=False)
    df["player_id"] = pd.to_numeric(df["player_id"], errors="coerce")
    df = df.dropna(subset=["player_id"]).copy()
    df["player_id"] = df["player_id"].astype(int)
    return df


@lru_cache(maxsize=1)
def _get_scouting_df() -> pd.DataFrame:
    profiles = load_profiles_df().copy()
    valuations = _load_valuation_data()
    seasons = _load_seasons_df()

    # Latest, first, and peak market valuations per player
    val_sorted = valuations.sort_values(["player_id", "valuation_date"])
    latest_val = (
        val_sorted.drop_duplicates(subset=["player_id"], keep="last")
        .reset_index(drop=True)
        .rename(
            columns={
                "market_value": "latest_market_value",
                "valuation_date": "latest_valuation_date",
            }
        )
    )
    val_agg = (
        val_sorted.groupby("player_id", as_index=False)
        .agg(
            peak_market_value=("market_value", "max"),
            first_market_value=("market_value", "first"),
            valuation_count=("market_value", "count"),
        )
    )
    # Previous valuation (second-to-last) for recent trend
    prev_val = (
        val_sorted.groupby("player_id", as_index=False)
        .nth(-2)
        .reset_index(drop=True)[["player_id", "market_value"]]
        .rename(columns={"market_value": "previous_market_value"})
    )

    # Representative latest season per player:
    # Prefer the most recent substantive season (>= 5 appearances and logged minutes)
    # so early partial season stubs (e.g. 25/26 with 2 apps and NaN minutes)
    # don't hide a player's full latest season on radar & gauges.
    # Use drop_duplicates(keep="last") instead of groupby.last() to prevent
    # pandas from pulling non-NaN columns from earlier seasons!
    seasons_sorted = seasons.assign(
        _is_football=seasons["season_type"].eq("football_season").astype(int),
        _is_substantive=(
            (seasons["appearances"].fillna(0) >= 5)
            & (seasons["minutes_known_sum"].fillna(0) > 0)
        ).astype(int),
    ).sort_values(
        [
            "player_id",
            "_is_substantive",
            "season_end_year",
            "available_from_dt",
            "_is_football",
            "appearances",
        ]
    )
    latest_season = (
        seasons_sorted.drop_duplicates(subset=["player_id"], keep="last")
        .reset_index(drop=True)
        .rename(columns={"season_name": "latest_season_name"})
    )[
        [
            "player_id",
            "latest_season_name",
            "season_end_year",
            "appearances",
            "squad_selections",
            "competition_count",
            "team_count",
            "goals",
            "assists",
            "yellow_cards",
            "red_cards",
            "minutes_played",
            "minutes_known_sum",
            "minutes_record_coverage",
            "goals_conceded",
            "clean_sheets",
            "goal_contributions",
            "goals_per_90",
            "assists_per_90",
            "goal_contributions_per_90",
        ]
    ]

    merged = (
        profiles.merge(latest_val, on="player_id", how="left")
        .merge(val_agg, on="player_id", how="left")
        .merge(prev_val, on="player_id", how="left")
        .merge(latest_season, on="player_id", how="left")
    )

    # Recent valuation delta %
    prev = merged["previous_market_value"]
    curr = merged["latest_market_value"]
    merged["recent_value_change_pct"] = np.where(
        (prev > 0) & curr.notna(),
        ((curr - prev) / prev) * 100.0,
        np.nan,
    )

    # Per-match fallback rates when minutes_record_coverage < 1.0 (goals_per_90 is NaN)
    apps_safe = merged["appearances"].where(merged["appearances"] > 0, np.nan)
    merged["goals_per_app"] = merged["goals"] / apps_safe
    merged["assists_per_app"] = merged["assists"] / apps_safe
    merged["gc_per_app"] = merged["goal_contributions"] / apps_safe

    # Position-relative percentile ranks for radar traits (0..100)
    merged["pct_appearances"] = (
        merged.groupby("main_position_group")["appearances"].rank(pct=True) * 100.0
    ).fillna(0.0)
    merged["pct_minutes"] = (
        merged.groupby("main_position_group")["minutes_known_sum"].rank(pct=True) * 100.0
    ).fillna(0.0)

    pct_g90 = merged.groupby("main_position_group")["goals_per_90"].rank(pct=True) * 100.0
    pct_gapp = merged.groupby("main_position_group")["goals_per_app"].rank(pct=True) * 100.0
    merged["pct_goals_90"] = pct_g90.fillna(pct_gapp).fillna(0.0)

    pct_a90 = merged.groupby("main_position_group")["assists_per_90"].rank(pct=True) * 100.0
    pct_aapp = merged.groupby("main_position_group")["assists_per_app"].rank(pct=True) * 100.0
    merged["pct_assists_90"] = pct_a90.fillna(pct_aapp).fillna(0.0)

    pct_gc90 = merged.groupby("main_position_group")["goal_contributions_per_90"].rank(pct=True) * 100.0
    pct_gcapp = merged.groupby("main_position_group")["gc_per_app"].rank(pct=True) * 100.0
    merged["pct_gc_90"] = pct_gc90.fillna(pct_gcapp).fillna(0.0)
    merged["pct_clean_sheets"] = (
        merged.groupby("main_position_group")["clean_sheets"].rank(pct=True) * 100.0
    ).fillna(0.0)
    merged["pct_market_value"] = (
        merged.groupby("main_position_group")["latest_market_value"].rank(pct=True) * 100.0
    ).fillna(0.0)
    merged["pct_competitions"] = (
        merged.groupby("main_position_group")["competition_count"].rank(pct=True) * 100.0
    ).fillna(0.0)

    # Composite scouting score (0..100)
    is_gk = merged["main_position_group"] == "Goalkeeper"
    is_def = merged["main_position_group"] == "Defender"
    outfield_score = (
        0.25 * merged["pct_gc_90"]
        + 0.20 * merged["pct_minutes"]
        + 0.20 * merged["pct_appearances"]
        + 0.15 * merged["pct_assists_90"]
        + 0.20 * merged["pct_market_value"]
    )
    defender_score = (
        0.30 * merged["pct_minutes"]
        + 0.25 * merged["pct_appearances"]
        + 0.25 * merged["pct_market_value"]
        + 0.10 * merged["pct_competitions"]
        + 0.10 * merged["pct_gc_90"]
    )
    gk_score = (
        0.30 * merged["pct_clean_sheets"]
        + 0.25 * merged["pct_minutes"]
        + 0.25 * merged["pct_appearances"]
        + 0.20 * merged["pct_market_value"]
    )
    merged["scouting_score"] = np.where(
        is_gk,
        gk_score,
        np.where(is_def, defender_score, outfield_score),
    ).round(1)

    return merged


def _build_radar_traits(row: pd.Series) -> list[dict[str, Any]]:
    pos_group = row.get("main_position_group") or "Other"
    if pos_group == "Goalkeeper":
        appearances = _clean_scalar(row.get("appearances")) or 0
        squad = _clean_scalar(row.get("squad_selections")) or 0
        start_rate = min(100.0, (appearances / squad) * 100.0) if squad > 0 else 0.0
        coverage = (_clean_scalar(row.get("minutes_record_coverage")) or 0.0) * 100.0
        return [
            {
                "trait": "Clean Sheets",
                "score": round(float(_clean_scalar(row.get("pct_clean_sheets")) or 0.0), 1),
                "raw": f"{int(_clean_scalar(row.get('clean_sheets')) or 0)}",
            },
            {
                "trait": "Minutes",
                "score": round(float(_clean_scalar(row.get("pct_minutes")) or 0.0), 1),
                "raw": f"{int(_clean_scalar(row.get('minutes_known_sum')) or 0):,}m",
            },
            {
                "trait": "Appearances",
                "score": round(float(_clean_scalar(row.get("pct_appearances")) or 0.0), 1),
                "raw": f"{int(appearances)}",
            },
            {
                "trait": "Market Tier",
                "score": round(float(_clean_scalar(row.get("pct_market_value")) or 0.0), 1),
                "raw": f"#{int(round(float(_clean_scalar(row.get('pct_market_value')) or 0.0)))}%",
            },
            {
                "trait": "Squad Role",
                "score": round(start_rate, 1),
                "raw": f"{round(start_rate)}%",
            },
            {
                "trait": "Data Coverage",
                "score": round(min(100.0, coverage), 1),
                "raw": f"{round(coverage)}%",
            },
        ]

    appearances = _clean_scalar(row.get("appearances")) or 0
    squad = _clean_scalar(row.get("squad_selections")) or 0
    start_rate = min(100.0, (appearances / squad) * 100.0) if squad > 0 else 0.0
    mins = int(_clean_scalar(row.get("minutes_known_sum")) or 0)

    g90 = _clean_scalar(row.get("goals_per_90"))
    a90 = _clean_scalar(row.get("assists_per_90"))
    gc90 = _clean_scalar(row.get("goal_contributions_per_90"))
    g_app = _clean_scalar(row.get("goals_per_app"))
    a_app = _clean_scalar(row.get("assists_per_app"))
    gc_app = _clean_scalar(row.get("gc_per_app"))

    if pos_group == "Defender":
        mkt_pct = float(_clean_scalar(row.get("pct_market_value")) or 0.0)
        comp_pct = float(_clean_scalar(row.get("pct_competitions")) or 0.0)
        comps = int(_clean_scalar(row.get("competition_count")) or 0)
        return [
            {
                "trait": "Minutes",
                "score": round(float(_clean_scalar(row.get("pct_minutes")) or 0.0), 1),
                "raw": f"{mins:,}m" if mins > 0 else "0m",
            },
            {
                "trait": "Appearances",
                "score": round(float(_clean_scalar(row.get("pct_appearances")) or 0.0), 1),
                "raw": f"{int(appearances)}",
            },
            {
                "trait": "Squad Role",
                "score": round(start_rate, 1),
                "raw": f"{round(start_rate)}%",
            },
            {
                "trait": "Competitions",
                "score": round(comp_pct, 1),
                "raw": f"{comps} comp" if comps == 1 else f"{comps} comps",
            },
            {
                "trait": "Market Tier",
                "score": round(mkt_pct, 1),
                "raw": f"{round(mkt_pct)}th pct",
            },
            {
                "trait": "G+A / 90" if gc90 is not None else "G+A / Match",
                "score": round(float(_clean_scalar(row.get("pct_gc_90")) or 0.0), 1),
                "raw": f"{(gc90 if gc90 is not None else (gc_app or 0.0)):.2f}",
            },
        ]

    return [
        {
            "trait": "Goals / 90" if g90 is not None else "Goals / Match",
            "score": round(float(_clean_scalar(row.get("pct_goals_90")) or 0.0), 1),
            "raw": f"{(g90 if g90 is not None else (g_app or 0.0)):.2f}",
        },
        {
            "trait": "Assists / 90" if a90 is not None else "Assists / Match",
            "score": round(float(_clean_scalar(row.get("pct_assists_90")) or 0.0), 1),
            "raw": f"{(a90 if a90 is not None else (a_app or 0.0)):.2f}",
        },
        {
            "trait": "Involvement / 90" if gc90 is not None else "Contrib / Match",
            "score": round(float(_clean_scalar(row.get("pct_gc_90")) or 0.0), 1),
            "raw": f"{(gc90 if gc90 is not None else (gc_app or 0.0)):.2f}",
        },
        {
            "trait": "Minutes",
            "score": round(float(_clean_scalar(row.get("pct_minutes")) or 0.0), 1),
            "raw": f"{mins:,}m" if mins > 0 else "0m",
        },
        {
            "trait": "Appearances",
            "score": round(float(_clean_scalar(row.get("pct_appearances")) or 0.0), 1),
            "raw": f"{int(appearances)}",
        },
        {
            "trait": "Squad Role",
            "score": round(start_rate, 1),
            "raw": f"{round(start_rate)}%",
        },
    ]


class AnalyticsService:
    """Provides rich player, scouting, club hub, and model evaluation data."""

    def get_player_details(self, player_id: int) -> dict[str, Any]:
        scouting = _get_scouting_df()
        match = scouting[scouting["player_id"] == player_id]
        if match.empty:
            raise ValueError(f"Player {player_id} not found.")

        row = match.iloc[0]
        profile = {
            col: _clean_scalar(row.get(col))
            for col in [
                *PROFILE_COLUMNS,
                "age_years",
                "main_position_group",
                "scouting_score",
                "latest_season_name",
                "latest_market_value",
                "latest_valuation_date",
                "recent_value_change_pct",
            ]
        }

        # Valuation history
        valuations = _load_valuation_data()
        p_vals = valuations[valuations["player_id"] == player_id].sort_values("valuation_date")

        today_ts = pd.Timestamp(date.today())
        eligible_dates = p_vals[p_vals["valuation_date"] <= today_ts]["valuation_date"]
        latest_valid_date = (
            eligible_dates.iloc[-1].date().isoformat()
            if not eligible_dates.empty
            else None
        )

        # Pick up to 4 spaced preset dates from actual valuation snapshots
        preset_dates: list[str] = []
        if not eligible_dates.empty:
            iso_dates = [d.date().isoformat() for d in eligible_dates]
            if len(iso_dates) <= 4:
                preset_dates = iso_dates
            else:
                idxs = sorted({0, len(iso_dates) // 3, (2 * len(iso_dates)) // 3, len(iso_dates) - 1})
                preset_dates = [iso_dates[i] for i in idxs]

        profile["suggested_prediction_date"] = latest_valid_date
        profile["preset_prediction_dates"] = preset_dates

        valuation_history = [
            {
                "date": d.date().isoformat(),
                "year": int(d.year),
                "market_value": float(v),
            }
            for d, v in zip(p_vals["valuation_date"], p_vals["market_value"])
        ]

        if not p_vals.empty:
            highest_idx = p_vals["market_value"].idxmax()
            lowest_idx = p_vals["market_value"].idxmin()
            first_val = float(p_vals.iloc[0]["market_value"])
            curr_val = float(p_vals.iloc[-1]["market_value"])
            highest_val = float(p_vals.loc[highest_idx, "market_value"])
            highest_date = p_vals.loc[highest_idx, "valuation_date"].date().isoformat()
            lowest_val = float(p_vals.loc[lowest_idx, "market_value"])
            lowest_date = p_vals.loc[lowest_idx, "valuation_date"].date().isoformat()
            growth_pct = (
                round(((curr_val - first_val) / first_val) * 100.0, 1)
                if first_val > 0
                else None
            )
            valuation_summary = {
                "current_value": curr_val,
                "latest_valuation_date": p_vals.iloc[-1]["valuation_date"].date().isoformat(),
                "highest_value": highest_val,
                "highest_value_date": highest_date,
                "lowest_value": lowest_val,
                "lowest_value_date": lowest_date,
                "growth_pct": growth_pct,
                "total_snapshots": int(len(p_vals)),
            }
        else:
            valuation_summary = {
                "current_value": None,
                "latest_valuation_date": None,
                "highest_value": None,
                "highest_value_date": None,
                "lowest_value": None,
                "lowest_value_date": None,
                "growth_pct": None,
                "total_snapshots": 0,
            }

        # Season-by-season performance
        seasons = _load_seasons_df()
        p_seasons = (
            seasons[seasons["player_id"] == player_id]
            .sort_values(["season_end_year", "available_from_dt"], ascending=[False, False])
            .drop(columns=["player_id", "available_from_dt"])
        )
        seasons_list = _serialize_records(p_seasons)

        # Representative season gauges (Image 4 style)
        appearances = _clean_scalar(row.get("appearances")) or 0
        squad = _clean_scalar(row.get("squad_selections")) or 0
        mins_logged = int(_clean_scalar(row.get("minutes_known_sum")) or 0)
        minutes_cov = (_clean_scalar(row.get("minutes_record_coverage")) or 0.0) * 100.0
        appearance_rate = min(100.0, (appearances / squad) * 100.0) if squad > 0 else 0.0
        pos_group = row.get("main_position_group")

        if pos_group == "Goalkeeper":
            clean_sheets = _clean_scalar(row.get("clean_sheets")) or 0
            third_pct = min(100.0, (clean_sheets / appearances) * 100.0) if appearances > 0 else 0.0
            third_label = "Clean Sheet Rate"
            third_sub = row.get("latest_season_name") or "Latest season"
        elif pos_group == "Defender":
            third_pct = float(_clean_scalar(row.get("pct_market_value")) or 0.0)
            third_label = "Defender Value Tier"
            third_sub = f"vs {pos_group} peers"
        else:
            gc = _clean_scalar(row.get("goal_contributions")) or 0
            third_pct = min(100.0, (gc / appearances) * 100.0) if appearances > 0 else 0.0
            third_label = "Contribution / Match"
            third_sub = row.get("latest_season_name") or "Latest season"

        gauges = [
            {
                "label": "Appearance Rate",
                "value": round(appearance_rate, 1),
                "subtitle": f"{int(appearances)} / {int(squad)} squads" if squad else "No squad data",
            },
            {
                "label": "Minutes Coverage",
                "value": round(min(100.0, minutes_cov), 1),
                "subtitle": f"{mins_logged:,} mins logged" if mins_logged > 0 else "No mins logged",
            },
            {
                "label": third_label,
                "value": round(third_pct, 1),
                "subtitle": third_sub,
            },
        ]

        # Match latest_season object in response to the representative season used by radar/gauges
        rep_season_name = _clean_scalar(row.get("latest_season_name"))
        rep_season = next(
            (s for s in seasons_list if s.get("season_name") == rep_season_name),
            seasons_list[0] if seasons_list else None,
        )

        # Transfer history
        transfers = _load_transfers_df()
        p_transfers = (
            transfers[transfers["player_id"] == player_id]
            .sort_values(["transfer_date_dt", "event_sequence"], ascending=[False, False])
            .drop(columns=["player_id", "transfer_date_dt", "event_sequence"])
        )
        transfers_list = _serialize_records(p_transfers)

        # Injury history
        injuries = _load_injuries_df()
        p_injuries = (
            injuries[injuries["player_id"] == player_id]
            .sort_values("from_date", ascending=False)
            .drop(columns=["player_id"])
        )
        injuries_list = _serialize_records(p_injuries)

        return {
            "profile": profile,
            "valuation_summary": valuation_summary,
            "valuation_history": valuation_history,
            "radar_traits": _build_radar_traits(row),
            "gauges": gauges,
            "latest_season": rep_season,
            "seasons": seasons_list,
            "transfers": transfers_list,
            "injuries": injuries_list,
        }

    def explore_players(
        self,
        q: str | None = None,
        main_position: str | None = None,
        club: str | None = None,
        citizenship: str | None = None,
        foot: str | None = None,
        min_age: float | None = None,
        max_age: float | None = None,
        min_value: float | None = None,
        max_value: float | None = None,
        min_appearances: int | None = None,
        min_goals_per_90: float | None = None,
        min_assists_per_90: float | None = None,
        exclude_retired: bool = True,
        sort_by: str = "latest_market_value",
        sort_order: str = "desc",
        page: int = 1,
        limit: int = 20,
    ) -> dict[str, Any]:
        df = _get_scouting_df()

        # Facets from the full active pool
        active_pool = df[df["current_club_name"].fillna("") != "Retired"]
        top_clubs = (
            active_pool.dropna(subset=["current_club_name", "latest_market_value"])
            .groupby("current_club_name")["latest_market_value"]
            .sum()
            .sort_values(ascending=False)
            .head(40)
            .index.tolist()
        )
        positions = ["Goalkeeper", "Defender", "Midfield", "Attack"]

        filtered = df
        if exclude_retired:
            filtered = filtered[filtered["current_club_name"].fillna("") != "Retired"]

        if q and q.strip():
            term = q.strip()
            mask = (
                filtered["player_name"].str.contains(term, case=False, regex=False, na=False)
                | filtered["current_club_name"].str.contains(term, case=False, regex=False, na=False)
                | filtered["citizenship"].str.contains(term, case=False, regex=False, na=False)
            )
            filtered = filtered[mask]

        if main_position and main_position != "All":
            filtered = filtered[filtered["main_position_group"] == main_position]

        if club and club != "All":
            filtered = filtered[
                filtered["current_club_name"].str.contains(club.strip(), case=False, regex=False, na=False)
            ]

        if citizenship and citizenship.strip():
            filtered = filtered[
                filtered["citizenship"].str.contains(citizenship.strip(), case=False, regex=False, na=False)
            ]

        if foot and foot != "All":
            filtered = filtered[filtered["foot"].str.lower() == foot.lower()]

        if min_age is not None:
            filtered = filtered[filtered["age_years"] >= min_age]
        if max_age is not None:
            filtered = filtered[filtered["age_years"] <= max_age]
        if min_value is not None:
            filtered = filtered[filtered["latest_market_value"] >= min_value]
        if max_value is not None:
            filtered = filtered[filtered["latest_market_value"] <= max_value]
        if min_appearances is not None:
            filtered = filtered[filtered["appearances"] >= min_appearances]
        if min_goals_per_90 is not None:
            filtered = filtered[filtered["goals_per_90"] >= min_goals_per_90]
        if min_assists_per_90 is not None:
            filtered = filtered[filtered["assists_per_90"] >= min_assists_per_90]

        allowed_sorts = {
            "latest_market_value",
            "scouting_score",
            "age_years",
            "appearances",
            "minutes_known_sum",
            "goals",
            "assists",
            "goals_per_90",
            "assists_per_90",
            "goal_contributions_per_90",
            "player_name",
        }
        sort_col = sort_by if sort_by in allowed_sorts else "latest_market_value"
        ascending = sort_order.lower() == "asc"

        filtered = filtered.sort_values(
            by=sort_col,
            ascending=ascending,
            na_position="last",
        )

        total = int(len(filtered))
        total_pages = max(1, math.ceil(total / limit))
        safe_page = min(max(1, page), total_pages)
        start = (safe_page - 1) * limit
        page_df = filtered.iloc[start : start + limit]

        display_cols = [
            "player_id",
            "player_name",
            "player_image_url",
            "current_club_name",
            "position",
            "main_position",
            "main_position_group",
            "age_years",
            "citizenship",
            "foot",
            "height",
            "contract_expires",
            "latest_market_value",
            "latest_valuation_date",
            "peak_market_value",
            "recent_value_change_pct",
            "latest_season_name",
            "appearances",
            "minutes_known_sum",
            "goals",
            "assists",
            "goals_per_90",
            "assists_per_90",
            "goal_contributions_per_90",
            "clean_sheets",
            "scouting_score",
        ]

        items = []
        for _, r in page_df.iterrows():
            item = {col: _clean_scalar(r.get(col)) for col in display_cols}
            item["radar_traits"] = _build_radar_traits(r)
            items.append(item)

        return {
            "items": items,
            "total": total,
            "page": safe_page,
            "limit": limit,
            "total_pages": total_pages,
            "facets": {
                "positions": positions,
                "top_clubs": top_clubs,
            },
        }

    def get_club_hub(self, club_name: str | None = None) -> dict[str, Any]:
        df = _get_scouting_df()
        valuations = _load_valuation_data()
        model_meta = self.get_model_analytics()

        active = df[
            (df["current_club_name"].fillna("") != "Retired")
            & (df["latest_market_value"].fillna(0) > 0)
        ].copy()

        # Top 40 clubs by total latest squad market value
        club_totals = (
            active.dropna(subset=["current_club_name"])
            .groupby("current_club_name", as_index=False)
            .agg(
                total_value=("latest_market_value", "sum"),
                player_count=("player_id", "count"),
            )
            .sort_values("total_value", ascending=False)
            .head(40)
        )
        available_clubs = [
            {
                "club_name": r["current_club_name"],
                "total_value": float(r["total_value"]),
                "player_count": int(r["player_count"]),
            }
            for _, r in club_totals.iterrows()
        ]

        selected_club = club_name.strip() if club_name and club_name.strip() else None
        if selected_club and selected_club.lower() in {"all", "all clubs", "global market"}:
            selected_club = None

        if selected_club:
            scope = active[active["current_club_name"] == selected_club].copy()
            if scope.empty:
                scope = active[
                    active["current_club_name"].str.contains(selected_club, case=False, regex=False, na=False)
                ].copy()
            scope_label = selected_club
        else:
            scope = active
            scope_label = "Global Market"

        # KPIs
        total_value = float(scope["latest_market_value"].sum()) if not scope.empty else 0.0
        players_tracked = int(len(scope))
        avg_value = (total_value / players_tracked) if players_tracked else 0.0
        avg_age = float(scope["age_years"].mean()) if not scope.empty and scope["age_years"].notna().any() else None

        # Expiring contracts (within 2025-2027 window or marked soon)
        expiring_mask = scope["contract_expires"].astype(str).str.slice(0, 4).isin(["2025", "2026"])
        expiring_count = int(expiring_mask.sum())

        rolling_summary = model_meta.get("rolling_summary", [])
        exp_c_summary = next((m for m in rolling_summary if m.get("model") == "experiment_c"), {})

        # Historical market value trend for this scope (by year from 2016 onward)
        if selected_club:
            trend_ids = set(scope["player_id"].tolist())
        else:
            trend_ids = set(
                scope.sort_values("latest_market_value", ascending=False)
                .head(250)["player_id"]
                .tolist()
            )

        trend_vals = valuations[valuations["player_id"].isin(trend_ids)].copy()
        trend_vals["year"] = trend_vals["valuation_date"].dt.year
        trend_vals = trend_vals[trend_vals["year"] >= 2016]
        yearly_latest = (
            trend_vals.sort_values("valuation_date")
            .drop_duplicates(subset=["year", "player_id"], keep="last")
            .groupby("year", as_index=False)
            .agg(
                total_value=("market_value", "sum"),
                avg_value=("market_value", "mean"),
                players=("player_id", "count"),
            )
            .sort_values("year")
        )
        market_trend = [
            {
                "year": str(int(r["year"])),
                "total_value": round(float(r["total_value"]), 0),
                "avg_value": round(float(r["avg_value"]), 0),
                "players": int(r["players"]),
            }
            for _, r in yearly_latest.iterrows()
        ]

        # Real AI Intelligence Feed alerts
        alerts: list[dict[str, Any]] = []
        risers = scope.dropna(subset=["recent_value_change_pct"]).sort_values(
            ["recent_value_change_pct", "latest_market_value"], ascending=[False, False]
        )
        if not risers.empty:
            top_riser = risers.iloc[0]
            alerts.append(
                {
                    "type": "VALUATION SURGE",
                    "color": "green",
                    "player_id": int(top_riser["player_id"]),
                    "title": f"{top_riser['player_name']} (+{top_riser['recent_value_change_pct']:.1f}%)",
                    "description": (
                        f"Market value climbed to €{top_riser['latest_market_value']/1e6:.1f}M "
                        f"at {top_riser['current_club_name'] or 'current club'}."
                    ),
                    "tag_time": str(top_riser["latest_valuation_date"].date()) if pd.notna(top_riser["latest_valuation_date"]) else "Latest",
                }
            )

        expiring_top = scope[expiring_mask].sort_values("latest_market_value", ascending=False)
        if not expiring_top.empty:
            exp_p = expiring_top.iloc[0]
            alerts.append(
                {
                    "type": "CONTRACT ALERT",
                    "color": "orange",
                    "player_id": int(exp_p["player_id"]),
                    "title": f"{exp_p['player_name']} contract expiring",
                    "description": (
                        f"Valued at €{exp_p['latest_market_value']/1e6:.1f}M with contract expiring "
                        f"{exp_p['contract_expires']}."
                    ),
                    "tag_time": str(exp_p["contract_expires"]),
                }
            )

        performers = scope[scope["appearances"].fillna(0) >= 10].sort_values(
            ["goal_contributions_per_90", "scouting_score"], ascending=[False, False]
        )
        if not performers.empty:
            top_perf = performers.iloc[0]
            alerts.append(
                {
                    "type": "PERFORMANCE SIGNAL",
                    "color": "blue",
                    "player_id": int(top_perf["player_id"]),
                    "title": f"{top_perf['player_name']} · {(top_perf['goal_contributions_per_90'] or 0):.2f} G+A/90",
                    "description": (
                        f"Leading output across {int(top_perf['appearances'])} appearances "
                        f"in {top_perf['latest_season_name'] or 'latest season'}."
                    ),
                    "tag_time": str(top_perf["latest_season_name"] or "Season"),
                }
            )

        # Top Recommendations / Watchlist (top 6 by scouting score & value)
        top_players = (
            scope.sort_values(["latest_market_value", "scouting_score"], ascending=[False, False])
            .head(6)
        )
        watchlist = [
            {
                "player_id": int(r["player_id"]),
                "player_name": _clean_scalar(r["player_name"]),
                "player_image_url": _clean_scalar(r["player_image_url"]),
                "position": _clean_scalar(r["main_position"] or r["position"]),
                "main_position_group": _clean_scalar(r["main_position_group"]),
                "current_club_name": _clean_scalar(r["current_club_name"]),
                "age_years": round(float(r["age_years"]), 1) if pd.notna(r["age_years"]) else None,
                "latest_market_value": _clean_scalar(r["latest_market_value"]),
                "scouting_score": _clean_scalar(r["scouting_score"]),
                "goals_per_90": _clean_scalar(r["goals_per_90"]),
                "assists_per_90": _clean_scalar(r["assists_per_90"]),
                "appearances": _clean_scalar(r["appearances"]),
                "recent_value_change_pct": _clean_scalar(r["recent_value_change_pct"]),
            }
            for _, r in top_players.iterrows()
        ]

        # Squad Position Analysis (Image 3 bottom panel)
        position_needs = []
        for pos_group in ["Goalkeeper", "Defender", "Midfield", "Attack"]:
            sub = scope[scope["main_position_group"] == pos_group]
            count = int(len(sub))
            pos_val = float(sub["latest_market_value"].sum()) if count else 0.0
            pos_avg_age = float(sub["age_years"].mean()) if count and sub["age_years"].notna().any() else None
            share_pct = round((pos_val / total_value) * 100.0, 1) if total_value > 0 else 0.0

            if selected_club:
                if count <= 2 or (pos_avg_age is not None and pos_avg_age >= 29.0):
                    priority = "CRITICAL"
                elif count <= 4 or (pos_avg_age is not None and pos_avg_age >= 27.5):
                    priority = "HIGH"
                else:
                    priority = "BALANCED"
            else:
                priority = "HIGH" if pos_group == "Attack" else "BALANCED"

            position_needs.append(
                {
                    "position": pos_group,
                    "count": count,
                    "total_value": round(pos_val, 0),
                    "share_pct": share_pct,
                    "avg_age": round(pos_avg_age, 1) if pos_avg_age is not None else None,
                    "priority": priority,
                }
            )

        return {
            "scope": scope_label,
            "is_club_filtered": bool(selected_club),
            "kpis": {
                "total_market_value": round(total_value, 0),
                "average_market_value": round(avg_value, 0),
                "players_tracked": players_tracked,
                "average_age": round(avg_age, 1) if avg_age is not None else None,
                "expiring_contracts": expiring_count,
                "model_r2": exp_c_summary.get("R2", 0.8084),
                "model_mae": exp_c_summary.get("MAE", 350344.0),
                "mae_improvement_pct": exp_c_summary.get("MAE_improvement_vs_naive_pct", 5.38),
            },
            "alerts": alerts,
            "market_trend": market_trend,
            "watchlist": watchlist,
            "position_needs": position_needs,
            "available_clubs": available_clubs,
        }

    def get_model_analytics(self) -> dict[str, Any]:
        meta_path = REPORTS_DIR / "experiment_c_final_metadata.json"
        summary_path = REPORTS_DIR / "experiment_c_rolling_summary.csv"
        by_date_path = REPORTS_DIR / "experiment_c_rolling_by_date.csv"
        calibration_path = REPORTS_DIR / "experiment_c_calibration_metrics.csv"
        baseline_path = REPORTS_DIR / "baseline_metrics.csv"

        metadata = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        rolling_summary = _serialize_records(pd.read_csv(summary_path)) if summary_path.exists() else []
        rolling_by_date = _serialize_records(pd.read_csv(by_date_path)) if by_date_path.exists() else []
        calibration = _serialize_records(pd.read_csv(calibration_path)) if calibration_path.exists() else []
        baseline = _serialize_records(pd.read_csv(baseline_path)) if baseline_path.exists() else []

        return {
            "metadata": metadata,
            "rolling_summary": rolling_summary,
            "rolling_by_date": rolling_by_date,
            "calibration_metrics": calibration,
            "baseline_metrics": baseline,
        }


analytics_service = AnalyticsService()

