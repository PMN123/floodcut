"""Offline fixtures and independent shortest-path checks shared by both scripts."""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import platform
import sys
from pathlib import Path
from typing import NamedTuple

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "regions" / "erwin_tn"
OSM = DATA / "osm_graph.json"
REPLAY = DATA / "region.json"
sys.path.insert(0, str(ROOT / "api"))
from floodcut import engine  # noqa: E402

if not __debug__:
    raise RuntimeError("Run without -O so route checks remain enabled")


class Bridge(NamedTuple):
    index: int
    start: str
    end: str
    closed: dict[str, float]


def provenance(script: str, *fixtures: Path) -> dict:
    sources = (Path(script).resolve(), Path(__file__).resolve(), Path(engine.__file__), *fixtures)
    return {
        "python": platform.python_version(), "networkx": nx.__version__,
        "sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sources},
    }


def reference_graph(region: dict, closed: dict[str, float]) -> nx.MultiGraph:
    """Keep parallel road segments distinct, including parallel bridges."""
    graph = nx.MultiGraph()
    graph.add_nodes_from(region["nodes"])
    for index, edge in enumerate(region["edges"]):
        assert edge["a"] in graph and edge["b"] in graph and edge["min"] >= 0
        if edge.get("rp") not in closed:
            graph.add_edge(edge["a"], edge["b"], key=index, weight=edge["min"])
    return graph


def bridge_cases() -> tuple[dict, list[Bridge]]:
    """Give each bridge segment a unique closure label in memory only."""
    region = json.loads(OSM.read_text(encoding="utf-8"))
    cases = []
    for index, edge in enumerate(region["edges"]):
        assert not edge.get("rp")
        if edge["bridge"]:
            assert edge["a"] != edge["b"]
            edge["rp"] = f"bridge-{index}"
            cases.append(Bridge(index, edge["a"], edge["b"], {edge["rp"]: 0.0}))
    assert len(cases) == 86, "Expected the bundled July 14 Erwin graph"
    return region, cases


def bridge_costs(graph: nx.MultiGraph, case: Bridge) -> tuple[float, float]:
    """Bellman–Ford costs before and after removing just the tagged edge."""
    index, start, end, _ = case
    baseline = nx.bellman_ford_path_length(graph, start, end)
    attrs = graph.get_edge_data(start, end, key=index)
    graph.remove_edge(start, end, key=index)
    try:
        closed = nx.bellman_ford_path_length(graph, start, end)
    except nx.NetworkXNoPath:
        closed = math.inf
    finally:
        graph.add_edge(start, end, key=index, **attrs)
    assert closed >= baseline - 1e-8
    return baseline, closed


def check_route(route: dict, start: str, end: str, closed: dict, expected: float) -> None:
    """Allow tied shortest paths, but verify every link and the total cost."""
    if expected == math.inf:
        assert route == {"time": math.inf, "edges": [], "path": []}, (start, end)
        return
    path, edges = route["path"], route["edges"]
    assert path[0] == start and path[-1] == end
    for (u, v), edge in zip(itertools.pairwise(path), edges, strict=True):
        assert {u, v} == {edge["a"], edge["b"]} and edge.get("rp") not in closed
    assert math.isclose(route["time"], sum(e["min"] for e in edges), abs_tol=1e-8)
    assert math.isclose(route["time"], expected, abs_tol=1e-8), (start, end, route["time"], expected)
