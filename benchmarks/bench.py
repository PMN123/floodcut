"""Time 86 routes with a changing closure and a fixed road graph."""
import gc
import heapq
import json
import math
import platform
from statistics import median
from time import perf_counter_ns

from routing_cases import (
    OSM, bridge_cases, bridge_costs, check_route, engine, provenance, reference_graph,
)


def route_on_index(adjacency, start, end, closed):
    """Prototype only. Skip closed edges during traversal instead of rebuilding."""
    distance = {node: math.inf for node in adjacency}
    distance[start] = 0.0
    previous, previous_edge, seen = {}, {}, set()
    queue = [(0.0, start)]
    while queue:
        cost, u = heapq.heappop(queue)
        if u in seen:
            continue
        seen.add(u)
        if u == end:
            break
        for v, weight, edge in adjacency[u]:
            if edge.get("rp") in closed:
                continue
            if cost + weight < distance[v]:
                distance[v] = cost + weight
                previous[v] = u
                previous_edge[v] = edge
                heapq.heappush(queue, (distance[v], v))
    if distance[end] == math.inf:
        return {"time": math.inf, "path": [], "edges": []}
    path, edges, node = [end], [], end
    while node != start:
        edges.append(previous_edge[node])
        node = previous[node]
        path.append(node)
    return {"time": distance[end], "path": path[::-1], "edges": edges[::-1]}


def baseline(region, cases):
    return [engine.dijkstra(region, c.start, c.end, c.closed, 0.0) for c in cases]


def prototype(region, cases):
    adjacency = engine._adjacency(region, {}, 0.0)
    return [route_on_index(adjacency, c.start, c.end, c.closed) for c in cases]


def measure():
    region, cases = bridge_cases()
    reference = reference_graph(region, {})
    # Warm both paths and verify the whole route, including its edges and node order.
    expected = baseline(region, cases)
    assert expected == prototype(region, cases)
    disconnected = detours = 0
    for case, route in zip(cases, expected, strict=True):
        normal, cost = bridge_costs(reference, case)
        check_route(route, case.start, case.end, case.closed, cost)
        if cost == math.inf:
            disconnected += 1
        elif cost > normal + 1e-8:
            detours += 1

    timings = {"baseline": [], "prototype": []}
    for repeat in range(10):
        order = (baseline, prototype) if repeat % 2 == 0 else (prototype, baseline)
        for run in order:
            gc.collect()
            start = perf_counter_ns()
            routes = run(region, cases)
            elapsed = (perf_counter_ns() - start) / 1e6
            assert routes == expected
            timings[run.__name__].append(round(elapsed, 4))
            del routes

    before, after = median(timings["baseline"]), median(timings["prototype"])
    return {
        **provenance(__file__, OSM),
        "platform": platform.platform(), "nodes": len(region["nodes"]),
        "edges": len(region["edges"]), "closures": len(cases),
        "no_route": disconnected, "detours": detours,
        "paired_sweeps": len(timings["baseline"]), "milliseconds_per_sweep": timings,
        "baseline_median_ms": round(before, 3), "prototype_median_ms": round(after, 3),
        "ratio_of_medians": round(before / after, 3),
        "duration_reduction_pct": round((1 - after / before) * 100, 2),
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
