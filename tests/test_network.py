"""Small graphs check shortestness independently of the BFS implementation."""

from itertools import combinations, permutations

import pytest

from airport_explorer import FlightNetwork


def test_bfs_beats_first_path_dfs_in_both_branch_orders():
    for neighbors in (["B", "C"], ["C", "B"]):
        network = FlightNetwork(
            {"A": neighbors, "B": ["D"], "C": ["E"], "D": ["E"]}
        )
        assert network.shortest_path("A", "E") == ["A", "C", "E"]


def test_direct_route_beats_a_longer_connection():
    network = FlightNetwork({"A": ["B", "D"], "B": ["C"], "C": ["D"]})
    assert network.shortest_path("A", "D") == ["A", "D"]


def test_direction_and_isolated_airports():
    network = FlightNetwork({"A": ["B"], "Z": []})
    assert network.shortest_path("A", "B") == ["A", "B"]
    assert network.shortest_path("B", "A") is None
    assert network.shortest_path("A", "Z") is None
    assert network.direct_destinations("B") == ()
    assert network.direct_destinations("Z") == ()
    assert network.airport_count == 3
    assert network.route_count == 1


def test_cycles_and_self_loops_do_not_repeat_airports():
    network = FlightNetwork(
        {"A": ["A", "B"], "B": ["A", "C"], "C": ["B", "D"], "D": ["A"], "Z": []}
    )
    assert network.shortest_path("A", "D") == ["A", "B", "C", "D"]
    assert network.shortest_path("A", "Z") is None


def test_known_same_airport_has_zero_legs():
    network = FlightNetwork({"A": ["B"], "Z": []})
    assert network.shortest_path("A", "A") == ["A"]
    assert network.shortest_path("B", "B") == ["B"]
    assert network.shortest_path("Z", "Z") == ["Z"]


@pytest.mark.parametrize("endpoints", [("?", "A"), ("A", "?"), ("?", "?")])
def test_unknown_route_endpoints_raise_clear_error(endpoints):
    network = FlightNetwork({"A": []})
    with pytest.raises(ValueError, match="Unknown airport ID"):
        network.shortest_path(*endpoints)


def test_unknown_direct_destination_query_raises_clear_error():
    with pytest.raises(ValueError, match="Unknown airport ID"):
        FlightNetwork({}).direct_destinations("?")


def test_either_equal_shortest_route_is_valid():
    network = FlightNetwork({"A": ["B", "C"], "B": ["D"], "C": ["D"]})
    assert network.shortest_path("A", "D") in (["A", "B", "D"], ["A", "C", "D"])


def test_graph_is_copied_deduplicated_and_read_only():
    connections = {"B": ["C"], "A": ["C", "B", "B"]}
    network = FlightNetwork(connections)
    connections["A"].clear()
    connections["B"].append("A")
    assert dict(network.connections) == {"A": ("B", "C"), "B": ("C",), "C": ()}
    assert network.route_count == 3
    assert network.direct_destinations("A") == ("B", "C")
    with pytest.raises(TypeError):
        network.connections["A"] = ()
    assert network.shortest_path("B", "A") is None


def test_queries_do_not_share_visited_state_or_mutate_routes():
    network = FlightNetwork({"A": ["B", "C"], "B": ["D"], "C": ["D"], "Z": []})
    before = dict(network.connections)
    first = network.shortest_path("A", "D")
    assert network.shortest_path("B", "D") == ["B", "D"]
    assert network.shortest_path("A", "Z") is None
    assert network.shortest_path("A", "D") == first
    first.clear()
    assert len(network.shortest_path("A", "D")) == 3
    assert dict(network.connections) == before


def _exhaustive_minimum_legs(connections, start, destination):
    """Independent oracle: enumerate simple paths, with no queue or BFS."""
    if start == destination:
        return 0
    intermediate = set(connections) - {start, destination}
    for count in range(len(intermediate) + 1):
        for middle in permutations(intermediate, count):
            candidate = (start, *middle, destination)
            if all(right in connections[left] for left, right in zip(candidate, candidate[1:])):
                return len(candidate) - 1
    return None


def test_all_three_airport_directed_graphs_match_exhaustive_oracle():
    nodes = ("A", "B", "C")
    possible_edges = [(left, right) for left in nodes for right in nodes if left != right]
    # All 64 graphs include empty graphs, cycles, ties, and disconnected nodes.
    for edge_count in range(len(possible_edges) + 1):
        for edges in combinations(possible_edges, edge_count):
            connections = {node: set() for node in nodes}
            for left, right in edges:
                connections[left].add(right)
            network = FlightNetwork(connections)
            for start in nodes:
                for destination in nodes:
                    expected_legs = _exhaustive_minimum_legs(connections, start, destination)
                    route = network.shortest_path(start, destination)
                    if expected_legs is None:
                        assert route is None, (edges, start, destination, route)
                    else:
                        assert route is not None
                        assert route[0] == start and route[-1] == destination
                        assert all(b in connections[a] for a, b in zip(route, route[1:]))
                        assert len(route) - 1 == expected_legs, (edges, route)
