"""CSV fixtures check the data contract without network access or real files."""

import csv
import json
from dataclasses import FrozenInstanceError

import pytest

from airport_explorer import Airport, load_data


def airport_row(
    airport_id="1", name="Alpha Airport", *, city="Alpha City", country="Testland",
    iata="AAA", icao="AAAA", latitude="12.5", longitude="-40", kind="airport"
):
    return [
        airport_id, name, city, country, iata, icao, latitude, longitude,
        "0", "0", "U", "Etc/UTC", kind, "OurAirports"
    ]


def route_row(start="1", destination="2", *, stops="0", airline="XX"):
    return [airline, "1", "AAA", start, "BBB", destination, "", stops, "320"]


def write_data(tmp_path, airports, routes):
    for name, rows in (("airports.dat", airports), ("routes.dat", routes)):
        with (tmp_path / name).open("w", encoding="utf-8", newline="") as output:
            csv.writer(output).writerows(rows)
    return tmp_path


def test_joins_by_ids_preserves_direction_and_keeps_isolated_airports(tmp_path):
    data_dir = write_data(
        tmp_path,
        [airport_row("1"), airport_row("2", "Beta Airport"), airport_row("3", "Isolated")],
        [route_row("1", "2")],
    )
    airports, network, report = load_data(data_dir)
    assert set(airports) == {"1", "2", "3"}
    assert network.airport_count == 3
    assert network.route_count == 1
    assert network.shortest_path("1", "2") == ["1", "2"]
    assert network.shortest_path("2", "1") is None
    assert network.direct_destinations("3") == ()
    assert report.airport_rows == report.airports_loaded == 3
    assert report.airport_rows_skipped == 0
    assert report.route_rows == report.unique_routes == 1


def test_bad_airport_rows_have_reasons_and_first_usable_duplicate_wins(tmp_path):
    records = [
        airport_row("001", "First, International"),
        airport_row("1", "Later duplicate"),
        airport_row("2", "", kind="airport"),
        airport_row("2", "Second Airport"),
        airport_row("3", "Rail Station", kind="station"),
        airport_row("0"),
        airport_row("-4"),
        airport_row("1.0"),
        airport_row(r"\N"),
        airport_row("4", r"\N"),
        ["too", "few", "fields"],
        airport_row("5") + ["extra"],
    ]
    airports, network, report = load_data(write_data(tmp_path, records, []))
    assert set(airports) == {"1", "2"}
    assert airports["1"].name == "First, International"
    assert airports["2"].name == "Second Airport"
    assert network.airport_count == 2
    assert report.airport_rows == 12
    assert report.airport_rows_skipped == 10
    assert report.airport_skip_reasons == {
        "duplicate_airport_id": 1,
        "invalid_airport_id": 4,
        "invalid_field_count": 2,
        "missing_name": 2,
        "not_airport": 1,
    }


@pytest.mark.parametrize("invalid_id", ["", "0", "000", "-1", "+1", "1.0", "1e2", r"\N", "１２"])
def test_airport_ids_must_be_positive_ascii_digits(tmp_path, invalid_id):
    airports, _, report = load_data(write_data(tmp_path, [airport_row(invalid_id)], []))
    assert airports == {}
    assert report.airport_skip_reasons["invalid_airport_id"] == 1


def test_missing_optional_codes_location_and_coordinates_keep_airport(tmp_path):
    airports, _, _ = load_data(
        write_data(
            tmp_path,
            [airport_row("1", iata=r"\N", icao="", city=r"\N", country="", latitude="NaN", longitude="181")],
            [],
        )
    )
    airport = airports["1"]
    assert airport.iata is None and airport.icao is None
    assert airport.city == airport.country == ""
    assert airport.latitude is None and airport.longitude is None
    assert "Alpha Airport" in airport.label and "ID 1" in airport.label
    assert json.loads(json.dumps(airport.to_dict()))["latitude"] is None
    with pytest.raises(FrozenInstanceError):
        airport.name = "Changed"


@pytest.mark.parametrize("latitude,longitude", [("-90", "180"), ("90", "-180"), ("0", "0")])
def test_coordinate_boundaries_are_valid(tmp_path, latitude, longitude):
    airports, _, _ = load_data(
        write_data(tmp_path, [airport_row(latitude=latitude, longitude=longitude)], [])
    )
    assert airports["1"].latitude == float(latitude)
    assert airports["1"].longitude == float(longitude)


@pytest.mark.parametrize("latitude,longitude", [("91", "-181"), ("inf", "-inf"), (r"\N", "bad")])
def test_unusable_coordinates_become_none(tmp_path, latitude, longitude):
    airports, _, _ = load_data(
        write_data(tmp_path, [airport_row(latitude=latitude, longitude=longitude)], [])
    )
    assert airports["1"].latitude is None and airports["1"].longitude is None


def test_route_cleaning_merges_airlines_and_reports_every_record(tmp_path):
    airports = [airport_row("1"), airport_row("2"), airport_row("3")]
    routes = [
        route_row("001", " 02 "),
        route_row("1", "2", airline="YY"),
        route_row("2", "1"),
        route_row("1", "3", stops=" 0 "),
        route_row("1", "1"),
        route_row("1", "999"),
        route_row(r"\N", "2"),
        route_row("1", "+2"),
        route_row("1", "2", stops="1"),
        route_row("1", "2", stops="0.0"),
        route_row("1", "2", stops="00"),
        route_row("1", "2", stops="+0"),
        route_row("1", "2", stops=r"\N"),
        ["wrong", "width"],
    ]
    _, network, report = load_data(write_data(tmp_path, airports, routes))
    assert dict(network.connections) == {"1": ("2", "3"), "2": ("1",), "3": ()}
    assert report.route_rows == 14
    assert report.unique_routes == 3
    assert report.duplicate_routes == 1
    assert report.route_rows_skipped == 10
    assert report.route_skip_reasons == {
        "invalid_field_count": 1,
        "invalid_or_nonzero_stops": 5,
        "invalid_airport_id": 2,
        "unknown_airport": 1,
        "self_loop": 1,
    }
    assert report.route_rows == report.unique_routes + report.duplicate_routes + report.route_rows_skipped
    assert report.airport_rows == report.airports_loaded + report.airport_rows_skipped
    serialized = report.to_dict()
    assert json.loads(json.dumps(serialized))["unique_routes"] == 3
    serialized["route_skip_reasons"].clear()
    assert report.route_skip_reasons["self_loop"] == 1
    with pytest.raises(TypeError):
        report.route_skip_reasons["self_loop"] = 99


def test_routes_cannot_reference_discarded_airports(tmp_path):
    _, network, report = load_data(
        write_data(tmp_path, [airport_row("1"), airport_row("2", kind="station")], [route_row()])
    )
    assert network.route_count == 0
    assert report.route_skip_reasons == {"unknown_airport": 1}


def test_blank_csv_records_are_counted_as_bad_width(tmp_path):
    _, _, report = load_data(write_data(tmp_path, [airport_row(), []], [[]]))
    assert report.airport_rows == 2
    assert report.airport_skip_reasons == {"invalid_field_count": 1}
    assert report.route_rows == 1
    assert report.route_skip_reasons == {"invalid_field_count": 1}


@pytest.mark.parametrize("missing", ["airports.dat", "routes.dat"])
def test_missing_source_file_has_clear_error(tmp_path, missing):
    other = "routes.dat" if missing == "airports.dat" else "airports.dat"
    (tmp_path / other).write_text("", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match=missing):
        load_data(tmp_path)


@pytest.mark.parametrize("malformed", ["airports.dat", "routes.dat"])
def test_broken_csv_quotes_fail_clearly(tmp_path, malformed):
    write_data(tmp_path, [airport_row()], [])
    (tmp_path / malformed).write_text('"unclosed field\n', encoding="utf-8")
    with pytest.raises(ValueError, match=f"Cannot parse {malformed}.*CSV"):
        load_data(tmp_path)


def test_invalid_utf8_fails_clearly(tmp_path):
    write_data(tmp_path, [], [])
    (tmp_path / "airports.dat").write_bytes(b"\xff\xfe\x00")
    with pytest.raises(ValueError, match="Cannot parse airports.dat.*UTF-8 CSV"):
        load_data(tmp_path)


def test_empty_valid_files_produce_an_empty_catalog_and_network(tmp_path):
    airports, network, report = load_data(write_data(tmp_path, [], []))
    assert airports == {}
    assert network.airport_count == network.route_count == 0
    assert report.airport_rows == report.route_rows == 0


def test_label_prefers_iata_then_icao_and_identifies_duplicate_names():
    first = Airport("1", "Same Name", "City", "Country", "AAA", "AAAA")
    second = Airport("2", "Same Name", "City", "Country", None, "BBBB")
    assert first.label.startswith("AAA - Same Name")
    assert second.label.startswith("BBBB - Same Name")
    assert first.label != second.label
