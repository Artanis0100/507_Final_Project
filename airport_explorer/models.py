"""Airport records used by the explorer's interface and network."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Airport:
    """An immutable airport with a canonical positive numeric string ID.

    Missing codes and unusable coordinates are None. The loader supplies a
    nonempty name; city and country may be empty when absent in the source.
    """

    airport_id: str
    name: str
    city: str
    country: str
    iata: str | None
    icao: str | None
    latitude: float | None = None
    longitude: float | None = None

    @property
    def label(self) -> str:
        """Return a readable, unambiguous choice label, even without codes."""
        code = self.iata or self.icao or f"ID {self.airport_id}"
        location = ", ".join(part for part in (self.city, self.country) if part)
        label = f"{code} - {self.name}"
        if location:
            label += f" ({location})"
        return f"{label} [ID {self.airport_id}]"

    def to_dict(self) -> dict:
        """Return a JSON-compatible copy of this record."""
        return asdict(self)
