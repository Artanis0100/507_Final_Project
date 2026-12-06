"""Verify useful UI behavior with Streamlit's in-process testing API."""

import csv
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def app(tmp_path, monkeypatch):
    names = ["Alpha", "Bravo", "Charlie", "Delta", "Echo"]
    codes = ["AAA", "BBB", "CCC", "DDD", "EEE"]
    with (tmp_path / "airports.dat").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        for number, (name, code) in enumerate(zip(names, codes), start=1):
            writer.writerow([
                number, f"{name} Airport", f"{name} City", "Testland", code,
                f"K{code}", 0, 0, 0, 0, "U", "Etc/UTC", "airport", "OurAirports",
            ])
    with (tmp_path / "routes.dat").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        for source, destination in [(1, 2), (1, 3), (2, 3), (3, 4)]:
            writer.writerow([
                "XX", 1, codes[source - 1], source, codes[destination - 1],
                destination, "", 0, "",
            ])
    monkeypatch.setenv("AIRPORT_EXPLORER_DATA_DIR", str(tmp_path))
    return AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=10
    ).run()


def choose_route(app, departure, arrival, source_id, destination_id):
    app.text_input(key="route_source_search").input(departure)
    app.text_input(key="route_destination_search").input(arrival)
    app.run()
    app.selectbox(key="route_source").select(source_id)
    app.selectbox(key="route_destination").select(destination_id)
    app.run()
    assert not app.button(key="route_button").disabled
    app.button(key="route_button").click().run()
    assert not app.exception


def test_search_displays_only_matching_airports(app):
    assert not app.exception
    app.text_input(key="airport_search").input("Alpha").run()
    assert not app.exception
    assert app.dataframe[0].value["Airport"].tolist() == ["Alpha Airport"]


def test_direct_destinations_show_neighbor_metadata(app):
    app.text_input(key="direct_airport_search").input("Alpha").run()
    app.selectbox(key="direct_airport").select("1").run()
    assert not app.button(key="direct_button").disabled
    app.button(key="direct_button").click().run()
    assert not app.exception
    assert app.dataframe[0].value["Airport"].tolist() == [
        "Bravo Airport", "Charlie Airport"
    ]


def test_route_shows_reconstructed_path_and_counts(app):
    choose_route(app, "Alpha", "Delta", "1", "4")
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Flight legs"] == "2"
    assert metrics["Transfers"] == "1"
    assert app.dataframe[0].value["Airport"].tolist() == [
        "Alpha Airport", "Charlie Airport", "Delta Airport"
    ]


def test_disconnected_route_has_clear_message(app):
    choose_route(app, "Alpha", "Echo", "1", "5")
    assert any("No connection found" in message.value for message in app.info)
    assert not app.dataframe


def test_same_airport_needs_zero_flights(app):
    choose_route(app, "Alpha", "Alpha", "1", "1")
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Flight legs"] == "0"
    assert metrics["Transfers"] == "0"
    assert app.dataframe[0].value["Airport"].tolist() == ["Alpha Airport"]


def test_unmatched_departure_disables_direct_query(app):
    app.text_input(key="direct_airport_search").input("UNKNOWN").run()
    assert not app.exception
    assert app.button(key="direct_button").disabled
    assert app.selectbox(key="direct_airport").disabled


def random_table(app):
    """Read the actual st.html output as a table, including escaped text."""
    from xml.etree import ElementTree

    assert len(app.html) == 1
    return ElementTree.fromstring(f"<root>{app.html[0].value}</root>")


def test_random_routes_render_exact_leg_columns_and_distinct_rows(app):
    assert app.number_input(key="random_legs").value == 2
    app.button(key="random_routes_button").click().run()
    assert not app.exception
    table = random_table(app)
    assert [cell.text for cell in table.findall(".//thead/tr/th")] == [
        "Route #", "Departure", "Transfer 1", "Arrival"
    ]
    rows = table.findall(".//tbody/tr")
    assert len(rows) == 3
    assert all(len(row) == 4 for row in rows)
    paths = {
        tuple(cell.text.split(" · ")[0] for cell in list(row)[1:])
        for row in rows
    }
    assert paths == {
        ("AAA", "BBB", "CCC"), ("AAA", "CCC", "DDD"), ("BBB", "CCC", "DDD")
    }


def test_fewer_than_ten_are_called_all_only_after_exhaustive_search(app):
    app.button(key="random_routes_button").click().run()
    assert not app.exception
    assert any("Showing all 3 routes" in message.value for message in app.success)
    assert app.session_state["random_route_sample"]["result"].exhausted


def test_changed_leg_count_hides_stale_table_until_generated(app):
    app.button(key="random_routes_button").click().run()
    assert app.html
    app.number_input(key="random_legs").set_value(3).run()
    assert not app.exception
    assert not app.html
    assert any("leg count changed" in message.value for message in app.info)
    app.button(key="random_routes_button").click().run()
    assert not app.exception
    table = random_table(app)
    assert len(table.findall(".//tbody/tr")) == 1
    assert [cell.text for cell in table.findall(".//thead/tr/th")] == [
        "Route #", "Departure", "Transfer 1", "Transfer 2", "Arrival"
    ]


def test_proven_empty_query_clears_previous_table(app):
    app.button(key="random_routes_button").click().run()
    assert app.html
    app.number_input(key="random_legs").set_value(4).run()
    app.button(key="random_routes_button").click().run()
    assert not app.exception
    assert not app.html
    assert any("No routes with exactly 4 flight legs exist" in message.value for message in app.info)


def test_unrelated_reruns_preserve_sample_and_generate_again_resamples(app, monkeypatch):
    from airport_explorer.service import AirportExplorer

    calls = []
    original = AirportExplorer.sample_routes

    def counted_sample(self, legs, limit=10, **kwargs):
        calls.append((legs, limit))
        return original(self, legs, limit=limit, **kwargs)

    monkeypatch.setattr(AirportExplorer, "sample_routes", counted_sample)
    app.button(key="random_routes_button").click().run()
    first_html = app.html[0].value
    assert calls == [(2, 10)]
    app.text_input(key="airport_search").input("Alpha").run()
    assert not app.exception
    assert app.html[0].value == first_html
    assert calls == [(2, 10)]
    app.button(key="random_routes_button").click().run()
    assert not app.exception
    assert calls == [(2, 10), (2, 10)]


@pytest.mark.parametrize("stop_reason", ["search_budget", "time_limit"])
@pytest.mark.parametrize("count", [0, 1])
def test_limited_search_never_claims_all_routes_or_proven_absence(
    app, monkeypatch, stop_reason, count
):
    from airport_explorer.service import AirportExplorer, AirportRouteSample

    def limited_sample(self, legs, limit=10, **kwargs):
        routes = (
            (self.airports["1"], self.airports["2"], self.airports["3"]),
        ) if count else ()
        return AirportRouteSample(routes, stop_reason, examined_edges=1)

    monkeypatch.setattr(AirportExplorer, "sample_routes", limited_sample)
    app.button(key="random_routes_button").click().run()
    assert not app.exception
    assert app.warning
    assert not app.success
    assert any("may" in message.value and "exist" in message.value for message in app.warning)
    assert all("No routes with" not in message.value for message in app.info)
    if count:
        assert len(random_table(app).findall(".//tbody/tr")) == 1
    else:
        assert not app.html
