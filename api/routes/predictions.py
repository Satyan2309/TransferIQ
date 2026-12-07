
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.services.auth_service import get_current_user
from api.services.prediction_service import prediction_service
from api.services.workspace_service import workspace_service


router = APIRouter(
    prefix="/api/v1/predictions",
    tags=["Predictions"],
)


class PredictionRequest(BaseModel):
    player_id: int = Field(
        gt=0,
        description="Transfermarkt player ID",
    )

    prediction_date: date = Field(
        description="Prediction date in YYYY-MM-DD format",
    )


@router.post("/player")
def predict_player(
    request: PredictionRequest,
    user: dict = Depends(get_current_user),
):
    """
    Generate a market-value prediction for a player and log it to the user's history.
    """

    try:
        result = prediction_service.predict_player(
            player_id=request.player_id,
            prediction_date=request.prediction_date,
        )
        workspace_service.log_prediction(user["id"], result)

        return {
            "success": True,
            "data": result,
        }

    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Prediction could not be generated.",
        ) from exc
