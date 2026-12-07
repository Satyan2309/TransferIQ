
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from api.services.analytics_service import analytics_service
from api.services.auth_service import get_current_user


router = APIRouter(
    prefix="/api/v1/players",
    tags=["Players"],
)

ROOT_DIR = Path(__file__).resolve().parents[2]

PLAYER_PROFILES_PATH = (
    ROOT_DIR
    / "data"
    / "raw"
    / "transfermarkt"
    / "player_profiles"
    / "player_profiles.csv"
)

PLAYER_COLUMNS = [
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


@lru_cache(maxsize=1)
def load_player_profiles() -> pd.DataFrame:
    """
    Load player profiles once and cache the result.
    """

    if not PLAYER_PROFILES_PATH.exists():
        raise FileNotFoundError(
            f"Player profiles dataset not found: "
            f"{PLAYER_PROFILES_PATH}"
        )

    df = pd.read_csv(
        PLAYER_PROFILES_PATH,
        usecols=PLAYER_COLUMNS,
        low_memory=False,
    )

    df["player_id"] = pd.to_numeric(
        df["player_id"],
        errors="coerce",
    )

    df = df.dropna(
        subset=["player_id", "player_name"]
    )

    df["player_id"] = df["player_id"].astype(int)

    df = df.drop_duplicates(
        subset=["player_id"],
        keep="first",
    )

    return df


def serialize_player(row: pd.Series) -> dict[str, Any]:
    """
    Convert a pandas row into JSON-safe Python values.
    """

    result = {}

    for key, value in row.items():
        if pd.isna(value):
            result[key] = None
        elif hasattr(value, "item"):
            result[key] = value.item()
        else:
            result[key] = value

    return result


@router.get("/")
def search_players(
    q: str = Query(
        ...,
        min_length=2,
        max_length=100,
        description="Player name to search",
    ),
    limit: int = Query(
        10,
        ge=1,
        le=50,
        description="Maximum number of results",
    ),
    _user: dict = Depends(get_current_user),
):
    """
    Search players by name.
    """

    try:
        df = load_player_profiles()

        matches = df[
            df["player_name"].str.contains(
                q.strip(),
                case=False,
                regex=False,
                na=False,
            )
        ]

        matches = matches.head(limit)

        players = [
            serialize_player(row)
            for _, row in matches.iterrows()
        ]

        return {
            "success": True,
            "query": q,
            "count": len(players),
            "data": players,
        }

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Player search failed.",
        ) from exc


@router.get("/explore")
def explore_players(
    q: str | None = Query(None, max_length=100),
    main_position: str | None = Query(None),
    club: str | None = Query(None),
    citizenship: str | None = Query(None),
    foot: str | None = Query(None),
    min_age: float | None = Query(None, ge=14, le=55),
    max_age: float | None = Query(None, ge=14, le=55),
    min_value: float | None = Query(None, ge=0),
    max_value: float | None = Query(None, ge=0),
    min_appearances: int | None = Query(None, ge=0),
    min_goals_per_90: float | None = Query(None, ge=0),
    min_assists_per_90: float | None = Query(None, ge=0),
    exclude_retired: bool = Query(True),
    sort_by: str = Query("latest_market_value"),
    sort_order: str = Query("desc"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
    _user: dict = Depends(get_current_user),
):
    """
    Advanced scouting filter and sortable player table endpoint.
    """
    try:
        result = analytics_service.explore_players(
            q=q,
            main_position=main_position,
            club=club,
            citizenship=citizenship,
            foot=foot,
            min_age=min_age,
            max_age=max_age,
            min_value=min_value,
            max_value=max_value,
            min_appearances=min_appearances,
            min_goals_per_90=min_goals_per_90,
            min_assists_per_90=min_assists_per_90,
            exclude_retired=exclude_retired,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            limit=limit,
        )
        return {"success": True, "data": result}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Player exploration failed: {exc}",
        ) from exc


@router.get("/{player_id}/details")
def get_player_details(player_id: int, _user: dict = Depends(get_current_user)):
    """
    Retrieve full player profile, valuation history, radar traits,
    season-by-season stats, transfer history, and injury timeline.
    """
    if player_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="player_id must be greater than zero.",
        )

    try:
        data = analytics_service.get_player_details(player_id)
        return {"success": True, "data": data}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not retrieve player analytics: {exc}",
        ) from exc


@router.get("/{player_id}")
def get_player(player_id: int, _user: dict = Depends(get_current_user)):
    """
    Retrieve a player's complete available profile.
    """

    if player_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="player_id must be greater than zero.",
        )

    try:
        df = load_player_profiles()

        matches = df[
            df["player_id"] == player_id
        ]

        if matches.empty:
            raise HTTPException(
                status_code=404,
                detail=f"Player {player_id} not found.",
            )

        player = serialize_player(
            matches.iloc[0]
        )

        return {
            "success": True,
            "data": player,
        }

    except HTTPException:
        raise

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve player profile.",
        ) from exc
