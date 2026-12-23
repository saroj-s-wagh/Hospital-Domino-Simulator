"""Step 5: turns drive times and visit counts into the small files the SQL reads (data/*.parquet)."""
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = Path(os.environ.get("DOMINO_RAW", ROOT / "raw"))
KEEP_NEAREST = 5                        # ERs kept per neighborhood
MAX_MIN, TAU, SIZE_POWER = 75, 15, 0.7  # reach, distance decay and pull of size, for the "likely busier" shortlist

text = {"hospital_id": str, "site_id": str, "medicare_license": str}
listed = pd.read_csv(DATA / "medicare_er_list.csv", dtype=text).set_index("hospital_id")
changes = pd.read_csv(DATA / "er_site_changes.csv", dtype=text).set_index("site_id")
added = changes[changes.change == "added"]
er = pd.read_csv(RAW / "er_locations.csv", dtype={"id": str})
in_nc = (er.state == "NC").values

parts = {c: str for c in ("STATEFP", "COUNTYFP", "TRACTCE", "BLKGRPCE")}
bg = pd.read_csv(RAW / "block_groups.txt", dtype=parts)
bg["county_fips"] = bg.STATEFP + bg.COUNTYFP
bg["bg_id"] = bg.county_fips + bg.TRACTCE + bg.BLKGRPCE
bg = bg.rename(columns={"POPULATION": "population", "LATITUDE": "lat", "LONGITUDE": "lon"})

z = np.load(RAW / "drive_times.npz")
trips = pd.DataFrame({"bg": z["bg"], "er": z["er"], "minutes": np.round(z["minutes"].astype(float), 1)})

# ---- neighborhoods: all of North Carolina, plus places next door with an NC ER among their five nearest ----
nearest = trips.sort_values(["bg", "minutes", "er"])
nearest = nearest[nearest.groupby("bg").cumcount() < KEEP_NEAREST]
keep = np.union1d(np.where(bg.STATEFP == "37")[0], nearest.bg[in_nc[nearest.er]])
nearest, trips = nearest[nearest.bg.isin(keep)], trips[trips.bg.isin(keep)]

# ---- ER visits ---------------------------------------------------------------------------------------
# Medicare reports one number per license, so split it over the license's sites: published site figures
# first; the other sites share the rest by how many people live closest to them.
license_id = pd.Series([added.medicare_license.get(i, i) for i in er.id], index=er.id)
first = nearest.drop_duplicates("bg")
people_nearest = pd.Series(bg.population.values[first.bg]).groupby(er.id.values[first.er]).sum()
known = pd.read_csv(DATA / "known_er_visits.csv", dtype=text).set_index("hospital_id").er_visits
visits = listed.er_visits.reindex(er.id).astype(float)
estimated = listed.visits_estimated.reindex(er.id).eq(True)
basis = pd.Series(np.where(estimated, "estimated", "medicare"), index=er.id)
for lic in added.medicare_license.unique():
    sites = license_id.index[license_id == lic]
    unknown = [s for s in sites if s not in known.index]
    people = people_nearest.reindex(sites).fillna(0) + 1
    total = listed.er_visits[lic]
    rest = max(total - known.reindex(sites).sum(), total * people[unknown].sum() / people.sum())
    visits[unknown] = rest * people[unknown] / people[unknown].sum()
    basis[unknown] = "split"
visits[known.index], basis[known.index] = known.values, "published"

# ---- likely to get busier ------------------------------------------------------------------------------
# People choose near and large ERs more often. A closed ER's share goes to the others in the same proportions.
c = trips[trips.minutes <= MAX_MIN].copy()
c["pull"] = np.maximum(visits.values[c.er], 1) ** SIZE_POWER * np.exp(-c.minutes / TAU)
c["share"] = c.pull / c.groupby("bg").pull.transform("sum")
c = c[["bg", "er", "share"]]
moves = c[in_nc[c.er]].merge(c, on="bg", suffixes=("", "_to"))
moves = moves[moves.er != moves.er_to]
moves["people"] = bg.population.values[moves.bg] * moves.share * moves.share_to / (1 - moves.share)
busier = moves.groupby(["er", "er_to"]).people.sum().reset_index()
busier["score"] = busier.people / busier.groupby("er").people.transform("sum")
between = pd.DataFrame({"er": z["er_a"], "er_to": z["er_b"], "minutes": z["er_minutes"]}).groupby(["er", "er_to"]).minutes.min().reset_index()
busier = busier.merge(between, on=["er", "er_to"])
busier["rank"] = busier.groupby("er").score.rank(ascending=False, method="first").astype(int)
busier = busier[busier["rank"] <= 6]

# ---- ER table ------------------------------------------------------------------------------------------
SMALL_WORDS, CAPITALS = {"of", "and", "the", "at", "in", "for"}, {"UNC", "ECU", "LLC", "ER", "UVA", "HCA", "VCU"}


def tidy(name):
    """Medicare writes names in capitals."""
    if name != name.upper():
        return name
    words = name.replace(",", "").split()
    return " ".join(w if w in CAPITALS else w.lower() if i and w.lower() in SMALL_WORDS
                    else "-".join(p.capitalize() for p in w.split("-")) for i, w in enumerate(words))


display = pd.read_csv(DATA / "display_names.csv", dtype=str).set_index("hospital_id").name
flat = lambda lat, lon: np.c_[lat, np.asarray(lon) * 0.81]          # close enough to equal distances at this latitude
_, closest = cKDTree(flat(bg.lat, bg.lon)).query(flat(er.lat, er.lon))
used = np.union1d(np.union1d(nearest.er, np.where(in_nc)[0]), busier.er_to)
hospital = pd.DataFrame({
    "hospital_id": er.id, "hospital_name": display.reindex(er.id).fillna(er.set_index("id").name.map(tidy)).values,
    "city": listed.city.reindex(er.id).fillna(added.city.reindex(er.id)).map(tidy).values, "state": er.state,
    "county_fips": bg.county_fips.values[closest], "lat": er.lat, "lon": er.lon, "location_source": er.location_source,
    "er_visits": visits.round().astype(int).values, "visits_estimated": basis.isin(["split", "estimated"]).values, "visits_basis": basis.values,
    "license_id": license_id.values, "site_kind": added.kind.reindex(er.id).fillna("hospital").replace("border", "hospital").values,
    "change": changes.change.reindex(er.id).fillna("unchanged").values}).iloc[used]

hospital.to_parquet(DATA / "hospital.parquet", index=False)
bg.iloc[keep][["bg_id", "county_fips", "population", "lat", "lon"]].to_parquet(DATA / "block_group.parquet", index=False)
pd.DataFrame({"bg_id": bg.bg_id.values[nearest.bg], "hospital_id": er.id.values[nearest.er], "minutes": nearest.minutes}).to_parquet(DATA / "drive_time.parquet", index=False)
pd.DataFrame({"hospital_id": er.id.values[busier.er], "receiver_id": er.id.values[busier.er_to], "rank": busier["rank"], "score": busier.score,
              "minutes": busier.minutes}).to_parquet(DATA / "receiver.parquet", index=False)
print(f"{(hospital.state == 'NC').sum()} NC ERs, {(hospital.state != 'NC').sum()} next door, {len(keep):,} neighborhoods")
