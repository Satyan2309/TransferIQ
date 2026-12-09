"""Upload TransferIQ backend, model, and required datasets to a Hugging Face Docker Space."""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    ("deploy/Dockerfile.hf", "Dockerfile"),
    (".dockerignore", ".dockerignore"),
    ("requirements.txt", "requirements.txt"),
    ("deploy/hf_space_README.md", "README.md"),
    ("models/transferiq_experiment_c.joblib", "models/transferiq_experiment_c.joblib"),
    ("reports/experiment_c_final_metadata.json", "reports/experiment_c_final_metadata.json"),
    ("reports/experiment_c_rolling_summary.csv", "reports/experiment_c_rolling_summary.csv"),
    ("reports/experiment_c_rolling_by_date.csv", "reports/experiment_c_rolling_by_date.csv"),
    ("reports/experiment_c_calibration_metrics.csv", "reports/experiment_c_calibration_metrics.csv"),
    ("reports/baseline_metrics.csv", "reports/baseline_metrics.csv"),
    ("data/raw/transfermarkt/player_profiles/player_profiles.csv", "data/raw/transfermarkt/player_profiles/player_profiles.csv"),
    ("data/raw/transfermarkt/player_market_value/player_market_value.csv", "data/raw/transfermarkt/player_market_value/player_market_value.csv"),
    ("data/interim/player_profile_features.csv", "data/interim/player_profile_features.csv"),
    ("data/interim/performance_season_features.csv", "data/interim/performance_season_features.csv"),
    ("data/interim/transfer_event_features.csv", "data/interim/transfer_event_features.csv"),
    ("data/interim/injury_events_clean.csv", "data/interim/injury_events_clean.csv"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy TransferIQ backend to Hugging Face Spaces.")
    parser.add_argument(
        "--repo-id",
        required=True,
        help="Target Hugging Face Space ID, e.g. satyan2309/transferiq-api",
    )
    parser.add_argument(
        "--private",
        action="store_true",
        help="Create the Space as private if creating it for the first time.",
    )
    args = parser.parse_args()

    try:
        from huggingface_hub import CommitOperationAdd, HfApi
    except ImportError as exc:
        raise SystemExit(
            "huggingface_hub is not installed. Run: pip install huggingface_hub"
        ) from exc

    missing = [src for src, _ in REQUIRED_FILES if not (ROOT_DIR / src).exists()]
    if missing:
        raise SystemExit(f"Missing required backend/data files: {missing}")

    api = HfApi()
    whoami = api.whoami()
    print(f"Authenticated to Hugging Face as: {whoami.get('name')}")

    api.create_repo(
        repo_id=args.repo_id,
        repo_type="space",
        space_sdk="docker",
        private=args.private,
        exist_ok=True,
    )
    print(f"Space ready: https://huggingface.co/spaces/{args.repo_id}")

    operations = []
    for src_rel, dest_rel in REQUIRED_FILES:
        operations.append(
            CommitOperationAdd(
                path_in_repo=dest_rel,
                path_or_fileobj=str(ROOT_DIR / src_rel),
            )
        )

    for py_file in sorted((ROOT_DIR / "api").rglob("*.py")):
        if "__pycache__" in py_file.parts:
            continue
        rel = py_file.relative_to(ROOT_DIR).as_posix()
        operations.append(
            CommitOperationAdd(
                path_in_repo=rel,
                path_or_fileobj=str(py_file),
            )
        )

    print(f"Uploading {len(operations)} files (including ~283 MB CSV datasets)...")
    api.create_commit(
        repo_id=args.repo_id,
        repo_type="space",
        operations=operations,
        commit_message="Deploy TransferIQ FastAPI ML backend to Hugging Face Space",
    )

    slug = args.repo_id.replace("/", "-").replace("_", "-").lower()
    print("\nUpload complete!")
    print(f"Space dashboard: https://huggingface.co/spaces/{args.repo_id}")
    print(f"Expected API URL: https://{slug}.hf.space")
    print(
        "\nNext: Set Space Secrets (Settings -> Variables and secrets) for:\n"
        "  TRANSFERIQ_ENV=production\n"
        "  TRANSFERIQ_JWT_SECRET=<strong-random-secret>\n"
        "  FRONTEND_URL=https://transferiq.satyan2337.workers.dev\n"
        "  GOOGLE_CLIENT_ID=<your-google-client-id>\n"
        "  GOOGLE_CLIENT_SECRET=<your-google-client-secret>\n"
        "  GOOGLE_REDIRECT_URI=https://transferiq.satyan2337.workers.dev/api/v1/auth/google/callback"
    )


if __name__ == "__main__":
    main()
