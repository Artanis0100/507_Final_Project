"""Acceptance checks against the shipped, pinned real-world data snapshot."""

import hashlib
import json
from pathlib import Path

import pytest

from airport_explorer.service import AirportExplorer


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def real_explorer():
    return AirportExplorer.from_directory(DATA_DIR)


@pytest.mark.parametrize("filename", ["airports.dat", "routes.dat"])
def test_raw_data_matches_recorded_source_bytes(filename):
    metadata = json.loads((DATA_DIR / "source_metadata.json").read_text(encoding="utf-8"))
    expected = metadata["files"][filename]
    content = (DATA_DIR / filename).read_bytes()
    assert len(content) == expected["bytes"]
    assert hashlib.sha256(content).hexdigest() == expected["sha256"]


def test_full_snapshot_counts_match_pinned_cleaning_contract(real_explorer):
    report = real_explorer.report
    assert report.airport_rows == report.airports_loaded == 7698
    assert report.airport_rows_skipped == 0
    assert report.route_rows == 67663
    assert (report.route_rows_skipped, report.duplicate_routes, report.unique_routes) == (
        904, 29853, 36906
    )
    assert real_explorer.network.airport_count == 7698
    assert real_explorer.network.route_count == 36906


@pytest.mark.parametrize("source,destination,legs", [("DTW", "LHR", 1), ("DTW", "PPG", 3)])
def test_real_routes_join_metadata_and_have_expected_minimum_legs(
    real_explorer, source, destination, legs
):
    route = real_explorer.find_route(source, destination)
    assert route is not None
    assert route[0].iata == source
    assert route[-1].iata == destination
    assert len(route) - 1 == legs
    assert all(airport.name for airport in route)
    assert all(
        right.airport_id in real_explorer.network.direct_destinations(left.airport_id)
        for left, right in zip(route, route[1:])
    )
