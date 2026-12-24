"""Step 7: exports the results to the files the web map reads (docs/*.json). Needs Node: cd scripts && npm install"""
import base64, json, subprocess, sys
from pathlib import Path
import duckdb, numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
SCALE = 60          # map units per pixel of the 975 x 420 base map
con = duckdb.connect(str(ROOT / "domino.duckdb"), read_only=True)
near_pin = set(pd.read_csv(ROOT / "data" / "er_site_changes.csv", dtype=str).query("location_from in ['nearest cross street', 'middle of its street']").site_id)
H = con.execute("""SELECT h.*, n.people_nearest, n.people_past_30, n.avg_added_minutes, n.score, n.rank_nc, n.rank_in_group
                   FROM dw.dim_hospital h LEFT JOIN rpt.scores n USING (hospital_key) ORDER BY hospital_key""").df()
B = con.execute("""SELECT b.bg_key, b.lat, b.lon, b.population, c.county_name || ', ' || c.state AS county,
  LIST(d.hospital_key ORDER BY d.nearness) AS hs, LIST(d.minutes ORDER BY d.nearness) AS ms
  FROM dw.dim_block_group b JOIN dw.fact_drive_time d USING (bg_key) JOIN dw.dim_county c USING (county_fips)
  WHERE b.population > 0 GROUP BY ALL ORDER BY county, b.bg_key""").df()
# Only NC ERs can be closed on the map, so only places whose nearest ER is in NC can change
B = B[[H.state[x[0]] == "NC" for x in B.hs]].reset_index(drop=True)
pts = [[a, b] for a, b in zip([*H.lon, *B.lon], [*H.lat, *B.lat])]
r = subprocess.run(["node", str(ROOT / "scripts" / "basemap.js"), str(OUT / "basemap.json"), str(SCALE)], input=json.dumps(pts), capture_output=True, text=True)
if r.returncode: sys.exit(r.stderr)
xy = np.array(json.loads(r.stdout)) * SCALE; hp, bp = xy[:len(H)], xy[len(H):]
rec = {}
for k, q, m, s in con.execute("SELECT h.hospital_key, k.hospital_key, r.minutes, r.score FROM stg.receiver r JOIN dw.dim_hospital h USING (hospital_id) JOIN dw.dim_hospital k ON k.hospital_id = r.receiver_id ORDER BY h.hospital_key, r.rank").fetchall():
    rec.setdefault(k, []).append([q, round(m), round(s, 3)])
rows = []
for h, p in zip(H.itertuples(), hp):
    inside = h.state == "NC"
    flags = int(h.is_rural) | (h.visits_basis == "split") << 1 | (h.visits_basis == "estimated") << 2 | (h.hospital_id in near_pin) << 3 | (not inside) << 4
    rows.append([h.hospital_id, h.hospital_name, h.city, h.county_name.replace(" County", "") if inside else h.state, *(round(v) for v in p), int(flags), int(h.er_visits),
                 *([int(h.people_past_30), round(h.avg_added_minutes, 1), round(h.score, 1), int(h.rank_nc), int(h.rank_in_group), int(h.people_nearest)] if inside else [0] * 6), rec.get(h.hospital_key, [])])
(OUT / "hospitals.json").write_text("[" + ",\n".join(json.dumps(x, separators=(",", ":")) for x in rows) + "]")
n = len(B); names, cid = np.unique(B.county.values, return_inverse=True)
hs = np.full((5, n), 65535, np.uint16); ms = np.full((5, n), 255, np.uint8)
for i, (a, b) in enumerate(zip(B.hs, B.ms)):
    for j in range(len(a)): hs[j, i] = a[j]; ms[j, i] = min(int(np.ceil(round(b[j] * 2.5, 4))), 254)   # 0.4-minute steps; "30 minutes" stays exact
assert bp.min() >= 0 and bp.max() < 65535, (bp.min(0), bp.max(0))
u = lambda a: np.asarray(a).round().astype(np.uint16).tobytes()
buf = b"".join([u(bp[:, 0]), u(bp[:, 1]), u(B.population.values), u(cid), hs.tobytes(), ms.tobytes()])
(OUT / "neighborhoods.json").write_text(json.dumps({"n": n, "counties": names.tolist(), "layout": "u16 x, y, people, county, 5 x nearest ER; u8 5 x drive time in 0.4 minutes", "data": base64.b64encode(buf).decode()}))
for f in sorted(OUT.glob("*.json")): print(f.name, round(f.stat().st_size / 1e3), "KB")
# the page adds these up again: they must equal the SQL
loss = np.zeros(len(H)); m = ms * 0.4; first = m[0] <= 30.001; nxt = np.where(hs[1] == 65535, 90, m[1]) > 30.001
np.add.at(loss, hs[0][first & nxt], B.population.values[first & nxt]); d = np.abs(loss - H.people_past_30.fillna(0))[H.state == "NC"].max(); print("largest difference between map and SQL:", d); sys.exit(int(d > 0))
