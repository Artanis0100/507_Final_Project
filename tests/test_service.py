"""Test metadata lookup, search and the graph-to-airport join."""

import pytest

from airport_explorer.loader import LoadReport
from airport_explorer.models import Airport
from airport_explorer.network import FlightNetwork
from airport_explorer.service import AirportExplorer


@pytest.fixture
def explorer():
    airports = {
        "1": Airport("1", "Alpha Airport", "Detroit", "United States", "AAA", "KAAA"),
        "2": Airport("2", "Bravo Airport", "London", "United Kingdom", "BBB", "EGBB"),
        "3": Airport("3", "No Code Field", "Detroit", "United States", None, None),
        "4": Airport("4", "Island Airport", "Island", "Canada", "CCC", "CCCC"),
    }
    network = FlightNetwork({"1": ["2", "3"], "3": ["2"], "4": []})
    report = LoadReport(4, 4, 0, 3, 0, 0, 3)
    return AirportExplorer(airports, network, report)


@pytest.mark.parametrize(
    "query,expected", [("DETROIT", {"1", "3"}), ("Alpha", {"1"}),
                       ("kAaA", {"1"}), ("bbb", {"2"}), ("3", {"3"}),
                       ("United Kingdom", {"2"}), ("missing", set())]
)
def test_search_covers_metadata_and_codes(explorer, query, expected):
    assert {airport.airport_id for airport in explorer.search_airports(query)} == expected


def test_blank_search_and_exact_country_filter(explorer):
    assert len(explorer.search_airports("  ")) == 4
    assert {a.airport_id for a in explorer.search_airports("", "united states")} == {"1", "3"}
    assert explorer.search_airports("", "United") == []


@pytest.mark.parametrize("identifier", ["1", "001", " aaa ", "kaaa"])
def test_resolves_id_and_codes(explorer, identifier):
    assert explorer.get_airport(identifier).airport_id == "1"


@pytest.mark.parametrize("identifier", ["", "UNKNOWN", "0", "9" * 5000])
def test_unknown_identifier_is_clear_value_error(explorer, identifier):
    with pytest.raises(ValueError, match="Unknown airport"):
        explorer.get_airport(identifier)


def test_direct_destinations_join_real_metadata(explorer):
    destinations = explorer.direct_destinations("AAA")
    assert {a.airport_id for a in destinations} == {"2", "3"}
    assert all(isinstance(airport, Airport) for airport in destinations)
    assert explorer.direct_destinations("BBB") == []


def test_route_returns_ordered_metadata_and_handles_edge_cases(explorer):
    assert [a.airport_id for a in explorer.find_route("AAA", "BBB")] == ["1", "2"]
    assert explorer.find_route("BBB", "AAA") is None
    assert explorer.find_route("AAA", "CCC") is None
    assert [a.airport_id for a in explorer.find_route("AAA", "001")] == ["1"]


def test_duplicate_code_rejected_but_ids_still_work(explorer):
    airports = dict(explorer.airports)
    airports["5"] = Airport("5", "Other Alpha", "Other", "Canada", "AAA", "OTHR")
    connections = dict(explorer.network.connections)
    connections["5"] = []
    ambiguous = AirportExplorer(airports, FlightNetwork(connections), explorer.report)
    with pytest.raises(ValueError, match="ambiguous"):
        ambiguous.get_airport("aaa")
    assert ambiguous.get_airport("5").name == "Other Alpha"


def test_catalog_cannot_be_modified_through_public_mapping(explorer):
    with pytest.raises(TypeError):
        explorer.airports["new"] = explorer.airports["1"]


def test_mismatched_catalog_and_graph_rejected(explorer):
    with pytest.raises(ValueError, match="same IDs"):
        AirportExplorer(explorer.airports, FlightNetwork({"1": []}), explorer.report)


def test_sample_routes_join_every_airport_and_preserve_missing_codes(explorer):
    result = explorer.sample_routes(2, seed=1)
    assert tuple(tuple(airport.airport_id for airport in route) for route in result.routes) == (
        ("1", "3", "2"),
    )
    route = result.routes[0]
    assert all(isinstance(airport, Airport) for airport in route)
    assert route[0].name == "Alpha Airport"
    assert route[1].name == "No Code Field"
    assert route[1].iata is None and route[1].icao is None
    assert route[2].name == "Bravo Airport"
    assert result.stop_reason == "exhausted"
    assert result.exhausted and not result.limited
    assert result.examined_edges >= 2


def test_sample_routes_service_preserves_limit_and_budget_status(explorer):
    limited_count = explorer.sample_routes(1, limit=1, seed=2)
    assert len(limited_count.routes) == 1
    assert limited_count.stop_reason == "limit_reached"
    assert not limited_count.exhausted and not limited_count.limited
    partial = explorer.sample_routes(2, seed=1, max_expansions=1)
    assert partial.routes == ()
    assert partial.stop_reason == "search_budget"
    assert partial.limited and not partial.exhausted
    assert partial.examined_edges == 1
    partial_one = explorer.sample_routes(1, seed=1, max_expansions=1)
    assert len(partial_one.routes) == 1
    assert partial_one.stop_reason == "search_budget"
    assert partial_one.limited and not partial_one.exhausted


def test_sample_routes_service_reports_proven_empty_and_zero_leg_metadata(explorer):
    absent = explorer.sample_routes(100, seed=1)
    assert absent.routes == () and absent.exhausted
    singletons = explorer.sample_routes(0, seed=1)
    assert {route[0].airport_id for route in singletons.routes} == set(explorer.airports)
    assert all(len(route) == 1 for route in singletons.routes)
    assert singletons.exhausted
