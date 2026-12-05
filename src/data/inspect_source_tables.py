
import pandas as pd
from pathlib import Path

RAW_DIR = Path("data/raw/transfermarkt")

for csv_path in sorted(RAW_DIR.rglob("*.csv")):
    if csv_path.parent.name == "player_market_value":
        continue

    print("\n" + "=" * 75)
    print(f"FILE: {csv_path}")
    print("=" * 75)

    try:
        sample = pd.read_csv(csv_path, nrows=5)

        print("\nCOLUMNS:")
        print(sample.columns.tolist())

        print("\nDATA TYPES:")
        print(sample.dtypes)

        print("\nSAMPLE RECORDS:")
        print(sample.head(3).to_string(index=False))

    except Exception as error:
        print(f"Could not inspect file: {error}")
