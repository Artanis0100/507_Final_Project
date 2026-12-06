"""Render route samples as an escaped, horizontally scrollable HTML table."""

from collections.abc import Sequence
from html import escape

from .models import Airport


def _compact_label(airport: Airport) -> str:
    """Keep normal cells short while retaining an ID/name fallback."""
    code = airport.iata or airport.icao
    if code:
        return f"{code} · {airport.city or airport.name}"
    return f"ID {airport.airport_id} · {airport.name}"


def render_route_table(routes: Sequence[Sequence[Airport]], legs: int) -> str:
    """Return one unwrapped row per exact-length route, or empty HTML for no routes.

    The service supplies route samples. This helper only validates table shape
    and escapes source text; it does not search or alter the routes.
    """
    if isinstance(legs, bool) or not isinstance(legs, int) or legs < 1:
        raise ValueError("Flight legs must be a positive integer.")
    if not routes:
        return ""
    if any(len(route) != legs + 1 for route in routes):
        raise ValueError("Every route must have exactly legs + 1 airports.")

    headers = [
        "Route #",
        "Departure",
        *(f"Transfer {number}" for number in range(1, legs)),
        "Arrival",
    ]
    header_html = "".join(f'<th scope="col">{escape(header)}</th>' for header in headers)
    rows = []
    for number, route in enumerate(routes, start=1):
        cells = [f"<td>{number}</td>"]
        for airport in route:
            tooltip = escape(airport.label, quote=True)
            label = escape(_compact_label(airport), quote=True)
            cells.append(f'<td title="{tooltip}">{label}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")

    return f"""
<style>
.route-sample {{ overflow-x: auto; max-width: 100%; }}
.route-sample table {{ width: max-content; min-width: 100%; border-collapse: collapse; }}
.route-sample th, .route-sample td {{
    white-space: nowrap;
    height: 2.75rem;
    box-sizing: border-box;
    padding: 0.6rem 0.85rem;
    border-bottom: 1px solid rgba(128, 128, 128, 0.3);
    text-align: left;
}}
.route-sample th {{ font-weight: 600; }}
</style>
<div class="route-sample">
<table aria-label="Routes with exactly {legs} flight legs">
<thead><tr>{header_html}</tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</div>
""".strip()
