"""Reproduce BFS/DFS correctness examples and measured query/scaling evidence.

Run from the project directory with ``python scripts/benchmark.py`` to print the
evaluation evidence in the terminal. Timings are local measurements, not promises
about another computer. Instrumented counters are collected separately from
timings of the production BFS implementation.
"""

from __future__ import annotations

import argparse
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import platform
from statistics import median
import sys
from textwrap import fill
from time import perf_counter


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from airport_explorer.loader import load_data
from airport_explorer.network import FlightNetwork


Connections = Mapping[str, Sequence[str]]


@dataclass(frozen=True)
class SearchObservation:
    """One traversal's route and exact discovery/edge-examination counts."""

    path: list[str] | None
    reached_nodes: int
    expanded_nodes: int
    examined_edges: int


def _check_endpoints(connections: Connections, start: str, destination: str) -> None:
    if start not in connections or destination not in connections:
        raise ValueError("Both endpoints must be known airports.")


def _restore_path(previous: dict[str, str | None], destination: str) -> list[str]:
    path = []
    current: str | None = destination
    while current is not None:
        path.append(current)
        current = previous[current]
    return path[::-1]


def instrumented_bfs(
    connections: Connections, start: str, destination: str
) -> SearchObservation:
    """Count BFS work independently of the timed production implementation.

    A node is reached when first discovered and expanded when removed from the
    queue. An examined edge includes an edge to an already reached node. The
    search stops on discovering the destination, matching production BFS.
    """
    _check_endpoints(connections, start, destination)
    if start == destination:
        return SearchObservation([start], 1, 0, 0)
    queue = deque([start])
    previous: dict[str, str | None] = {start: None}
    expanded = examined = 0
    while queue:
        current = queue.popleft()
        expanded += 1
        for neighbor in connections[current]:
            examined += 1
            if neighbor in previous:
                continue
            previous[neighbor] = current
            if neighbor == destination:
                return SearchObservation(
                    _restore_path(previous, destination), len(previous), expanded, examined
                )
            queue.append(neighbor)
    return SearchObservation(None, len(previous), expanded, examined)


def first_found_dfs(
    connections: Connections, start: str, destination: str
) -> list[str] | None:
    """Return the first DFS path in adjacency order using an iterator stack.

    Each vertex is reached once and each outgoing edge is examined at most once:
    O(V + E) worst-case time and O(V) auxiliary space, including reconstruction.
    DFS does not guarantee the fewest edges in an unweighted graph.
    """
    _check_endpoints(connections, start, destination)
    if start == destination:
        return [start]
    previous: dict[str, str | None] = {start: None}
    stack = [iter(connections[start])]
    node_stack = [start]
    while stack:
        neighbor = next(stack[-1], None)
        if neighbor is None:
            stack.pop()
            node_stack.pop()
            continue
        if neighbor in previous:
            continue
        previous[neighbor] = node_stack[-1]
        if neighbor == destination:
            return _restore_path(previous, destination)
        node_stack.append(neighbor)
        stack.append(iter(connections[neighbor]))
    return None


def valid_path(
    connections: Connections, path: list[str] | None, start: str, destination: str
) -> bool:
    """Check endpoints and every directed edge; None is not an actual path."""
    return bool(
        path
        and path[0] == start
        and path[-1] == destination
        and all(node in connections for node in path)
        and all(a in connections and b in connections[a] for a, b in zip(path, path[1:]))
    )


def _legs(path: list[str] | None) -> int | None:
    return None if path is None else len(path) - 1


def _median_time_ms(operation: Callable[[], object], repetitions: int) -> float:
    """Warm once, then report median wall time of independent timed calls."""
    operation()
    measurements = []
    for _ in range(repetitions):
        before = perf_counter()
        operation()
        measurements.append((perf_counter() - before) * 1000)
    return median(measurements)


def compare_query(
    network: FlightNetwork, start: str, destination: str, repetitions: int
) -> dict:
    """Validate routes and collect production BFS versus baseline DFS timing."""
    connections = network.connections
    bfs_path = network.shortest_path(start, destination)
    dfs_path = first_found_dfs(connections, start, destination)
    counted = instrumented_bfs(connections, start, destination)
    assert (bfs_path is None) == (dfs_path is None) == (counted.path is None)
    assert _legs(bfs_path) == _legs(counted.path)
    for path in (bfs_path, dfs_path, counted.path):
        assert path is None or valid_path(connections, path, start, destination)
    assert bfs_path is None or len(bfs_path) <= len(dfs_path)
    return {
        "start_id": start,
        "destination_id": destination,
        "bfs_path": bfs_path,
        "dfs_path": dfs_path,
        "bfs_legs": _legs(bfs_path),
        "dfs_legs": _legs(dfs_path),
        "bfs_median_ms": _median_time_ms(
            lambda: network.shortest_path(start, destination), repetitions
        ),
        "dfs_median_ms": _median_time_ms(
            lambda: first_found_dfs(connections, start, destination), repetitions
        ),
        "path_edges_verified": True,
        "instrumented_bfs_matches_production_leg_count": True,
        "instrumented_bfs": {
            key: value for key, value in asdict(counted).items() if key != "path"
        },
    }


def tiny_counterexample(repetitions: int) -> dict:
    """The input order deliberately makes first-found DFS take the long arm."""
    connections = {"A": ["B", "C"], "B": ["D"], "C": ["E"], "D": ["E"], "E": []}
    result = compare_query(FlightNetwork(connections), "A", "E", repetitions)
    assert result["bfs_path"] == ["A", "C", "E"]
    assert result["dfs_path"] == ["A", "B", "D", "E"]
    return {"adjacency": connections, **result}


def synthetic_connections(size: int, shape: str) -> dict[str, list[str]]:
    """Create deterministic directed chains or binary trees with size nodes."""
    if size < 2:
        raise ValueError("Synthetic size must be at least two.")
    if shape not in {"chain", "binary_tree"}:
        raise ValueError("Shape must be chain or binary_tree.")
    connections = {}
    for index in range(size):
        candidates = (index + 1,) if shape == "chain" else (2 * index + 1, 2 * index + 2)
        connections[f"v{index}"] = [f"v{child}" for child in candidates if child < size]
    return connections


def scaling_experiment(repetitions: int) -> list[dict]:
    """Measure production BFS; separate counts describe its traversal pattern."""
    results = []
    for shape in ("chain", "binary_tree"):
        for size in (100, 1000, 5000):
            network = FlightNetwork(synthetic_connections(size, shape))
            start, destination = "v0", f"v{size - 1}"
            observed = instrumented_bfs(network.connections, start, destination)
            production_path = network.shortest_path(start, destination)
            assert valid_path(network.connections, production_path, start, destination)
            assert _legs(observed.path) == _legs(production_path)
            assert observed.reached_nodes <= network.airport_count
            assert observed.examined_edges <= network.route_count
            results.append({
                "shape": shape,
                "vertices": network.airport_count,
                "edges": network.route_count,
                "start_id": start,
                "destination_id": destination,
                "bfs_legs": _legs(production_path),
                "bfs_median_ms": _median_time_ms(
                    lambda: network.shortest_path(start, destination), repetitions
                ),
                "reached_nodes": observed.reached_nodes,
                "expanded_nodes": observed.expanded_nodes,
                "examined_edges": observed.examined_edges,
                "path_edges_verified": True,
                "instrumented_bfs_matches_production_leg_count": True,
            })
    return results


def run_benchmark(data_dir: Path, repetitions: int) -> dict:
    """Load the full local dataset and collect only actual measured evidence."""
    if repetitions < 1:
        raise ValueError("Repetitions must be positive.")
    airports, network, _ = load_data(data_dir)
    by_iata = {}
    for airport in airports.values():
        if airport.iata:
            if airport.iata in by_iata:
                raise ValueError(f"Ambiguous IATA code in benchmark catalog: {airport.iata}")
            by_iata[airport.iata] = airport.airport_id
    queries = []
    pairs = (("DTW", "LHR"), ("JFK", "NRT"), ("LAX", "SYD"), ("ATL", "JFK"), ("DTW", "PPG"), ("DTW", "DTW"))
    for start_iata, destination_iata in pairs:
        result = compare_query(
            network, by_iata[start_iata], by_iata[destination_iata], repetitions
        )
        queries.append({"start_iata": start_iata, "destination_iata": destination_iata, **result})
    source_files = {}
    for filename in ("airports.dat", "routes.dat"):
        source = data_dir / filename
        source_files[filename] = {
            "bytes": source.stat().st_size,
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        }
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version,
        "platform": platform.platform(),
        "repetitions": repetitions,
        "timing_method": "perf_counter wall time; one untimed warm-up; median milliseconds",
        "timed_bfs": "airport_explorer.network.FlightNetwork.shortest_path",
        "timed_dfs": "iterative first-found DFS with predecessor reconstruction",
        "counter_method": "separate instrumented BFS over the same ordered adjacency; production reachability and leg counts asserted equal",
        "path_validation": "Every returned BFS/DFS path has the requested endpoints and only existing directed edges. None means no route.",
        "interpretation": "BFS and DFS both have O(V + E) worst-case time and O(V) auxiliary space. BFS guarantees the fewest legs; first-found DFS does not. These measurements do not establish an asymptotic speed advantage. Synthetic counters illustrate bounded traversal work, not a proof from timings.",
        "dataset": {
            "airports": network.airport_count,
            "directed_unique_routes": network.route_count,
            "source_files": source_files,
        },
        "tiny_counterexample": tiny_counterexample(repetitions),
        "real_data_queries": queries,
        "synthetic_scaling": scaling_experiment(repetitions),
    }


def _print_path(label: str, path: list[str] | None) -> None:
    """Print every path vertex, wrapping long routes without truncating them."""
    description = "No route" if path is None else " -> ".join(path)
    print(fill(
        f"{label}: {description}", width=112, subsequent_indent="    ",
        break_long_words=False, break_on_hyphens=False,
    ))


def print_report(report: dict) -> None:
    """Print the complete measured evidence, including full computed route IDs."""
    print("AIRPORT ROUTING EVALUATION")
    print(f"Generated at UTC: {report['generated_at_utc']}")
    print(f"Python: {report['python']}")
    print(f"Platform: {report['platform']}")
    print(f"Repetitions per timed query: {report['repetitions']}")
    print(f"Timing: {report['timing_method']}")
    print("Data loading and graph construction are outside the query timings.")
    print(f"Timed BFS: {report['timed_bfs']}")
    print(f"Timed DFS: {report['timed_dfs']}")
    print(fill(f"Work counters: {report['counter_method']}", width=112))
    print(fill(f"Path validation: {report['path_validation']}", width=112))
    dataset = report["dataset"]
    print(f"\nSOURCE SNAPSHOT: {dataset['airports']:,} airports; "
          f"{dataset['directed_unique_routes']:,} distinct directed connections")
    for filename, details in dataset["source_files"].items():
        print(f"  {filename}: {details['bytes']:,} bytes")
        print(f"    SHA-256: {details['sha256']}")

    tiny = report["tiny_counterexample"]
    print("\nSMALL-GRAPH CORRECTNESS COMPARISON")
    print("Input adjacency (each listed neighbor is an outgoing directed edge):")
    for source, destinations in tiny["adjacency"].items():
        print(f"  {source}: {', '.join(destinations) or '(no outgoing edges)'}")
    _print_path("BFS path", tiny["bfs_path"])
    _print_path("First-found DFS path", tiny["dfs_path"])
    print(f"Flight legs: BFS={tiny['bfs_legs']}; DFS={tiny['dfs_legs']}")
    print(f"Median milliseconds: BFS={tiny['bfs_median_ms']:.6f}; "
          f"DFS={tiny['dfs_median_ms']:.6f}")
    counts = tiny["instrumented_bfs"]
    print(f"BFS work: reached={counts['reached_nodes']}; "
          f"expanded={counts['expanded_nodes']}; examined edges={counts['examined_edges']}")
    print(f"Valid path edges: {tiny['path_edges_verified']}; "
          f"instrumented/production leg counts agree: "
          f"{tiny['instrumented_bfs_matches_production_leg_count']}")
    print(fill(
        "BFS explores airports in increasing leg count, so it reaches E in two "
        "legs. DFS follows the B branch first and returns a valid three-leg route. "
        "This demonstrates a correctness difference, not a universal speed advantage.",
        width=112,
    ))

    print("\nFULL-DATA QUERY COMPARISON (median milliseconds)")
    print(f"{'Query':<14} {'BFS legs':>8} {'DFS legs':>8} {'BFS ms':>11} "
          f"{'DFS ms':>11} {'Reached':>8} {'Expanded':>8} {'Edges':>8} {'Checks':>11}")
    print("Checks show valid path edges / agreement with instrumented BFS leg count.")
    for query in report["real_data_queries"]:
        label = f"{query['start_iata']} -> {query['destination_iata']}"
        counts = query["instrumented_bfs"]
        checks = (f"{query['path_edges_verified']}/"
                  f"{query['instrumented_bfs_matches_production_leg_count']}")
        print(f"{label:<14} {query['bfs_legs']!s:>8} {query['dfs_legs']!s:>8} "
              f"{query['bfs_median_ms']:>11.6f} {query['dfs_median_ms']:>11.6f} "
              f"{counts['reached_nodes']:>8} {counts['expanded_nodes']:>8} "
              f"{counts['examined_edges']:>8} {checks:>11}")

    print("\nFULL COMPUTED ROUTES (OpenFlights airport IDs; no vertices omitted)")
    for query in report["real_data_queries"]:
        print(f"{query['start_iata']} ({query['start_id']}) -> "
              f"{query['destination_iata']} ({query['destination_id']}):")
        _print_path("  BFS", query["bfs_path"])
        _print_path("  DFS", query["dfs_path"])

    print("\nSYNTHETIC SCALING (production BFS median milliseconds)")
    print(f"{'Shape':<12} {'V':>6} {'E':>6} {'Query':<14} {'Legs':>6} "
          f"{'BFS ms':>11} {'Reached':>8} {'Expanded':>8} {'Edges':>8} {'Checks':>11}")
    for row in report["synthetic_scaling"]:
        query = f"{row['start_id']} -> {row['destination_id']}"
        checks = (f"{row['path_edges_verified']}/"
                  f"{row['instrumented_bfs_matches_production_leg_count']}")
        print(f"{row['shape']:<12} {row['vertices']:>6} {row['edges']:>6} "
              f"{query:<14} {row['bfs_legs']:>6} {row['bfs_median_ms']:>11.6f} "
              f"{row['reached_nodes']:>8} {row['expanded_nodes']:>8} "
              f"{row['examined_edges']:>8} {checks:>11}")
    print("The synthetic chains and binary trees are sparse: E = V - 1.")
    print("\nINTERPRETATION")
    print(fill(report["interpretation"], width=112))
    print("DFS path lengths depend on neighbor order. Timings vary between runs and computers.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=PROJECT_ROOT / "data")
    parser.add_argument("--repetitions", type=int, default=7)
    args = parser.parse_args(argv)
    if args.repetitions < 1:
        parser.error("--repetitions must be at least 1")
    result = run_benchmark(args.data_dir, args.repetitions)
    print_report(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
