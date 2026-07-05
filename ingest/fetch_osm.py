"""OSM/Overpass worker — real road geometry for a region (run on a networked machine).

Pulls drivable ways in the region bbox, builds a routable graph (nodes at way
endpoints/intersections, travel minutes from length and class speed), writes
data/regions/<id>/osm_graph.json, and — with --merge — swaps the region
bundle's modeled graph for the real one and updates geometry_status.

NOTE: the narrative impact points (RP1-RP6) keep their node anchors by nearest
match when merging; review matches before filming (they are flagged in output).

Usage:
  python ingest/fetch_osm.py --region erwin_tn          # fetch + write osm_graph.json
  python ingest/fetch_osm.py --region erwin_tn --merge  # also swap into region.json
"""
from __future__ import annotations

import argparse
import json
import math
import os

from common import REPO, fetch_json, now_iso, save_raw_file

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
                   headers={"User-Agent": "FloodCut/0.3 (IEEE Response Quest entry)"})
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


def run(region_id: str, merge: bool = False) -> dict:
    region_dir = os.path.join(REPO, "data", "regions", region_id)
    with open(os.path.join(region_dir, "region.json")) as f:
        region = json.load(f)
    bbox = region.get("bbox")
    if not bbox:
        raise SystemExit(f"region {region_id} has no bbox")
    fetched = now_iso()
    ways = fetch_ways(bbox)
    save_raw_file(f"osm_{region_id}", OVERPASS, {"way_count": len(ways)}, fetched)
    graph = build_graph(ways)
    out = os.path.join(region_dir, "osm_graph.json")
    with open(out, "w") as f:
        json.dump({"_meta": {"fetched_at": fetched, "bbox": bbox,
                             "ways": len(ways), "license": "ODbL (OpenStreetMap)"},
                   **graph}, f)
    result = {"ways": len(ways), "nodes": len(graph["nodes"]),
              "edges": len(graph["edges"]), "file": out}
    if merge:
        # keep facility/impact anchors: snap each old named node to nearest new node
        remap, flags = {}, []
        for key, old in region["nodes"].items():
            best, bd = None, 1e9
            for nk, nn in graph["nodes"].items():
                d = (nn["lat"] - old["lat"]) ** 2 + (nn["lon"] - old["lon"]) ** 2
                if d < bd:
                    best, bd = nk, d
            remap[key] = best
            graph["nodes"][best] = {**graph["nodes"][best],
                                    "label": old["label"], "type": old["type"]}
            if bd ** 0.5 * 111 > 0.5:  # >~500 m — review!
                flags.append(f"{key}: nearest OSM node is far; review anchor")
        for lst in ("iso_facilities", "community_nodes"):
            region[lst] = [remap[k] for k in region.get(lst, [])]
        for fac in region.get("facilities", []):
            fac["node"] = remap[fac["node"]]
        for rp in region["impacts"].values():
            if rp.get("node"):
                rp["node"] = remap[rp["node"]]
        if region.get("ems_origin"):
            region["ems_origin"] = remap[region["ems_origin"]]
        region["nodes"], region["edges"] = graph["nodes"], graph["edges"]
        region["geometry_status"] = f"real OSM geometry (Overpass, {fetched}, ODbL)"
        with open(os.path.join(region_dir, "region.json"), "w") as f:
            json.dump(region, f, indent=1)
        result["merged"] = True
        result["review_flags"] = flags
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--merge", action="store_true")
    args = ap.parse_args()
    print(run(args.region, args.merge))
