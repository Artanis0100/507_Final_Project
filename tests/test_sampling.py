"""Exact-leg route sampling is checked against independent path enumeration."""

from itertools import combinations, permutations

import pytest

import airport_explorer.network as network_module
from airport_explorer.network import FlightNetwork


def _all_simple_routes(connections, legs):
    """Enumerate vertex permutations, independently of production traversal."""
    return {
        route
        for route in permutations(connections, legs + 1)
        if all(right in connections[left] for left, right in zip(route, route[1:]))
    }


def _assert_valid_routes(network, result, legs, limit=10):
    assert isinstance(result.routes, tuple)
    assert len(result.routes) <= limit
    assert len(result.routes) == len(set(result.routes))
    for route in result.routes:
        assert isinstance(route, tuple)
        assert len(route) == legs + 1
        assert len(set(route)) == len(route)
        assert all(airport in network.connections for airport in route)
        assert all(
            destination in network.connections[source]
            for source, destination in zip(route, route[1:])
        )


def test_all_tiny_graphs_return_every_exact_leg_simple_route():
    nodes = ("A", "B", "C")
    possible_edges = [(a, b) for a in nodes for b in nodes if a != b]
    for edge_count in range(len(possible_edges) + 1):
        for edges in combinations(possible_edges, edge_count):
            connections = {node: set() for node in nodes}
            for source, destination in edges:
                connections[source].add(destination)
            network = FlightNetwork(connections)
            for legs in range(4):
                result = network.sample_routes(legs, seed=123)
                _assert_valid_routes(network, result, legs)
                assert set(result.routes) == _all_simple_routes(connections, legs), (edges, legs)
                assert result.stop_reason == "exhausted"
                assert result.exhausted and not result.limited


def test_exact_leg_routes_can_include_a_shortcut_between_their_endpoints():
    network = FlightNetwork({"A": ["B", "C"], "B": ["C"]})
    assert network.shortest_path("A", "C") == ["A", "C"]
    result = network.sample_routes(2, seed=1)
    assert result.routes == (("A", "B", "C"),)
    assert result.exhausted


def test_routes_with_same_endpoints_but_different_intermediates_are_distinct():
    network = FlightNetwork({"A": ["B", "C"], "B": ["D"], "C": ["D"]})
    result = network.sample_routes(2, seed=5)
    assert set(result.routes) == {("A", "B", "D"), ("A", "C", "D")}
    assert result.exhausted


def test_cycles_self_loops_and_duplicate_edges_never_repeat_an_airport():
    network = FlightNetwork({"A": ["A", "B", "B"], "B": ["A", "C"], "C": ["A"]})
    for legs in (1, 2, 3):
        result = network.sample_routes(legs, seed=7)
        _assert_valid_routes(network, result, legs)
        assert set(result.routes) == _all_simple_routes(network.connections, legs)
        assert result.exhausted


def test_more_than_ten_routes_returns_ten_valid_distinct_routes():
    connections = {
        str(source): [str(destination) for destination in range(source + 1, 6)]
        for source in range(6)
    }
    network = FlightNetwork(connections)
    expected = _all_simple_routes(connections, 2)
    assert len(expected) == 20
    result = network.sample_routes(2, seed=42)
    _assert_valid_routes(network, result, 2)
    assert len(result.routes) == 10
    assert set(result.routes) <= expected
    assert result.stop_reason == "limit_reached"
    assert not result.exhausted and not result.limited


def test_requested_limit_and_seed_are_respected_without_mutating_graph():
    network = FlightNetwork(
        {"A": ["B", "C", "D"], "B": ["C", "D"], "C": ["A", "D"], "D": ["B"]}
    )
    before = dict(network.connections)
    first = network.sample_routes(2, limit=3, seed=101)
    second = network.sample_routes(2, limit=3, seed=101)
    _assert_valid_routes(network, first, 2, limit=3)
    assert len(first.routes) == 3
    assert first.routes == second.routes
    assert first.examined_edges == second.examined_edges
    assert dict(network.connections) == before
    assert network.shortest_path("A", "D") == ["A", "D"]


def test_zero_legs_returns_distinct_single_airport_routes():
    network = FlightNetwork({"A": ["B"], "Z": []})
    result = network.sample_routes(0, seed=3)
    assert set(result.routes) == {("A",), ("B",), ("Z",)}
    assert result.exhausted and not result.limited
    _assert_valid_routes(network, result, 0)


def test_zero_legs_respects_limit_when_many_airports_exist():
    network = FlightNetwork({str(index): [] for index in range(12)})
    result = network.sample_routes(0, seed=3)
    _assert_valid_routes(network, result, 0)
    assert len(result.routes) == 10
    assert result.stop_reason == "limit_reached"


@pytest.mark.parametrize("connections,legs", [({}, 0), ({}, 1), ({"A": []}, 1), ({"A": ["B"]}, 1_000_000)])
def test_empty_or_impossibly_long_request_is_proven_exhausted(connections, legs):
    result = FlightNetwork(connections).sample_routes(legs, seed=2)
    assert result.routes == ()
    assert result.exhausted and not result.limited
    assert result.stop_reason == "exhausted"


def test_edge_budget_empty_result_does_not_claim_no_routes_exist():
    # A valid three-leg route exists, but finding it needs at least three edges.
    network = FlightNetwork({"A": ["B"], "B": ["C"], "C": ["D"]})
    result = network.sample_routes(3, seed=1, max_expansions=1)
    assert result.routes == ()
    assert result.stop_reason == "search_budget"
    assert result.limited and not result.exhausted
    assert result.examined_edges == 1
    assert ("A", "B", "C", "D") in _all_simple_routes(network.connections, 3)


def test_edge_budget_keeps_found_routes_without_claiming_they_are_all():
    network = FlightNetwork({"A": ["B"], "B": ["C"]})
    result = network.sample_routes(1, seed=3, max_expansions=1)
    _assert_valid_routes(network, result, 1)
    assert len(result.routes) == 1
    assert result.stop_reason == "search_budget"
    assert result.limited and not result.exhausted
    assert result.examined_edges == 1
    assert len(_all_simple_routes(network.connections, 1)) == 2


def test_deadline_produces_incomplete_status_without_real_sleep(monkeypatch):
    readings = iter((0.0, 10.0))
    monkeypatch.setattr(network_module, "monotonic", lambda: next(readings, 10.0))
    network = FlightNetwork({"A": ["B"], "B": ["C"], "C": ["D"]})
    result = network.sample_routes(3, seed=1, time_limit_seconds=1.0)
    assert result.stop_reason == "time_limit"
    assert result.limited and not result.exhausted
    _assert_valid_routes(network, result, 3)


@pytest.mark.parametrize("value", [-1, 1.0, True, None, "1"])
def test_legs_must_be_nonnegative_integer(value):
    with pytest.raises(ValueError):
        FlightNetwork({"A": ["B"]}).sample_routes(value)


@pytest.mark.parametrize("value", [0, -1, 1.5, True, None, "2"])
def test_limit_must_be_positive_integer(value):
    with pytest.raises(ValueError):
        FlightNetwork({"A": ["B"]}).sample_routes(1, limit=value)


@pytest.mark.parametrize("value", [0, -1, 1.5, True, None, "2"])
def test_expansion_budget_must_be_positive_integer(value):
    with pytest.raises(ValueError):
        FlightNetwork({"A": ["B"]}).sample_routes(1, max_expansions=value)


@pytest.mark.parametrize("value", [0, -1, float("inf"), float("-inf"), float("nan"), True, None, "2"])
def test_time_limit_must_be_finite_positive_number(value):
    with pytest.raises(ValueError):
        FlightNetwork({"A": ["B"]}).sample_routes(1, time_limit_seconds=value)
