"""Step 1: downloads Census neighborhoods and main roads for North Carolina and its neighbors."""
import os
import urllib.request
from pathlib import Path

RAW = Path(os.environ.get("DOMINO_RAW", Path(__file__).resolve().parents[1] / "raw"))
CENSUS = "https://www2.census.gov/geo"
STATES = {"NC": "37", "SC": "45", "VA": "51", "TN": "47", "GA": "13", "WV": "54", "KY": "21"}

files = {"block_groups.txt": f"{CENSUS}/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG.txt"}
for fips in STATES.values():
    files[f"roads/{fips}.zip"] = f"{CENSUS}/tiger/TIGER2023/PRISECROADS/tl_2023_{fips}_prisecroads.zip"

(RAW / "roads").mkdir(parents=True, exist_ok=True)
for name, url in files.items():
    target = RAW / name
    if not target.exists():
        part = target.with_suffix(".part")          # an interrupted download is never mistaken for a full one
        urllib.request.urlretrieve(url, part)
        part.rename(target)
    if name == "block_groups.txt":                  # keep only the states listed above
        head, *rows = target.read_text(encoding="utf-8-sig").splitlines()
        target.write_text("\n".join([head, *(r for r in rows if r[:2] in STATES.values())]) + "\n", encoding="utf-8")
    print(f"{name:20} {target.stat().st_size / 1e6:6.1f} MB")
