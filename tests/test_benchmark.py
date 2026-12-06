"""Check evaluation evidence so the benchmark cannot silently mislabel routes."""

import pytest

from scripts.benchmark import (
    first_found_dfs,
    instrumented_bfs,
    synthetic_connections,
    tiny_counterexample,
    valid_path,
)


def test_tiny_counterexample_really_distinguishes_shortest_from_first_found():
    evidence = tiny_counterexample(repetitions=1)
    assert evidence["bfs_path"] == ["A", "C", "E"]
    assert evidence["dfs_path"] == ["A", "B", "D", "E"]
    assert evidence["bfs_legs"] == 2
    assert evidence["dfs_legs"] == 3


def test_path_validator_rejects_reversed_edges_and_wrong_endpoints():
    graph = {"A": ["B"], "B": []}
    assert valid_path(graph, ["A", "B"], "A", "B")
    assert not valid_path(graph, ["B", "A"], "B", "A")
    assert not valid_path(graph, ["A", "B"], "B", "A")
    assert not valid_path(graph, None, "A", "B")
    assert not valid_path(graph, [], "A", "B")
    assert not valid_path(graph, ["missing"], "missing", "missing")


def test_baselines_handle_cycle_unreachable_and_same_endpoint():
    graph = {"A": ["B"], "B": ["A"], "isolated": []}
    counted = instrumented_bfs(graph, "A", "isolated")
    assert counted.path is None
    assert counted.reached_nodes == 2
    assert counted.expanded_nodes == 2
    assert counted.examined_edges == 2
    assert first_found_dfs(graph, "A", "isolated") is None
    assert first_found_dfs(graph, "A", "A") == ["A"]
    same = instrumented_bfs(graph, "A", "A")
    assert (same.path, same.reached_nodes, same.expanded_nodes, same.examined_edges) == (["A"], 1, 0, 0)
    with pytest.raises(ValueError):
        first_found_dfs(graph, "missing", "A")


def test_dfs_handles_long_chain_without_python_recursion():
    graph = synthetic_connections(5000, "chain")
    path = first_found_dfs(graph, "v0", "v4999")
    assert len(path) == 5000
    assert valid_path(graph, path, "v0", "v4999")


@pytest.mark.parametrize("shape", ["chain", "binary_tree"])
@pytest.mark.parametrize("size", [2, 17, 100])
def test_scaling_graphs_require_visiting_each_edge_to_discover_last_node(shape, size):
    graph = synthetic_connections(size, shape)
    counted = instrumented_bfs(graph, "v0", f"v{size - 1}")
    assert len(graph) == size
    assert counted.reached_nodes == size
    assert counted.examined_edges == size - 1
    assert valid_path(graph, counted.path, "v0", f"v{size - 1}")
