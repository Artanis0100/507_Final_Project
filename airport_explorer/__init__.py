"""Explore airport metadata and fewest-leg routes in historical OpenFlights data."""

from .loader import LoadReport, load_data
from .models import Airport
from .network import FlightNetwork

__all__ = ["Airport", "FlightNetwork", "LoadReport", "load_data"]
