"""Read raw OpenFlights CSV snapshots without changing the source files."""

import csv
import math
import re
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

from .models import Airport
from .network import FlightNetwork


@dataclass(frozen=True)
class LoadReport:
    """Count parsed CSV records and explain every discarded record.

    airport_rows = airports_loaded + airport_rows_skipped.
    route_rows = route_rows_skipped + duplicate_routes + unique_routes.
    Duplicate airport IDs count as skipped; duplicate routes are counted
    separately. Each skipped record receives its first applicable reason.
    """

    airport_rows: int
    airports_loaded: int
    airport_rows_skipped: int
    route_rows: int
    route_rows_skipped: int
    duplicate_routes: int
    unique_routes: int
    airport_skip_reasons: Mapping[str, int] = field(
        default_factory=lambda: MappingProxyType({})
    )
    route_skip_reasons: Mapping[str, int] = field(
        default_factory=lambda: MappingProxyType({})
    )

    def to_dict(self) -> dict:
        """Return counts and ordinary dictionaries suitable for JSON output."""
        return {
            "airport_rows": self.airport_rows,
            "airports_loaded": self.airports_loaded,
            "airport_rows_skipped": self.airport_rows_skipped,
            "route_rows": self.route_rows,
            "route_rows_skipped": self.route_rows_skipped,
            "duplicate_routes": self.duplicate_routes,
            "unique_routes": self.unique_routes,
            "airport_skip_reasons": dict(self.airport_skip_reasons),
            "route_skip_reasons": dict(self.route_skip_reasons),
        }


def _clean_text(value: str) -> str:
    value = value.strip()
    return "" if value == r"\N" else value


def _airport_id(value: str) -> str | None:
    """Normalize positive ASCII digit strings; reject missing, signed, or float IDs."""
    value = value.strip()
    if not re.fullmatch(r"[0-9]+", value):
        return None
    # Avoid a size-limited int conversion for unexpectedly long malformed IDs.
    return value.lstrip("0") or None


def _coordinate(value: str, limit: float) -> float | None:
    try:
        number = float(value)
    except ValueError:
        return None
    if not math.isfinite(number) or not -limit <= number <= limit:
        return None
    return number


def _csv_records(path: Path) -> Iterator[list[str]]:
    """Read CSV strictly so broken quoting fails clearly instead of hiding data."""
    reader = None
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            yield from reader
    except (csv.Error, UnicodeError) as error:
        line = reader.line_num if reader is not None else 0
        raise ValueError(f"Cannot parse {path.name} as UTF-8 CSV near line {line}: {error}") from error


def load_data(data_dir: Path) -> tuple[dict[str, Airport], FlightNetwork, LoadReport]:
    """Join airports.dat (14 fields) and routes.dat (9 fields) by airport ID.

    Airport IDs are positive ASCII digits, normalized without leading zeros.
    Airport records need type 'airport', an ID and a name; first usable duplicate
    ID wins. Missing codes become None; missing city/country become empty text.
    Invalid or out-of-range optional coordinates become None.

    Routes require a literal '0' stops field after trimming, two retained airport
    IDs and distinct endpoints. Direction is preserved; airlines and equipment
    do not create separate graph edges. All retained airports remain in the
    network, including airports not used by any valid route. Malformed-width
    records are skipped and reported; broken CSV quoting raises ValueError.
    """
    data_dir = Path(data_dir)
    airports_path = data_dir / "airports.dat"
    routes_path = data_dir / "routes.dat"
    for path in (airports_path, routes_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required OpenFlights data file not found: {path}")

    airports: dict[str, Airport] = {}
    airport_reasons: Counter[str] = Counter()
    airport_rows = 0
    for row in _csv_records(airports_path):
        airport_rows += 1
        if len(row) != 14:
            airport_reasons["invalid_field_count"] += 1
            continue
        if row[12].strip() != "airport":
            airport_reasons["not_airport"] += 1
            continue
        airport_id = _airport_id(row[0])
        if airport_id is None:
            airport_reasons["invalid_airport_id"] += 1
            continue
        name = _clean_text(row[1])
        if not name:
            airport_reasons["missing_name"] += 1
            continue
        if airport_id in airports:
            airport_reasons["duplicate_airport_id"] += 1
            continue
        airports[airport_id] = Airport(
            airport_id=airport_id,
            name=name,
            city=_clean_text(row[2]),
            country=_clean_text(row[3]),
            iata=_clean_text(row[4]) or None,
            icao=_clean_text(row[5]) or None,
            latitude=_coordinate(row[6], 90),
            longitude=_coordinate(row[7], 180),
        )

    connections: dict[str, set[str]] = {airport_id: set() for airport_id in airports}
    route_reasons: Counter[str] = Counter()
    route_rows = 0
    duplicate_routes = 0
    for row in _csv_records(routes_path):
        route_rows += 1
        if len(row) != 9:
            route_reasons["invalid_field_count"] += 1
            continue
        if row[7].strip() != "0":
            route_reasons["invalid_or_nonzero_stops"] += 1
            continue
        start = _airport_id(row[3])
        destination = _airport_id(row[5])
        if start is None or destination is None:
            route_reasons["invalid_airport_id"] += 1
            continue
        if start not in airports or destination not in airports:
            route_reasons["unknown_airport"] += 1
            continue
        if start == destination:
            route_reasons["self_loop"] += 1
            continue
        if destination in connections[start]:
            duplicate_routes += 1
            continue
        connections[start].add(destination)

    network = FlightNetwork(connections)
    report = LoadReport(
        airport_rows=airport_rows,
        airports_loaded=len(airports),
        airport_rows_skipped=sum(airport_reasons.values()),
        route_rows=route_rows,
        route_rows_skipped=sum(route_reasons.values()),
        duplicate_routes=duplicate_routes,
        unique_routes=network.route_count,
        airport_skip_reasons=MappingProxyType(dict(sorted(airport_reasons.items()))),
        route_skip_reasons=MappingProxyType(dict(sorted(route_reasons.items()))),
    )
    return airports, network, report
