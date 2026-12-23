"""Step 4: shortest drive from every ER to every neighborhood and every other ER within 90 minutes."""
import heapq
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numba
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

RAW = Path(os.environ.get("DOMINO_RAW", Path(__file__).resolve().parents[1] / "raw"))
LIMIT = 90                  # minutes
ACCESS_MPH = 25             # speed between a place and the nearest main road
DETOUR = 1.3                # a real street route is longer than a straight line
LOCAL_MPH, LOCAL_MILES = 28, 12
EARTH_MILES = 3958.8


def to_xyz(lat, lon):
    lat, lon = np.radians(lat), np.radians(lon)
    return np.c_[np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)] * EARTH_MILES


def group_by_node(node, n):
    """order[first[k]:first[k+1]] lists the items attached to node k."""
    return np.r_[0, np.cumsum(np.bincount(node, minlength=n))], np.argsort(node, kind="stable")


@numba.njit
def contract(first, to, minutes, keep):
    """Most points only draw the curve of a road. Walk past them and join the points that matter."""
    a, b, w = [], [], []
    for u in range(len(first) - 1):
        if not keep[u]:
            continue
        for e in range(first[u], first[u + 1]):
            prev, v, total, steps = u, to[e], minutes[e], 0
            while not keep[v] and steps < 100_000:
                steps += 1
                k = first[v] + 1 if to[first[v]] == prev else first[v]
                prev, v, total = v, to[k], total + minutes[k]
            if keep[v] and v != u:
                a.append(u); b.append(v); w.append(total)
    return np.array(a), np.array(b), np.array(w)


@numba.njit(nogil=True)
def dijkstra(source, source_access, first, to, minutes, bg_first, bg_order, bg_access, er_first, er_order, er_access, limit):
    """One shortest-path search per ER. Returns (search, neighborhood, minutes) and (search, other ER, minutes)."""
    best = np.full(len(first) - 1, np.inf, np.float32)
    s1 = []; bg = []; m1 = []           # numba needs one list per statement
    s2 = []; er = []; m2 = []
    for s in range(len(source)):
        heap = [(np.float32(source_access[s]), np.int64(source[s]))]
        best[source[s]] = source_access[s]
        touched = [np.int64(source[s])]
        while heap:
            d, u = heapq.heappop(heap)
            if d > best[u]:
                continue
            for j in range(bg_first[u], bg_first[u + 1]):
                x = bg_order[j]
                if d + bg_access[x] <= limit:
                    s1.append(s); bg.append(x); m1.append(d + bg_access[x])
            for j in range(er_first[u], er_first[u + 1]):
                x = er_order[j]
                if d + er_access[x] <= limit:
                    s2.append(s); er.append(x); m2.append(d + er_access[x])
            for e in range(first[u], first[u + 1]):
                v, t = to[e], np.float32(d + minutes[e])
                if t < best[v] and t <= limit:
                    best[v] = t; touched.append(np.int64(v)); heapq.heappush(heap, (t, np.int64(v)))
        for u in touched:
            best[u] = np.inf
    return np.array(s1), np.array(bg), np.array(m1), np.array(s2), np.array(er), np.array(m2)


# ---- load ---------------------------------------------------------------------------------
net = np.load(RAW / "road_network.npz")
a, b, seg_minutes, lon, lat = (net[k] for k in ("a", "b", "minutes", "lon", "lat"))
bg = pd.read_csv(RAW / "block_groups.txt")
er = pd.read_csv(RAW / "er_locations.csv", dtype={"id": str})
n = len(lon)

# ---- attach every place to the nearest point of the main road network ------------------------
_, part = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (n, n)).tocsr(), False)
connected = np.where(np.bincount(part)[part] > 20_000)[0]          # ignore small, cut-off pieces of road
tree = cKDTree(to_xyz(lat[connected], lon[connected]))
bg_xyz, er_xyz = to_xyz(bg.LATITUDE.values, bg.LONGITUDE.values), to_xyz(er.lat.values, er.lon.values)
bg_miles, i = tree.query(bg_xyz, workers=-1); bg_node = connected[i]
er_miles, i = tree.query(er_xyz, workers=-1); er_node = connected[i]
access = lambda miles: (miles * DETOUR / ACCESS_MPH * 60).astype(np.float32)
bg_access, er_access = access(bg_miles), access(er_miles)

# ---- simplify the network: keep junctions, road ends and points with a place attached ----------
frm, to, w = np.r_[a, b], np.r_[b, a], np.r_[seg_minutes, seg_minutes]
first, order = group_by_node(frm, n)
keep = np.bincount(frm, minlength=n) != 2
keep[bg_node] = keep[er_node] = True
fa, fb, fw = contract(first, to[order].astype(np.int32), w[order], keep)
new_id = np.cumsum(keep) - 1; n = int(keep.sum())
first, order = group_by_node(new_id[fa], n)
to, w = new_id[fb][order].astype(np.int32), fw[order].astype(np.float32)
bg_first, bg_order = group_by_node(new_id[bg_node], n)
er_first, er_order = group_by_node(new_id[er_node], n)
source = new_id[er_node]

# ---- search ----------------------------------------------------------------------------------
search = lambda c: dijkstra(source[c], er_access[c], first, to, w, bg_first, bg_order, bg_access, er_first, er_order, er_access, float(LIMIT))
chunks = [np.arange(k, len(er), 16) for k in range(16)]
search(chunks[0][:1])                                               # compile once before the threads start
with ThreadPoolExecutor(os.cpu_count()) as pool:
    found = list(pool.map(search, chunks))
stack = lambda k: np.concatenate([f[k] for f in found])
owner = lambda k: np.concatenate([c[f[k]] for c, f in zip(chunks, found)])


def with_local_streets(minutes, x, y):
    """On short trips, local streets can beat the main-road route."""
    miles = np.linalg.norm(x - y, axis=1)
    return np.where(miles < LOCAL_MILES, np.minimum(minutes, miles * DETOUR / LOCAL_MPH * 60 + 1), minutes).astype(np.float32)


e1, b1, e2, o2 = owner(0), stack(1), owner(3), stack(4)
np.savez(RAW / "drive_times.npz", er=e1.astype(np.int32), bg=b1.astype(np.int32), minutes=with_local_streets(stack(2), bg_xyz[b1], er_xyz[e1]),
         er_a=e2.astype(np.int32), er_b=o2.astype(np.int32), er_minutes=with_local_streets(stack(5), er_xyz[e2], er_xyz[o2]))
print(f"{len(er)} ERs, {len(e1):,} trips within {LIMIT} minutes")
