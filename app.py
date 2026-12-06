"""Local Streamlit interface: streamlit run app.py."""

import os
from pathlib import Path

import streamlit as st

from airport_explorer.service import AirportExplorer
from airport_explorer.route_table import render_route_table


@st.cache_resource
def load_explorer(data_directory: str, schema_version: str) -> AirportExplorer:
    """Cache each data directory and backend schema, including API upgrades."""
    return AirportExplorer.from_directory(Path(data_directory))


def airport_rows(airports) -> list[dict]:
    """Use the same readable airport metadata in search and route details."""
    return [
        {
            "ID": airport.airport_id,
            "Airport": airport.name,
            "City": airport.city,
            "Country": airport.country,
            "IATA": airport.iata or "—",
            "ICAO": airport.icao or "—",
            "Latitude": airport.latitude,
            "Longitude": airport.longitude,
        }
        for airport in airports
    ]


def airport_picker(explorer: AirportExplorer, label: str, key: str) -> str | None:
    """Search before offering a short list; dropdown values are unique IDs."""
    query = st.text_input(
        f"Search {label.lower()}",
        placeholder="Airport name, city, code, or ID",
        key=f"{key}_search",
    )
    matches = explorer.search_airports(query) if query.strip() else []
    visible = matches[:100]
    selected = st.selectbox(
        label,
        options=[airport.airport_id for airport in visible],
        format_func=lambda airport_id: explorer.airports[airport_id].label,
        index=None,
        placeholder="Choose a matching airport" if visible else "Search above first",
        disabled=not visible,
        key=key,
    )
    if query.strip() and not matches:
        st.caption("No matching airports. Try another name, city, code, or ID.")
    elif len(matches) > len(visible):
        st.caption(f"Showing the first 100 of {len(matches):,} matches. Refine your search.")
    return selected


def main() -> None:
    st.set_page_config(page_title="Airport Connection Explorer", page_icon="✈️", layout="wide")
    st.title("Airport Connection Explorer")
    st.write("Explore airports, direct destinations, and routes with the fewest flight legs.")
    st.caption(
        "OpenFlights route snapshot from 2014. These are historical connections; "
        "schedules, fares, and current availability are not included."
    )
    default_directory = Path(__file__).resolve().parent / "data"
    data_directory = Path(os.environ.get("AIRPORT_EXPLORER_DATA_DIR", default_directory))
    try:
        explorer = load_explorer(str(data_directory.resolve()), "exact-leg-routes-v1")
    except (OSError, ValueError) as error:
        st.error(f"Could not load local airport data: {error}")
        st.info("Place airports.dat and routes.dat in the data directory, then restart the app.")
        st.stop()

    with st.sidebar:
        st.header("Dataset")
        st.metric("Airports", f"{explorer.network.airport_count:,}")
        st.metric("Directed connections", f"{explorer.network.route_count:,}")
        st.caption("Local files · no API access needed")
        st.write(
            "One flight leg is one connection between airports. "
            "A route with two legs has one transfer."
        )

    search_tab, direct_tab, route_tab, random_tab = st.tabs(
        ["Search airports", "Direct destinations", "Fewest-leg route", "Random routes by legs"]
    )

    with search_tab:
        query = st.text_input(
            "Airport search",
            placeholder="Try Detroit, DTW, or United States",
            key="airport_search",
        )
        countries = sorted({airport.country for airport in explorer.airports.values() if airport.country})
        country = st.selectbox("Country", ["All countries", *countries], key="country")
        if query.strip() or country != "All countries":
            matches = explorer.search_airports(
                query, None if country == "All countries" else country
            )
            st.write(f"{len(matches):,} matching airport(s)")
            if matches:
                st.dataframe(airport_rows(matches[:100]), hide_index=True, width="stretch")
                if len(matches) > 100:
                    st.caption("Showing the first 100 results. Narrow your search to see fewer.")
            else:
                st.info("No matching airports. Try a different search or country.")
        else:
            st.info("Enter a search term or choose a country to explore the airport catalog.")

    with direct_tab:
        st.write(
            "See which airports have a nonstop connection from your selected departure "
            "airport in this dataset. Search for and select an airport below, then click "
            "Show direct destinations."
        )
        source = airport_picker(explorer, "Departure airport", "direct_airport")
        if st.button("Show direct destinations", disabled=source is None, key="direct_button"):
            destinations = explorer.direct_destinations(source)
            st.write(f"Direct destinations from {explorer.airports[source].label}")
            if destinations:
                st.write(f"{len(destinations):,} destination(s)")
                st.dataframe(airport_rows(destinations), hide_index=True, width="stretch")
            else:
                st.info("This airport has no outgoing connections in the dataset.")

    with route_tab:
        left, right = st.columns(2)
        with left:
            source = airport_picker(explorer, "Departure airport", "route_source")
        with right:
            destination = airport_picker(explorer, "Arrival airport", "route_destination")
        if st.button(
            "Find fewest-leg route",
            disabled=source is None or destination is None,
            key="route_button",
        ):
            route = explorer.find_route(source, destination)
            if route is None:
                st.info("No connection found between these airports in this dataset.")
            else:
                legs = len(route) - 1
                leg_column, transfer_column = st.columns(2)
                leg_column.metric("Flight legs", legs)
                transfer_column.metric("Transfers", max(legs - 1, 0))
                st.write(" → ".join(airport.iata or airport.name for airport in route))
                rows = [
                    {"Stop": step, **row}
                    for step, row in enumerate(airport_rows(route), start=1)
                ]
                st.dataframe(
                    rows,
                    hide_index=True,
                    width="stretch",
                )
                if legs == 0:
                    st.info("Departure and arrival are the same airport; no flight is needed.")
                st.caption("BFS minimizes the number of legs. Equally short alternatives may exist.")

    with random_tab:
        st.write(
            "Explore routes with exactly your chosen number of flight legs, starting "
            "and ending at any airport. Each route visits an airport at most once. "
            "Generate up to 10 routes; generate again to try a fresh selection."
        )
        legs = st.number_input(
            "Number of flight legs",
            min_value=1,
            max_value=max(explorer.network.airport_count - 1, 1),
            value=min(2, max(explorer.network.airport_count - 1, 1)),
            step=1,
            key="random_legs",
        )
        if st.button("Generate random routes", key="random_routes_button"):
            with st.spinner("Finding routes…"):
                sample = explorer.sample_routes(legs, limit=10)
            st.session_state["random_route_sample"] = {"legs": legs, "result": sample}

        submitted = st.session_state.get("random_route_sample")
        if submitted is not None and submitted["legs"] != legs:
            st.info("The leg count changed. Generate routes to see matching results.")
        elif submitted is not None:
            sample = submitted["result"]
            count = len(sample.routes)
            if sample.exhausted:
                if count:
                    st.success(f"Showing all {count} routes with exactly {legs} flight legs.")
                else:
                    st.info(f"No routes with exactly {legs} flight legs exist in this dataset.")
            elif sample.stop_reason == "limit_reached":
                st.write(f"Showing {count} random routes with exactly {legs} flight legs.")
            else:
                boundary = "time limit" if sample.stop_reason == "time_limit" else "search budget"
                if count:
                    st.warning(
                        f"Showing {count} routes with exactly {legs} flight legs found "
                        f"within the {boundary}. More routes may exist."
                    )
                else:
                    st.warning(
                        f"The search reached its {boundary} before finding a route. "
                        f"Routes with exactly {legs} flight legs may still exist."
                    )
            if sample.routes:
                st.html(render_route_table(sample.routes, legs))
                st.caption("Hover over an airport for its full name. Scroll sideways to see wider routes.")


if __name__ == "__main__":
    main()
