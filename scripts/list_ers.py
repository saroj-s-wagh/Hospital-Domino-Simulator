"""Step 3: applies the corrections to the Medicare ER list: moves wrong pins and adds the missing sites."""
import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("DOMINO_RAW", ROOT / "raw"))
text = {"hospital_id": str, "site_id": str, "medicare_license": str}

ers = pd.read_csv(ROOT / "data" / "medicare_er_list.csv", dtype=text).set_index("hospital_id")
changes = pd.read_csv(ROOT / "data" / "er_site_changes.csv", dtype=text).set_index("site_id")
moved, added = changes[changes.change == "moved"], changes[changes.change == "added"]
ers.loc[moved.index, ["lat", "lon"]] = moved[["lat", "lon"]]
ers.loc[moved.index, "location_source"] = "address"

columns = ["name", "state", "lat", "lon", "location_source"]
ers = pd.concat([ers.rename(columns={"hospital_name": "name"})[columns], added.assign(location_source="address")[columns]])
ers.rename_axis("id").reset_index().to_csv(RAW / "er_locations.csv", index=False)
print(f"{len(ers)} ERs: {len(moved)} pins moved, {len(added)} sites added, {(ers.state == 'NC').sum()} in North Carolina")
