"""Build an undirected road graph with heuristic costs from OpenStreetMap ways.

The modeled Erwin replay and the larger benchmark graph are separate. A
nearest-node merge of illustrative anchors does not reproduce that replay.
Use --merge only to inspect the result in a separate region.osm.json file.

    python ingest/fetch_osm.py --region erwin_tn            # write osm_graph.latest.json
    python ingest/fetch_osm.py --region erwin_tn --offline  # read the fixed benchmark
"""
from __future__ import annotations

import argparse
import json
import math
import os

from common import REPO, now_iso, save_raw_file

OVERPASS = "https://overpass-api.de/api/interpreter"
HIGHWAYS = "motorway|trunk|primary|secondary|tertiary|unclassified|residential"
SPEED_KMH = {"motorway": 100, "trunk": 80, "primary": 65, "secondary": 55,
             "tertiary": 45, "unclassified": 40, "residential": 30}


def _dist_km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[1], a[0], b[1], b[0]))
    h = (math.sin((la2 - la1) / 2) ** 2
         + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def fetch_ways(bbox: list[float]) -> list[dict]:
    s, w, n, e = bbox
    q = (f'[out:json][timeout:120];way["highway"~"^({HIGHWAYS})$"]'
         f'({s},{w},{n},{e});out geom;')
    import httpx
    r = httpx.post(OVERPASS, data={"data": q}, timeout=180.0,
                   headers={"User-Agent": "FloodCut/0.3"})
    r.raise_for_status()
    return r.json().get("elements", [])


def build_graph(ways: list[dict]) -> dict:
    """Ways -> routable graph. Nodes at way endpoints + shared intersections."""
    # count node usage to find intersections
    use: dict[int, int] = {}
    for w in ways:
        for nid in w.get("nodes", []):
            use[nid] = use.get(nid, 0) + 1
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    for w in ways:
        nds, geom = w.get("nodes", []), w.get("geometry", [])
        if len(nds) < 2 or len(geom) != len(nds):
            continue
        cls = w["tags"].get("highway", "residential")
        speed = SPEED_KMH.get(cls, 30)
        name = w["tags"].get("name") or w["tags"].get("ref") or cls
        bridge = w["tags"].get("bridge") == "yes"
        # split way at intersections
        cut = [0] + [i for i in range(1, len(nds) - 1) if use[nds[i]] > 1] + [len(nds) - 1]
        for i in range(len(cut) - 1):
            seg_n = nds[cut[i]:cut[i + 1] + 1]
            seg_g = geom[cut[i]:cut[i + 1] + 1]
            coords = [[p["lon"], p["lat"]] for p in seg_g]
            km = sum(_dist_km(coords[j], coords[j + 1]) for j in range(len(coords) - 1))
            a, b = f"n{seg_n[0]}", f"n{seg_n[-1]}"
            for key, c in ((a, coords[0]), (b, coords[-1])):
                nodes.setdefault(key, {"lon": c[0], "lat": c[1],
                                       "label": name, "type": "jct"})
            edges.append({"a": a, "b": b, "min": round(km / speed * 60, 2),
                          "name": name, "highway": cls, "bridge": bridge,
                          "geometry": coords})
    return {"nodes": nodes, "edges": edges}


def run(region_id: str, merge: bool = False, offline: bool = False) -> dict:
    region_dir = os.path.join(REPO, "data", "regions", region_id)
    with open(os.path.join(region_dir, "region.json")) as f:
        region = json.load(f)
    bbox = region.get("bbox")
    if not bbox:
        raise SystemExit(f"region {region_id} has no bbox")
    out = os.path.join(region_dir, "osm_graph.json" if offline else "osm_graph.latest.json")
    if offline:
        with open(out) as f:
            cached = json.load(f)
        fetched = cached["_meta"]["fetched_at"]
        graph = {"nodes": cached["nodes"], "edges": cached["edges"]}
        ways_n = cached["_meta"]["ways"]
    else:
        fetched = now_iso()
        ways = fetch_ways(bbox)
        save_raw_file(f"osm_{region_id}", OVERPASS, {"way_count": len(ways)}, fetched)
        graph = build_graph(ways)
        ways_n = len(ways)
        if not graph["edges"]:
            raise ValueError("No usable roads returned")
        with open(out, "w") as f:
            json.dump({"_meta": {"fetched_at": fetched, "bbox": bbox,
                                 "ways": ways_n, "license": "ODbL (OpenStreetMap)"},
                       **graph}, f)
    result = {"ways": ways_n, "nodes": len(graph["nodes"]),
              "edges": len(graph["edges"]), "file": out}
    if merge:
        if len(graph["nodes"]) < len(region["nodes"]):
            raise ValueError("Too few road nodes for the scenario's named anchors")
        # Retain each named anchor as an alias for its nearest unused road node.
        flags, taken = [], set()
        rename: dict[str, str] = {}  # osm node key -> symbolic key
        for key, old in region["nodes"].items():
            anchor = (old["lon"], old["lat"])
            distance, best = min(
                (_dist_km(anchor, (n["lon"], n["lat"])), nk)
                for nk, n in graph["nodes"].items() if nk not in taken
            )
            rename[best] = key
            taken.add(best)
            if distance > 0.5:
                flags.append(f"{key} is {distance:.2f} km from its matched OSM node")
        nodes: dict[str, dict] = {}
        for nk, nn in graph["nodes"].items():
            key = rename.get(nk)
            if key:
                old = region["nodes"][key]
                nodes[key] = {**nn, "label": old["label"], "type": old["type"]}
            else:
                nodes[nk] = nn
        for e in graph["edges"]:
            e["a"] = rename.get(e["a"], e["a"])
            e["b"] = rename.get(e["b"], e["b"])
        # This heuristic can change the cut topology. Keep it out of the replay.
        anchor_rp = {rp["node"]: rp_id
                     for rp_id, rp in region["impacts"].items() if rp.get("node")}
        for e in graph["edges"]:
            rp = anchor_rp.get(e["a"]) or anchor_rp.get(e["b"])
            if rp:
                e["rp"] = rp
        region["nodes"], region["edges"] = nodes, graph["edges"]
        region["geometry_status"] = f"Experimental anchor matching on OSM roads ({fetched}, ODbL)"
        review_file = os.path.join(region_dir, "region.osm.json")
        with open(review_file, "w") as f:
            json.dump(region, f, indent=1)
        result["review_file"] = review_file
        result["review_flags"] = flags
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--merge", action="store_true",
                    help="write experimental matches to region.osm.json for review")
    ap.add_argument("--offline", action="store_true",
                    help="reuse the existing osm_graph.json instead of hitting Overpass")
    args = ap.parse_args()
    print(run(args.region, args.merge, args.offline))
