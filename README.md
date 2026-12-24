# Hospital Domino Simulator: North Carolina

**Which emergency rooms can North Carolina least afford to lose?**

This project closes each of the state's 137 civilian emergency rooms (ERs), one at a time, and measures who would be left more than 30 minutes from the next one. It uses free public data, SQL and Python.

**[Open the interactive map](https://saroj-s-wagh.github.io/Hospital-Domino-Simulator/)**

[![The interactive map with ECU Health Medical Center closed: 101,978 people would be more than 30 minutes from an ER](docs/preview.png)](https://saroj-s-wagh.github.io/Hospital-Domino-Simulator/)

## What it found

- **50 of 137 ERs** would each leave at least 10,000 people more than 30 minutes from an ER if they closed. This project calls these ERs critical.
- **29 of the 47 rural ERs** are critical, against 21 of the 90 city ERs.
- When a rural ER closes, the typical added drive is **15 minutes**. For a city ER it is 4 minutes.
- Example: closing ECU Health Medical Center in Greenville would push about **102,000 people** past 30 minutes.

These are estimates. If every drive were 15% shorter, the 50 would be 24. If every drive were 15% longer, it would be 69.

## The ER list had to be fixed first

Medicare's public hospital list has 97 of these ERs. It leaves out second campuses and stand-alone ERs that share a license with another hospital.

| Fix | Count |
| --- | --- |
| Open ERs added | 40 |
| Hospital pins moved to the right place | 15 |
| ERs just over the state line added, as places people can drive to | 7 |

This changed the answer. With the Medicare list alone, 58 of 97 ERs looked critical. New Hanover Regional in Wilmington went from 178,199 people to 2,719, mainly because its second ER had been missing.

Every added ER has a source in [`data/er_site_changes.csv`](data/er_site_changes.csv). The full comparison is in [`results/before_after.csv`](results/before_after.csv).

## The Irreplaceability Score

Every ER gets a score from 0 to 100, based on where it ranks among the state's ERs:

| Part | Weight |
| --- | --- |
| People pushed more than 30 minutes from an ER | 50% |
| Average added drive for the people nearest to it | 30% |
| ER visits a year that would need a new home | 20% |

The weights are a judgment call. Change them in [`sql/04_score.sql`](sql/04_score.sql). All 137 scores are in [`results/all_scores.csv`](results/all_scores.csv).

## Read this before using it

- It is a planning scenario. It does not predict that any hospital will close, and it says nothing about a hospital's quality or finances.
- **Drive times are estimates** over main roads, without traffic. A public routing service gave times about 15% longer on 140 test trips.
- **ER visits are estimated for 59 of the 137 ERs.** Medicare reports one total per license, so most of these are a share of that total.
- **Military and veterans hospitals are left out.** This matters most for Onslow Memorial, next to the Camp Lejeune naval hospital, and for Cape Fear Valley in Fayetteville, next to Fort Bragg. Their real numbers would be smaller for people who can use those hospitals.
- **8 pins are approximate:** the nearest cross street or the middle of the street.
- "Likely to get busier" on the map is a shortlist based on distance and size, not a forecast.

[METHODOLOGY.md](METHODOLOGY.md) has the sources, steps, tests and all the limits.

## Run it

**See the results:** open [`notebook/hospital_domino.ipynb`](notebook/hospital_domino.ipynb). GitHub shows it with its tables and chart. To close ERs yourself, open it in Google Colab. That works once this repository is public.

**Rebuild the database and results** (seconds):

```bash
pip install -r requirements.txt
python scripts/run_sql.py
```

**Open the interactive map on a computer:**

```bash
python -m http.server --directory docs
```

Then go to `http://localhost:8000`.

**Rebuild everything from the Census road files** (a few minutes, about 85 MB of downloads):

```bash
python scripts/download_data.py
python scripts/build_road_network.py
python scripts/list_ers.py
python scripts/drive_times.py
python scripts/prepare_data.py
python scripts/run_sql.py
cd scripts && npm install && cd ..
NODE_PATH=scripts/node_modules python scripts/export_map.py
```

## What is inside

| Folder | Contents |
| --- | --- |
| [`data/`](data) | ER list with corrections and sources, plus the prepared files the SQL reads |
| [`sql/`](sql) | DuckDB SQL: star schema, closure impact, score, data checks, findings |
| [`scripts/`](scripts) | Python: road network, shortest routes, visit estimates, map export |
| [`results/`](results) | Findings, data checks and all scores as CSV |
| [`docs/`](docs) | The [interactive map](https://saroj-s-wagh.github.io/Hospital-Domino-Simulator/), hosted with GitHub Pages |
| [`notebook/`](notebook) | The notebook, with its results saved |
