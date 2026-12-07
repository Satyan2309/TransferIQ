
from datetime import date, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from api.services.feature_service import feature_service


ROOT_DIR = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    ROOT_DIR
    / "models"
    / "transferiq_experiment_c.joblib"
)


class PredictionService:
    """
    Generates player market-value predictions using Experiment C.

    The model predicts the calibrated log market-value change.
    The predicted market value is reconstructed using the
    calibration formula stored in the model bundle.
    """

    def __init__(self) -> None:
        self.model_bundle: dict[str, Any] = joblib.load(
            MODEL_PATH
        )

        self.model = self.model_bundle["model"]

        self.feature_columns = self.model_bundle[
            "feature_columns"
        ]

        self.calibration_alpha = float(
            self.model_bundle["calibration_alpha"]
        )

        self.log_transform_sources = self.model_bundle[
            "log_transform_sources"
        ]

        self.target_definition = self.model_bundle[
            "target_definition"
        ]

        self.prediction_reconstruction = (
            self.model_bundle["prediction_reconstruction"]
        )

        if len(self.feature_columns) != 33:
            raise ValueError(
                "Experiment C must contain exactly 33 features. "
                f"Found: {len(self.feature_columns)}"
            )

        if self.calibration_alpha != 0.7:
            raise ValueError(
                "Unexpected calibration alpha for Experiment C: "
                f"{self.calibration_alpha}"
            )

        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Model file not found: {MODEL_PATH}"
            )

    @staticmethod
    def _validate_prediction_date(
        prediction_date: str | date | datetime,
    ) -> str:
        """
        Validate and normalize the prediction date.
        """

        if isinstance(prediction_date, datetime):
            normalized_date = prediction_date.date()

        elif isinstance(prediction_date, date):
            normalized_date = prediction_date

        elif isinstance(prediction_date, str):
            try:
                normalized_date = date.fromisoformat(
                    prediction_date
                )

            except ValueError as exc:
                raise ValueError(
                    "prediction_date must use YYYY-MM-DD format."
                ) from exc

        else:
            raise TypeError(
                "prediction_date must be a string, date, "
                "or datetime."
            )

        if normalized_date > date.today():
            raise ValueError(
                "prediction_date cannot be in the future."
            )

        return normalized_date.isoformat()

    def predict_player(
        self,
        player_id: int,
        prediction_date: str | date | datetime,
    ) -> dict[str, Any]:
        """
        Predict a player's market value for a specified date.

        Parameters
        ----------
        player_id:
            Transfermarkt player ID.

        prediction_date:
            Date on which the prediction is generated.

        Returns
        -------
        dict:
            Current market value, predicted market value,
            predicted log change, and prediction metadata.
        """

        if not isinstance(player_id, (int, np.integer)):
            raise TypeError(
                "player_id must be an integer."
            )

        if player_id <= 0:
            raise ValueError(
                "player_id must be greater than zero."
            )

        normalized_date = (
            self._validate_prediction_date(
                prediction_date
            )
        )

        # Step 1: Reconstruct the historical/as-of features.
        feature_row = (
            feature_service.build_feature_row(
                player_id=int(player_id),
                prediction_date=normalized_date,
            )
        )

        if feature_row.empty:
            raise ValueError(
                f"No feature row available for player "
                f"{player_id} on {normalized_date}."
            )

        # Step 2: Ensure the model receives the exact
        # feature columns in the bundle's stored order.
        missing_features = [
            column
            for column in self.feature_columns
            if column not in feature_row.columns
        ]

        if missing_features:
            raise ValueError(
                "Missing required model features: "
                f"{missing_features}"
            )

        model_input = feature_row[
            self.feature_columns
        ].copy()

        # Step 3: Convert feature values to numeric.
        model_input = model_input.apply(
            pd.to_numeric,
            errors="coerce",
        )

        # Step 4: Predict the log market-value change.
        predicted_log_change = float(
            self.model.predict(model_input)[0]
        )

        if not np.isfinite(predicted_log_change):
            raise ValueError(
                "Model returned a non-finite prediction."
            )

        # Step 5: Recover current market value from its
        # log-transformed feature.
        log_current_market_value = float(
            feature_row.iloc[0][
                "log_current_market_value"
            ]
        )

        if not np.isfinite(
            log_current_market_value
        ):
            raise ValueError(
                "Current market value is unavailable "
                "for this player and prediction date."
            )

        current_market_value = float(
            np.expm1(
                log_current_market_value
            )
        )

        current_market_value = max(
            0.0,
            current_market_value,
        )

        # Step 6: Apply Experiment C's calibrated
        # reconstruction formula:
        #
        # expm1(
        #     max(
        #         0,
        #         log1p(current_market_value)
        #         + alpha * predicted_log_change
        #     )
        # )
        #
        calibrated_log_value = max(
            0.0,
            np.log1p(
                current_market_value
            )
            + self.calibration_alpha
            * predicted_log_change,
        )

        predicted_market_value = float(
            np.expm1(
                calibrated_log_value
            )
        )

        if not np.isfinite(
            predicted_market_value
        ):
            raise ValueError(
                "Reconstructed market value is not finite."
            )

        predicted_market_value = max(
            0.0,
            predicted_market_value,
        )

        # Step 7: Calculate absolute and percentage changes.
        absolute_change = (
            predicted_market_value
            - current_market_value
        )

        if current_market_value > 0:
            percentage_change = (
                absolute_change
                / current_market_value
            ) * 100.0

        else:
            percentage_change = None

        # Step 8: Return prediction results.
        return {
            "player_id": int(player_id),
            "prediction_date": normalized_date,
            "model": self.model_bundle.get(
                "experiment",
                "Experiment C",
            ),
            "current_market_value": round(
                current_market_value,
                2,
            ),
            "predicted_market_value": round(
                predicted_market_value,
                2,
            ),
            "predicted_log_change": round(
                predicted_log_change,
                6,
            ),
            "calibration_alpha": (
                self.calibration_alpha
            ),
            "absolute_change": round(
                absolute_change,
                2,
            ),
            "percentage_change": (
                round(percentage_change, 2)
                if percentage_change is not None
                else None
            ),
            "currency": "EUR",
            "target_definition": (
                self.target_definition
            ),
            "prediction_reconstruction": (
                self.prediction_reconstruction
            ),
        }


# Initialize the service once.
prediction_service = PredictionService()
