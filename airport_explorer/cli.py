"""A small command-line interface for the historical airport network."""

import argparse
import csv
from pathlib import Path
import sys

from airport_explorer.service import AirportExplorer


HISTORY = "OpenFlights historical route snapshot (2014); no schedules or fares."


def _print_airport(airport) -> None:
    """Show enough metadata to distinguish airports with similar names."""
    codes = "/".join(code for code in (airport.iata, airport.icao) if code)
    location = ", ".join(part for part in (airport.city, airport.country) if part)
    print(f"{airport.airport_id}: {airport.name} [{codes or 'no code'}] - {location}")


def _print_airports(airports) -> None:
    if not airports:
        print("No matching airports.")
        return
    print(f"{len(airports)} airport(s):")
    for airport in airports:
        _print_airport(airport)


def _search(explorer: AirportExplorer, query: str, country: str | None = None) -> None:
    _print_airports(explorer.search_airports(query, country))


def _direct(explorer: AirportExplorer, identifier: str) -> None:
    source = explorer.get_airport(identifier)
    print(f"Direct destinations from {source.label}:")
    destinations = explorer.direct_destinations(source.airport_id)
    if not destinations:
        print("No outgoing connections in this dataset.")
        return
    _print_airports(destinations)


def _route(explorer: AirportExplorer, source: str, destination: str) -> None:
    route = explorer.find_route(source, destination)
    if route is None:
        print("No connection found in this dataset.")
        return
    print("Fewest-leg route:")
    for step, airport in enumerate(route, start=1):
        print(f"  {step}. {airport.label}")
    legs = len(route) - 1
    print(f"Flight legs: {legs}; transfers: {max(legs - 1, 0)}")


def _stats(explorer: AirportExplorer) -> None:
    print(f"Airports: {explorer.network.airport_count}")
    print(f"Directed connections: {explorer.network.route_count}")
    print("Data preparation:")
    for name, count in explorer.report.to_dict().items():
        print(f"  {name.replace('_', ' ').capitalize()}: {count}")


def _interactive(explorer: AirportExplorer) -> None:
    """Keep the menu running after ordinary input errors."""
    while True:
        print("\n1. Search airports\n2. Direct destinations\n3. Fewest-leg route")
        print("4. Dataset overview\n0. Exit")
        choice = input("Choose 0-4: ").strip()
        try:
            if choice == "0":
                print("Goodbye.")
                return
            if choice == "1":
                query = input("Airport name, city, country, code, or ID: ").strip()
                if not query:
                    print("Enter a search term to avoid listing every airport.")
                    continue
                _search(explorer, query)
            elif choice == "2":
                _direct(explorer, input("Departure airport ID, IATA, or ICAO: "))
            elif choice == "3":
                source = input("Departure airport ID, IATA, or ICAO: ")
                destination = input("Arrival airport ID, IATA, or ICAO: ")
                _route(explorer, source, destination)
            elif choice == "4":
                _stats(explorer)
            else:
                print("Choose one of the listed numbers.")
        except ValueError as error:
            print(f"Error: {error}")


def main(argv: list[str] | None = None, default_data_dir: Path | None = None) -> int:
    """Return an exit code; the entry-point script handles SystemExit."""
    parser = argparse.ArgumentParser(
        description="Search airports and find fewest-leg historical connections."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=default_data_dir or Path(__file__).resolve().parents[1] / "data",
        help="directory containing airports.dat and routes.dat",
    )
    commands = parser.add_subparsers(dest="command")
    search = commands.add_parser("search", help="search airport metadata")
    search.add_argument("query", help="name, city, country, airport code, or ID")
    search.add_argument("--country", help="limit results to an exact country name")
    direct = commands.add_parser("direct", help="list outgoing direct destinations")
    direct.add_argument("airport", help="airport ID, IATA, or ICAO")
    route = commands.add_parser("route", help="find a route with the fewest legs")
    route.add_argument("source", help="departure airport ID, IATA, or ICAO")
    route.add_argument("destination", help="arrival airport ID, IATA, or ICAO")
    commands.add_parser("stats", help="show dataset and cleaning counts")
    args = parser.parse_args(argv)

    try:
        explorer = AirportExplorer.from_directory(args.data_dir)
        print(HISTORY)
        if args.command == "search":
            _search(explorer, args.query, args.country)
        elif args.command == "direct":
            _direct(explorer, args.airport)
        elif args.command == "route":
            _route(explorer, args.source, args.destination)
        elif args.command == "stats":
            _stats(explorer)
        else:
            _interactive(explorer)
    except (OSError, ValueError, csv.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye.")
    return 0
