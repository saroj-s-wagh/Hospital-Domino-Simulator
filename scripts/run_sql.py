"""Step 6: builds the database, runs the data checks and saves every finding to results/."""
import re
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SQL, OUT = ROOT / "sql", ROOT / "results"
OUT.mkdir(exist_ok=True)
con = duckdb.connect(str(ROOT / "domino.duckdb"))

for step in ("01_load", "02_star_schema", "03_closure_impact", "04_score"):
    con.execute((SQL / f"{step}.sql").read_text().replace("${DATA}", (ROOT / "data").as_posix()))
    print("ran", step)

checks = con.execute((SQL / "05_data_checks.sql").read_text()).df()
checks["result"] = ["PASS" if found <= allowed else "FAIL" for found, allowed in zip(checks.found, checks.allowed)]
checks.to_csv(OUT / "data_checks.csv", index=False)
print(checks.to_string(index=False))

for part in re.split(r"(?m)^-- finding ", (SQL / "06_findings.sql").read_text())[1:]:
    head, query = part.split("\n", 1)
    name, title = head.split(": ", 1)
    table = con.execute(query).df()
    table.to_csv(OUT / f"{name}.csv", index=False)
    print(f"\n{title}\n{table.to_string(index=False)}")

COLUMNS = "* EXCLUDE (hospital_key) REPLACE (ROUND(avg_added_minutes, 1) AS avg_added_minutes, ROUND(score, 1) AS score, ROUND(score_without_visits, 1) AS score_without_visits)"
con.execute(f"COPY (SELECT {COLUMNS} FROM rpt.scores ORDER BY rank_nc, hospital_id) TO '{(OUT / 'all_scores.csv').as_posix()}' (HEADER)")
con.execute(f"COPY (SELECT * FROM rpt.before_after ORDER BY hospital_id) TO '{(OUT / 'before_after.csv').as_posix()}' (HEADER)")
sys.exit(int((checks.result == "FAIL").any()))
