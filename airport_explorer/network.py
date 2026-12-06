"""A directed, unweighted airport network with breadth-first route search."""

from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import math
import random
from time import monotonic
from types import MappingProxyType
from typing import Literal


@dataclass(frozen=True)
class RouteSearchResult:
    """Distinct exact-length paths and the reason their search stopped.

    Only 'exhausted' proves that all eligible routes were found. Resource
    cutoffs can return partial results, including an empty partial result.
    """

    routes: tuple[tuple[str, ...], ...]
    stop_reason: Literal["limit_reached", "exhausted", "search_budget", "time_limit"]
    examined_edges: int

    @property
    def exhausted(self) -> bool:
        return self.stop_reason == "exhausted"

    @property
    def limited(self) -> bool:
        return self.stop_reason in {"search_budget", "time_limit"}


class FlightNetwork:
    """Store one edge per directed airport pair, with no implied return flight.

    Input mappings and iterables are copied. Duplicate edges are merged and
    airport IDs and neighbor IDs are sorted lexicographically for reproducible
    ties. Destination-only and isolated airports have their own adjacency entry.
    The public connections mapping and its tuple values are read-only.
    """

    def __init__(self, connections: Mapping[str, Iterable[str]]) -> None:
        copied = {
            airport: tuple(sorted(set(destinations)))
            for airport, destinations in connections.items()
        }
        all_airports = set(copied)
        for destinations in copied.values():
            all_airports.update(destinations)
        self._connections = {
            airport: copied.get(airport, ()) for airport in sorted(all_airports)
        }
        self._connections_view = MappingProxyType(self._connections)
        self._route_count = sum(len(neighbors) for neighbors in self._connections.values())

    @property
    def connections(self) -> Mapping[str, tuple[str, ...]]:
        """Read-only adjacency mapping; each tuple contains direct destinations."""
        return self._connections_view

    @property
    def airport_count(self) -> int:
        """Number of airports, including those with no outgoing routes."""
        return len(self._connections)

    @property
    def route_count(self) -> int:
        """Number of distinct directed airport-to-airport connections."""
        return self._route_count

    def direct_destinations(self, airport_id: str) -> tuple[str, ...]:
        """Return direct destinations in ID order; unknown airports raise ValueError."""
        self._check_airport(airport_id)
        return self._connections[airport_id]

    def shortest_path(self, start: str, destination: str) -> list[str] | None:
        """Return a route with the fewest flight legs, including both endpoints.

        Known identical endpoints return [start] (zero legs). Disconnected
        endpoints return None; unknown endpoints raise ValueError. If multiple
        routes are equally short, any one satisfies the route contract. A query
        uses O(V + E) time and O(V) auxiliary space in the worst case and does
        not mutate the graph or affect later queries.
        """
        self._check_airport(start)
        self._check_airport(destination)
        if start == destination:
            return [start]

        queue = deque([start])
        # Membership also records which airports have already been visited.
        previous: dict[str, str | None] = {start: None}
        while queue:
            current = queue.popleft()
            for neighbor in self._connections[current]:
                if neighbor in previous:
                    continue
                previous[neighbor] = current
                if neighbor == destination:
                    return self._restore_path(previous, destination)
                queue.append(neighbor)
        return None

    def sample_routes(
        self,
        legs: int,
        limit: int = 10,
        *,
        seed: int | None = None,
        max_expansions: int = 100_000,
        time_limit_seconds: float = 2.0,
    ) -> RouteSearchResult:
        """Explore simple directed paths with exactly ``legs`` flight legs.

        Starts and neighbor orders are randomized with a query-local generator.
        This gives a varied sample, not uniform sampling from all possible
        routes. Every airport occurs at most once per path. Stop at ``limit``
        paths; if the search exhausts first, all eligible paths are returned.

        Simple-path enumeration can grow exponentially with the requested
        depth. An edge-examination budget and a short deadline keep difficult
        requests bounded; callers must distinguish a partial search from proven
        exhaustion. No graph or RNG state is shared between calls.
        """
        for name, value, minimum in (
            ("legs", legs, 0),
            ("limit", limit, 1),
            ("max_expansions", max_expansions, 1),
        ):
            if type(value) is not int or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}.")
        if (
            isinstance(time_limit_seconds, bool)
            or not isinstance(time_limit_seconds, (int, float))
            or not math.isfinite(time_limit_seconds)
            or time_limit_seconds <= 0
        ):
            raise ValueError("time_limit_seconds must be a finite positive number.")

        if not self._connections or legs > self.airport_count - 1:
            return RouteSearchResult((), "exhausted", 0)

        generator = random.Random(seed)
        starts = list(self._connections)
        if legs == 0:
            selected = generator.sample(starts, min(limit, len(starts)))
            reason = "exhausted" if len(starts) <= limit else "limit_reached"
            return RouteSearchResult(tuple((node,) for node in selected), reason, 0)

        deadline = monotonic() + time_limit_seconds
        generator.shuffle(starts)
        routes: list[tuple[str, ...]] = []
        examined_edges = 0

        for start in starts:
            if monotonic() >= deadline:
                return RouteSearchResult(tuple(routes), "time_limit", examined_edges)
            if not self._connections[start]:
                continue
            path = [start]
            visited = {start}
            neighbors = list(self._connections[start])
            generator.shuffle(neighbors)
            # Iterators give depth-first backtracking without Python recursion.
            stack = [iter(neighbors)]

            while stack:
                if monotonic() >= deadline:
                    return RouteSearchResult(tuple(routes), "time_limit", examined_edges)
                neighbor = next(stack[-1], None)
                if neighbor is None:
                    stack.pop()
                    visited.remove(path.pop())
                    continue
                if examined_edges >= max_expansions:
                    return RouteSearchResult(tuple(routes), "search_budget", examined_edges)
                examined_edges += 1
                if neighbor in visited:
                    continue

                path.append(neighbor)
                visited.add(neighbor)
                if len(path) == legs + 1:
                    routes.append(tuple(path))
                    if len(routes) == limit:
                        return RouteSearchResult(tuple(routes), "limit_reached", examined_edges)
                    visited.remove(path.pop())
                    continue

                neighbors = list(self._connections[neighbor])
                generator.shuffle(neighbors)
                stack.append(iter(neighbors))

        return RouteSearchResult(tuple(routes), "exhausted", examined_edges)

    def _check_airport(self, airport_id: str) -> None:
        if airport_id not in self._connections:
            raise ValueError(f"Unknown airport ID: {airport_id!r}")

    @staticmethod
    def _restore_path(previous: dict[str, str | None], destination: str) -> list[str]:
        path = []
        current: str | None = destination
        while current is not None:
            path.append(current)
            current = previous[current]
        path.reverse()
        return path
