from __future__ import annotations

import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from deploy import load_data


class LoadDataTests(unittest.TestCase):
    def test_download_uses_data_tree_and_bearer_token(self) -> None:
        relative_path = Path("raw/transfermarkt/player_profiles/player_profiles.csv")
        response = BytesIO(b"player_id,player_name\n1,Test Player\n")

        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory) / "data"
            with (
                patch.object(load_data, "DATA_DIR", data_dir),
                patch.object(load_data, "urlopen", return_value=response) as urlopen,
            ):
                load_data._download_file(
                    "https://storage.example/repo",
                    relative_path,
                    "test-token",
                )

            request = urlopen.call_args.args[0]
            self.assertEqual(
                request.full_url,
                "https://storage.example/repo/data/"
                "raw/transfermarkt/player_profiles/player_profiles.csv",
            )
            self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
            self.assertEqual(
                (data_dir / relative_path).read_bytes(),
                b"player_id,player_name\n1,Test Player\n",
            )

    def test_missing_data_url_fails_with_actionable_message(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            with (
                patch.object(load_data, "DATA_DIR", Path(temporary_directory)),
                patch.object(load_data, "REQUIRED_FILES", (Path("interim/required.csv"),)),
                patch.dict("os.environ", {}, clear=True),
                self.assertRaisesRegex(SystemExit, "TRANSFERIQ_DATA_BASE_URL"),
            ):
                load_data.main()


if __name__ == "__main__":
    unittest.main()
