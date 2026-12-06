"""Join airport metadata with graph queries for the CLI and Streamlit app."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from .loader import LoadReport, load_data
from .models import Airport
from .network import FlightNetwork, RouteSearchResult


@dataclass(frozen=True)
class AirportRouteSample:
    """A route search result joined to the airport catalog for display."""

    routes: tuple[tuple[Airport, ...], ...]
    stop_reason: str
    examined_edges: int

    @property
    def exhausted(self) -> bool:
        return self.stop_reason == "exhausted"

    @property
    def limited(self) -> bool:
        return self.stop_reason in {"search_budget", "time_limit"}


class AirportExplorer:
    """A read-only catalog and its directed flight network.

    Airports are indexed by source ID, rather than potentially missing or
    ambiguous airport codes. Every catalog airport must also be in the graph.
    Search returns metadata; routing always operates on source IDs.
    """

    def __init__(
        self,
        airports: Mapping[str, Airport],
        network: FlightNetwork,
        report: LoadReport,
    ) -> None:
        if set(airports) != set(network.connections):
            raise ValueError("The airport catalog and network must contain the same IDs.")
        self.airports = MappingProxyType(dict(airports))
        self.network = network
        self.report = report
        codes: dict[str, set[str]] = {}
        for airport in self.airports.values():
            for code in (airport.iata, airport.icao):
                if code:
                    codes.setdefault(code.upper(), set()).add(airport.airport_id)
        self._codes = codes

    @classmethod
    def from_directory(cls, data_dir: Path) -> "AirportExplorer":
        """Read local source files once; queries require no network access."""
        airports, network, report = load_data(Path(data_dir))
        return cls(airports, network, report)

    @staticmethod
    def _sort_key(airport: Airport) -> tuple[str, str, str, str]:
        return (
            airport.country.casefold(),
            airport.city.casefold(),
            airport.name.casefold(),
            airport.airport_id,
        )

    def search_airports(
        self, query: str, country: str | None = None
    ) -> list[Airport]:
        """Find a case-insensitive substring in ID, name, city, country or codes.

        A blank query lists all airports. An optional country must match exactly,
        ignoring case. Results are sorted by country, city, name and source ID.
        """
        text = query.strip().casefold()
        country_filter = country.strip().casefold() if country else ""
        matches = []
        for airport in self.airports.values():
            if country_filter and airport.country.casefold() != country_filter:
                continue
            fields = (
                airport.airport_id,
                airport.name,
                airport.city,
                airport.country,
                airport.iata or "",
                airport.icao or "",
            )
            if any(text in field.casefold() for field in fields):
                matches.append(airport)
        return sorted(matches, key=self._sort_key)

    def get_airport(self, identifier: str) -> Airport:
        """Resolve an exact source ID or IATA/ICAO code, rejecting ambiguity."""
        value = identifier.strip()
        if value.isascii() and value.isdecimal():
            airport = self.airports.get(value.lstrip("0"))
            if airport is not None:
                return airport
        matches = self._codes.get(value.upper(), set())
        if len(matches) == 1:
            return self.airports[next(iter(matches))]
        if len(matches) > 1:
            raise ValueError(
                f"Airport code {value!r} is ambiguous. Search and use its numeric ID."
            )
        raise ValueError(
            f"Unknown airport {value!r}. Search first, then use its ID or exact code."
        )

    def direct_destinations(self, identifier: str) -> list[Airport]:
        """Return metadata for every unique outgoing destination airport."""
        airport = self.get_airport(identifier)
        return sorted(
            (
                self.airports[destination]
                for destination in self.network.direct_destinations(airport.airport_id)
            ),
            key=self._sort_key,
        )

    def find_route(self, source: str, destination: str) -> list[Airport] | None:
        """Return airport metadata for a fewest-leg route, or None if unreachable."""
        start = self.get_airport(source)
        end = self.get_airport(destination)
        route = self.network.shortest_path(start.airport_id, end.airport_id)
        if route is None:
            return None
        return [self.airports[airport_id] for airport_id in route]

    def sample_routes(
        self,
        legs: int,
        limit: int = 10,
        *,
        seed: int | None = None,
        max_expansions: int = 100_000,
        time_limit_seconds: float = 2.0,
    ) -> AirportRouteSample:
        """Join a varied sample of exact-leg simple paths to airport metadata."""
        result: RouteSearchResult = self.network.sample_routes(
            legs,
            limit,
            seed=seed,
            max_expansions=max_expansions,
            time_limit_seconds=time_limit_seconds,
        )
        return AirportRouteSample(
            routes=tuple(
                tuple(self.airports[node] for node in route) for route in result.routes
            ),
            stop_reason=result.stop_reason,
            examined_edges=result.examined_edges,
        )
