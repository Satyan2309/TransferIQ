from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
REQUIRED_FILES = (
    Path("raw/transfermarkt/player_profiles/player_profiles.csv"),
    Path("raw/transfermarkt/player_market_value/player_market_value.csv"),
    Path("interim/player_profile_features.csv"),
    Path("interim/performance_season_features.csv"),
    Path("interim/transfer_event_features.csv"),
    Path("interim/injury_events_clean.csv"),
)


def _download_file(base_url: str, relative_path: Path, token: str) -> None:
    target_path = DATA_DIR / relative_path
    target_path.parent.mkdir(parents=True, exist_ok=True)

    url = f"{base_url}/data/{quote(relative_path.as_posix(), safe='/')}"
    headers = {"User-Agent": "TransferIQ data loader"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(url, headers=headers)
    with tempfile.NamedTemporaryFile(
        dir=target_path.parent,
        prefix=f"{target_path.name}.",
        suffix=".download",
        delete=False,
    ) as temporary_file:
        temporary_path = Path(temporary_file.name)

    try:
        with urlopen(request, timeout=300) as response:
            with temporary_path.open("wb") as output_file:
                shutil.copyfileobj(response, output_file, length=1024 * 1024)

        if temporary_path.stat().st_size == 0:
            raise ValueError(f"Downloaded dataset file is empty: {relative_path}")

        temporary_path.replace(target_path)
    finally:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass

    print(f"Downloaded dataset file: {relative_path}")


def main() -> None:
    missing_files = [
        path
        for path in REQUIRED_FILES
        if not (DATA_DIR / path).is_file() or (DATA_DIR / path).stat().st_size == 0
    ]
    if not missing_files:
        return

    base_url = os.getenv("TRANSFERIQ_DATA_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        names = ", ".join(path.as_posix() for path in missing_files)
        raise SystemExit(
            "Required datasets are missing. Set TRANSFERIQ_DATA_BASE_URL to an "
            f"HTTPS directory containing the data/ tree. Missing: {names}"
        )

    parsed_url = urlsplit(base_url)
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        raise SystemExit("TRANSFERIQ_DATA_BASE_URL must be a valid HTTPS URL.")

    token = os.getenv("TRANSFERIQ_DATA_TOKEN", "").strip()
    for relative_path in missing_files:
        _download_file(base_url, relative_path, token)


if __name__ == "__main__":
    main()
