"""Exercise commands against a tiny real CSV dataset, not a mocked service."""

import csv

import pytest

from airport_explorer.cli import main


@pytest.fixture
def sample_data(tmp_path):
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
    return tmp_path


def test_search_matches_metadata_and_country_filter(sample_data, capsys):
    assert main(["--data-dir", str(sample_data), "search", "alpha"]) == 0
    output = capsys.readouterr().out
    assert "Alpha Airport" in output
    assert "Bravo Airport" not in output
    assert "2014" in output
    assert main([
        "--data-dir", str(sample_data), "search", "alpha", "--country", "Elsewhere"
    ]) == 0
    assert "No matching airports" in capsys.readouterr().out


def test_direct_destinations_use_outgoing_edges(sample_data, capsys):
    assert main(["--data-dir", str(sample_data), "direct", "aaa"]) == 0
    output = capsys.readouterr().out
    assert "Bravo Airport" in output
    assert "Charlie Airport" in output
    assert "Delta Airport" not in output


def test_route_reports_minimum_legs_and_transfers(sample_data, capsys):
    assert main(["--data-dir", str(sample_data), "route", "AAA", "DDD"]) == 0
    output = capsys.readouterr().out
    assert "Alpha Airport" in output
    assert "Charlie Airport" in output
    assert "Delta Airport" in output
    assert "Bravo Airport" not in output
    assert "Flight legs: 2; transfers: 1" in output


@pytest.mark.parametrize("destination", ["AAA", "EEE"])
def test_zero_leg_route_and_disconnected_destination(sample_data, capsys, destination):
    assert main(["--data-dir", str(sample_data), "route", "AAA", destination]) == 0
    output = capsys.readouterr().out
    if destination == "AAA":
        assert "Flight legs: 0; transfers: 0" in output
    else:
        assert "No connection found" in output


def test_no_outgoing_connections_is_friendly(sample_data, capsys):
    assert main(["--data-dir", str(sample_data), "direct", "EEE"]) == 0
    assert "No outgoing connections" in capsys.readouterr().out


def test_unknown_airport_has_friendly_error_and_nonzero_exit(sample_data, capsys):
    assert main(["--data-dir", str(sample_data), "route", "UNKNOWN", "DDD"]) == 2
    error = capsys.readouterr().err
    assert "Unknown airport" in error
    assert "Traceback" not in error


def test_missing_data_has_friendly_error_and_nonzero_exit(tmp_path, capsys):
    assert main(["--data-dir", str(tmp_path), "stats"]) == 2
    error = capsys.readouterr().err
    assert "Error:" in error
    assert "Traceback" not in error


def test_stats_reports_graph_size(sample_data, capsys):
    assert main(["--data-dir", str(sample_data), "stats"]) == 0
    output = capsys.readouterr().out
    assert "Airports: 5" in output
    assert "Directed connections: 4" in output


def test_interactive_menu_recovers_after_bad_input(sample_data, capsys, monkeypatch):
    answers = iter(["wrong", "2", "UNKNOWN", "1", "Alpha", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    assert main(["--data-dir", str(sample_data)]) == 0
    output = capsys.readouterr().out
    assert "Choose one of the listed numbers" in output
    assert "Unknown airport" in output
    assert "Alpha Airport" in output
    assert "Goodbye" in output
