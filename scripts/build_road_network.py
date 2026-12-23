"""Step 2: turns the Census road files into one road network with a travel time on every segment."""
import io
import os
import zipfile
from pathlib import Path

import numpy as np
import shapefile

RAW = Path(os.environ.get("DOMINO_RAW", Path(__file__).resolve().parents[1] / "raw"))
HIGHWAY_MPH, US_ROUTE_MPH, OTHER_MPH = 65, 50, 43
MILES_PER_DEGREE = 69.05


def read_roads(path):
    """Start point, end point and speed of every road segment. Points are whole numbers of 0.00001 degree."""
    archive = zipfile.ZipFile(path)
    base = next(n[:-4] for n in archive.namelist() if n.endswith(".shp"))
    reader = shapefile.Reader(**{ext: io.BytesIO(archive.read(f"{base}.{ext}")) for ext in ("shp", "dbf", "shx")})
    starts, ends, speeds = [], [], []
    for item in reader.iterShapeRecords():
        if item.record["MTFCC"] == "S1100":
            mph = HIGHWAY_MPH
        elif item.record["RTTYP"] in ("U", "I"):
            mph = US_ROUTE_MPH
        else:
            mph = OTHER_MPH
        points = np.round(np.array(item.shape.points) * 1e5).astype(np.int64)
        parts = [*item.shape.parts, len(points)]
        for a, b in zip(parts[:-1], parts[1:]):
            line = points[a:b]
            starts.append(line[:-1]); ends.append(line[1:]); speeds.append(np.full(len(line) - 1, mph))
    return np.vstack(starts), np.vstack(ends), np.concatenate(speeds)


roads = [read_roads(p) for p in sorted((RAW / "roads").glob("*.zip"))]
start = np.vstack([r[0] for r in roads])
end = np.vstack([r[1] for r in roads])
mph = np.concatenate([r[2] for r in roads])

# Segments that share a point share a node: give every distinct point one number
def point_key(p):
    return (p[:, 0] + 18_000_000) * 20_000_000 + p[:, 1]

keys, node = np.unique(np.r_[point_key(start), point_key(end)], return_inverse=True)
a, b = node[:len(start)], node[len(start):]
lon = (keys // 20_000_000 - 18_000_000) / 1e5
lat = (keys % 20_000_000) / 1e5

miles = np.hypot((lon[a] - lon[b]) * np.cos(np.radians(lat[a])), lat[a] - lat[b]) * MILES_PER_DEGREE
np.savez(RAW / "road_network.npz", a=a.astype(np.int32), b=b.astype(np.int32),
         minutes=(miles / mph * 60).astype(np.float32), lon=lon, lat=lat)
print(f"{len(keys):,} points, {len(a):,} road segments")
