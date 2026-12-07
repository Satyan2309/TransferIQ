from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.services.auth_service import get_current_user
from api.services.workspace_service import workspace_service


router = APIRouter(
    prefix="/api/v1/workspace",
    tags=["Workspace"],
)


class WatchlistRequest(BaseModel):
    player_id: int = Field(..., gt=0)
    notes: str | None = Field(None, max_length=500)
    target_price: float | None = Field(None, ge=0)


@router.get("/watchlist")
def get_watchlist(user: dict = Depends(get_current_user)):
    items = workspace_service.get_watchlist(user["id"])
    return {
        "success": True,
        "data": {
            "items": items,
            "ids": [item["player_id"] for item in items],
        },
    }


@router.post("/watchlist")
def save_to_watchlist(
    body: WatchlistRequest,
    user: dict = Depends(get_current_user),
):
    res = workspace_service.upsert_watchlist(
        user_id=user["id"],
        player_id=body.player_id,
        notes=body.notes,
        target_price=body.target_price,
    )
    return {"success": True, "data": res}


@router.delete("/watchlist/{player_id}")
def remove_from_watchlist(
    player_id: int,
    user: dict = Depends(get_current_user),
):
    workspace_service.remove_watchlist(user["id"], player_id)
    return {"success": True, "data": {"player_id": player_id, "saved": False}}


@router.get("/predictions")
def get_prediction_history(user: dict = Depends(get_current_user)):
    history = workspace_service.get_prediction_history(user["id"], limit=30)
    return {"success": True, "data": history}

