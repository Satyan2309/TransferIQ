from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.services.analytics_service import analytics_service
from api.services.auth_service import get_current_user
from api.services.prediction_service import prediction_service


router = APIRouter(
    prefix="/api/v1/analytics",
    tags=["Analytics"],
)


class CompareRequest(BaseModel):
    player_ids: list[int] = Field(..., min_length=1, max_length=3)
    prediction_date: str | None = None


@router.get("/hub")
def get_club_hub(
    club: str | None = Query(
        None,
        description="Optional club name to scope the Club Hub dashboard.",
    ),
    user: dict = Depends(get_current_user),
):
    """
    Return aggregated KPIs, market trend, real AI intelligence alerts,
    watchlist recommendations, and squad positional analysis.
    """
    try:
        effective_club = club if club is not None else user.get("preferred_club")
        data = analytics_service.get_club_hub(club_name=effective_club)
        return {"success": True, "data": data}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to build Club Hub analytics: {exc}",
        ) from exc


@router.get("/model")
def get_model_analytics(_user: dict = Depends(get_current_user)):
    """
    Return Experiment C model metadata, rolling backtest results,
    calibration metrics, and baseline comparisons.
    """
    try:
        data = analytics_service.get_model_analytics()
        return {"success": True, "data": data}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load model analytics: {exc}",
        ) from exc


@router.post("/compare")
def compare_players(
    request: CompareRequest,
    _user: dict = Depends(get_current_user),
):
    """
    Compare up to 3 players side-by-side with radar traits, valuation
    history, and Experiment C predictions when eligible.
    """
    try:
        results = []
        for pid in request.player_ids:
            details = analytics_service.get_player_details(pid)
            target_date = (
                request.prediction_date
                or details["profile"].get("suggested_prediction_date")
            )
            prediction = None
            prediction_error = None
            if target_date:
                try:
                    prediction = prediction_service.predict_player(
                        player_id=pid,
                        prediction_date=target_date,
                    )
                except Exception as pred_exc:
                    prediction_error = str(pred_exc)

            results.append(
                {
                    "player_id": pid,
                    "details": details,
                    "prediction": prediction,
                    "prediction_error": prediction_error,
                }
            )

        return {"success": True, "data": results}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Player comparison failed: {exc}",
        ) from exc

