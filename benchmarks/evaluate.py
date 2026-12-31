"""Compare FloodCut's router with independent NetworkX algorithms on two graphs."""
import itertools
import json
import math
from collections import Counter

import networkx as nx

from routing_cases import (
    OSM, REPLAY, bridge_cases, bridge_costs, check_route, engine, provenance, reference_graph,
)


def check_bridges():
    region, cases = bridge_cases()
    graph = reference_graph(region, {})
    outcomes = Counter()
    for case in cases:
        baseline, expected = bridge_costs(graph, case)
        start, end = case.start, case.end
        for closed, cost in [({}, baseline), (case.closed, expected)]:
            route = engine.dijkstra(region, start, end, closed, 0.0)
            check_route(route, start, end, closed, cost)
        if expected == math.inf:
            outcomes["disconnected"] += 1
        elif expected > baseline + 1e-8:
            outcomes["longer"] += 1
        else:
            outcomes["same_time"] += 1
    assert outcomes.total() == len(cases)
    return {
        "nodes": graph.number_of_nodes(), "segments": graph.number_of_edges(),
        "bridge_closures_checked": len(cases), "outcomes": dict(outcomes),
        "osm_retrieved": region["_meta"]["fetched_at"],
    }


def check_replay():
    region = json.loads(REPLAY.read_text(encoding="utf-8"))
    labels = sorted({e["rp"] for e in region["edges"] if e.get("rp")})
    pairs = list(itertools.combinations(sorted(region["nodes"]), 2))
    outcomes = Counter()
    for pattern in itertools.product((False, True), repeat=len(labels)):
        closed = {label: 0.0 for label, active in zip(labels, pattern) if active}
        costs = nx.floyd_warshall(reference_graph(region, closed), weight="weight")
        for start, end in pairs:
            route = engine.dijkstra(region, start, end, closed, 0.0)
            check_route(route, start, end, closed, costs[start][end])
            outcomes["disconnected" if route["time"] == math.inf else "reachable"] += 1
    assert outcomes.total() == len(pairs) * 2 ** len(labels) == 3360
    return {
        "nodes": len(region["nodes"]), "closure_groups": len(labels),
        "closure_states": 2 ** len(labels), "unordered_pairs": len(pairs),
        "comparisons": outcomes.total(), "outcomes": dict(outcomes),
    }


if __name__ == "__main__":
    print(json.dumps({
        **provenance(__file__, OSM, REPLAY),
        "osm": check_bridges(), "modeled": check_replay(),
    }, indent=2))
