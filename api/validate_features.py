
import numpy as np
import pandas as pd
from pathlib import Path

from api.services.feature_service import (
    feature_service,
    FEATURE_COLUMNS,
)

ROOT_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    ROOT_DIR
    / "data"
    / "processed"
    / "training_dataset.csv"
)

SAMPLE_SIZE = 10
TOLERANCE = 1e-8

LOG_TRANSFORM_SOURCES = {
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


def load_historical_dataset():
    print("Loading historical training records...")

    source_columns = [
        column
        for column in FEATURE_COLUMNS
        if column not in LOG_TRANSFORM_SOURCES
    ]

    required_columns = [
        "player_id",
        "prediction_date",
        *source_columns,
        *LOG_TRANSFORM_SOURCES.values(),
    ]

    # Remove duplicate column names while preserving order.
    required_columns = list(dict.fromkeys(required_columns))

    df = pd.read_csv(
        DATASET_PATH,
        usecols=required_columns,
    )

    df["prediction_date"] = pd.to_datetime(
        df["prediction_date"],
        errors="coerce",
    )

    df = df.dropna(
        subset=["player_id", "prediction_date"]
    )

    # Reconstruct the log-transformed model features.
    for target_column, source_column in (
        LOG_TRANSFORM_SOURCES.items()
    ):
        values = pd.to_numeric(
            df[source_column],
            errors="coerce",
        )

        df[target_column] = np.log1p(
            values.clip(lower=0)
        )

    return df


def compare_features(expected, actual):
    mismatches = []

    for feature in FEATURE_COLUMNS:
        expected_value = expected[feature]
        actual_value = actual[feature]

        if (
            pd.isna(expected_value)
            and pd.isna(actual_value)
        ):
            continue

        if (
            pd.isna(expected_value)
            != pd.isna(actual_value)
        ):
            mismatches.append(
                (
                    feature,
                    expected_value,
                    actual_value,
                )
            )
            continue

        if not np.isclose(
            expected_value,
            actual_value,
            atol=TOLERANCE,
            rtol=TOLERANCE,
        ):
            mismatches.append(
                (
                    feature,
                    expected_value,
                    actual_value,
                )
            )

    return mismatches


def main():
    df = load_historical_dataset()

    if df.empty:
        print("ERROR: No valid historical records found.")
        return

    sample = df.sample(
        n=min(SAMPLE_SIZE, len(df)),
        random_state=42,
    )

    total_mismatches = 0
    total_errors = 0
    passed_records = 0

    for _, row in sample.iterrows():
        player_id = int(row["player_id"])

        prediction_date = (
            row["prediction_date"].strftime("%Y-%m-%d")
        )

        print("\n" + "=" * 60)
        print(f"Player ID: {player_id}")
        print(f"Prediction date: {prediction_date}")

        try:
            reconstructed = (
                feature_service.build_feature_row(
                    player_id=player_id,
                    prediction_date=prediction_date,
                )
            )

        except Exception as exc:
            print(f"ERROR: {exc}")
            total_errors += 1
            continue

        expected = row[FEATURE_COLUMNS].astype(float)

        actual = (
            reconstructed.iloc[0][FEATURE_COLUMNS]
            .astype(float)
        )

        mismatches = compare_features(
            expected,
            actual,
        )

        if mismatches:
            total_mismatches += len(mismatches)

            print(
                f"MISMATCHES: {len(mismatches)}"
            )

            for (
                feature,
                expected_value,
                actual_value,
            ) in mismatches:
                print(
                    f"  {feature}: "
                    f"expected={expected_value}, "
                    f"actual={actual_value}"
                )

        else:
            passed_records += 1
            print(
                f"PASS: All {len(FEATURE_COLUMNS)} "
                "features match."
            )

    print("\n" + "=" * 60)
    print(f"Records tested: {len(sample)}")
    print(f"Records passed: {passed_records}")
    print(f"Feature mismatches: {total_mismatches}")
    print(f"Reconstruction errors: {total_errors}")

    if (
        total_mismatches == 0
        and total_errors == 0
        and passed_records == len(sample)
    ):
        print(
            "\nSUCCESS: All sampled records passed "
            "feature parity."
        )

    else:
        print(
            "\nFAILED: Feature parity validation "
            "needs investigation."
        )


if __name__ == "__main__":
    main()
