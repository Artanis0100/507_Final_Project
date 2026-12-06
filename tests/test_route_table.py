"""Check table shape, readable fallbacks, and escaping without a browser."""

from html.parser import HTMLParser

import pytest

from airport_explorer.models import Airport
from airport_explorer.route_table import render_route_table


class ParsedTable(HTMLParser):
    """Collect real table cells and tooltips instead of matching HTML strings."""

    def __init__(self, html):
        super().__init__()
        self.headers = []
        self.rows = []
        self.titles = []
        self.tags = []
        self._row = []
        self._cell = None
        self._text = ""
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == "tr":
            self._row = []
        if tag in ("th", "td"):
            self._cell = tag
            self._text = ""
            title = dict(attrs).get("title")
            if title is not None:
                self.titles.append(title)

    def handle_data(self, data):
        if self._cell:
            self._text += data

    def handle_endtag(self, tag):
        if tag == "th":
            self.headers.append(self._text)
            self._cell = None
        elif tag == "td":
            self._row.append(self._text)
            self._cell = None
        elif tag == "tr" and self._row:
            self.rows.append(self._row)


def airport(number, *, name=None, city=None, iata=None, icao=None):
    return Airport(
        airport_id=str(number),
        name=name or f"Airport {number}",
        city=city or f"City {number}",
        country="Testland",
        iata=iata,
        icao=icao,
    )


def test_three_leg_routes_have_uniform_dynamic_columns():
    routes = [
        [airport(1), airport(2), airport(3), airport(4)],
        [airport(5), airport(6), airport(7), airport(8)],
    ]
    table = ParsedTable(render_route_table(routes, 3))
    assert table.headers == ["Route #", "Departure", "Transfer 1", "Transfer 2", "Arrival"]
    assert len(table.rows) == 2
    assert all(len(row) == len(table.headers) for row in table.rows)
    assert [row[0] for row in table.rows] == ["1", "2"]


def test_direct_route_has_departure_and_arrival_without_transfer_columns():
    table = ParsedTable(render_route_table([[airport(1), airport(2)]], 1))
    assert table.headers == ["Route #", "Departure", "Arrival"]


def test_codes_city_fallback_and_full_tooltips_are_preserved():
    start = airport(1, iata="AAA", city="Alpha City")
    middle = airport(2, icao="KBBB", city="Bravo City")
    end = airport(3, name="Uncoded Airfield")
    table = ParsedTable(render_route_table([[start, middle, end]], 2))
    assert table.rows[0] == [
        "1", "AAA · Alpha City", "KBBB · Bravo City", "ID 3 · Uncoded Airfield"
    ]
    assert table.titles == [start.label, middle.label, end.label]


def test_untrusted_names_codes_and_tooltips_cannot_create_markup():
    start = airport(
        1,
        name='Airport " onmouseover="alert(1)',
        city='<script>alert("city")</script>',
        iata='<img src=x onerror="alert(1)">',
    )
    end = airport(2, name="A&B <Airfield> 'quoted'")
    html = render_route_table([[start, end]], 1)
    table = ParsedTable(html)
    assert "script" not in table.tags
    assert "img" not in table.tags
    assert table.titles == [start.label, end.label]
    assert table.rows[0][1] == f"{start.iata} · {start.city}"
    assert "&lt;script&gt;" in html
    assert "&quot;" in html
    assert "&#x27;" in html


def test_long_routes_keep_one_unwrapped_row_and_horizontal_scrolling():
    route = [airport(number, name="Long airport name " * 15) for number in range(1, 14)]
    html = render_route_table([route], 12)
    table = ParsedTable(html)
    assert "Transfer 11" in table.headers
    assert len(table.rows) == 1
    assert len(table.rows[0]) == 14
    assert "white-space: nowrap" in html
    assert "overflow-x: auto" in html
    assert "width: max-content" in html
    assert "min-width: 100%" in html
    assert "height: 2.75rem" in html
    assert ".route-sample th, .route-sample td" in html


def test_empty_routes_have_no_table_to_leave_on_screen():
    assert render_route_table([], 2) == ""


@pytest.mark.parametrize("legs", [0, -1, 1.5, True])
def test_invalid_leg_count_is_rejected(legs):
    with pytest.raises(ValueError, match="positive integer"):
        render_route_table([], legs)


def test_mismatched_route_width_is_rejected():
    with pytest.raises(ValueError, match="legs \\+ 1"):
        render_route_table([[airport(1), airport(2)]], 2)
