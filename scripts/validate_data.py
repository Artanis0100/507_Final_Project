"""Verify the local snapshot and print its complete validation profile."""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from airport_explorer.service import AirportExplorer


def validate(data_dir: Path) -> dict:
    """Compare raw bytes with provenance, then check loaded graph invariants."""
    validation_started = perf_counter()
    metadata = json.loads((data_dir / "source_metadata.json").read_text(encoding="utf-8"))
    raw_files = {}
    for filename in ("airports.dat", "routes.dat"):
        expected = metadata["files"][filename]
        content = (data_dir / filename).read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        with (data_dir / filename).open(encoding="utf-8", newline="") as source:
            rows = list(csv.reader(source, strict=True))
        if len(content) != expected["bytes"] or digest != expected["sha256"]:
            raise ValueError(f"Source byte count or SHA-256 mismatch: {filename}")
        if len(rows) != expected["records"] or any(
            len(row) != expected["columns"] for row in rows
        ):
            raise ValueError(f"Source CSV structure mismatch: {filename}")
        raw_files[filename] = {
            "records": len(rows), "bytes": len(content), "sha256": digest,
            "columns": expected["columns"],
            "csv_structure_verified": True,
            "matches_download_metadata": True,
        }

    load_started = perf_counter()
    explorer = AirportExplorer.from_directory(data_dir)
    load_seconds = perf_counter() - load_started
    counts = explorer.report.to_dict()
    if counts["airport_rows"] != counts["airports_loaded"] + counts["airport_rows_skipped"]:
        raise ValueError("Airport cleaning counts do not balance.")
    if counts["route_rows"] != sum(counts[key] for key in (
        "route_rows_skipped", "duplicate_routes", "unique_routes"
    )):
        raise ValueError("Route cleaning counts do not balance.")

    graph = explorer.network.connections
    incoming = Counter(destination for neighbors in graph.values() for destination in neighbors)
    if any(destination not in explorer.airports for destination in incoming):
        raise ValueError("An edge points to an unknown airport.")
    hubs = sorted(graph, key=lambda airport_id: (-len(graph[airport_id]), airport_id))[:10]
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": metadata["source_commit"],
        "raw_files": raw_files,
        "cleaning": counts,
        "cleaning_accounting_verified": True,
        "load_seconds": load_seconds,
        "timing_context": (
            "Local perf_counter wall-clock seconds; load_seconds measures loading "
            "and graph construction, while validation_seconds includes source checks "
            "and profile calculations."
        ),
        "network": {
            "airports": explorer.network.airport_count,
            "directed_connections": explorer.network.route_count,
            "all_edge_endpoints_known": True,
            "airports_with_outgoing_routes": sum(bool(neighbors) for neighbors in graph.values()),
            "isolated_airports": sum(not graph[node] and not incoming[node] for node in graph),
            "edges_without_reverse": sum(
                origin not in graph[destination]
                for origin, neighbors in graph.items() for destination in neighbors
            ),
            "top_direct_destination_counts": [
                {"airport": explorer.airports[node].to_dict(), "destinations": len(graph[node])}
                for node in hubs
            ],
        },
    }
    report["validation_seconds"] = perf_counter() - validation_started
    return report


def _sample_exact_leg_routes(data_dir: Path) -> dict:
    """Check reproducible core-sampler output separately from UI behavior."""
    explorer = AirportExplorer.from_directory(data_dir)
    started = perf_counter()
    sample = explorer.sample_routes(5, limit=10, seed=507)
    sample_seconds = perf_counter() - started
    paths = [tuple(airport.airport_id for airport in route) for route in sample.routes]
    checks = {
        "exactly_five_legs": all(len(path) == 6 for path in paths),
        "no_repeated_airports": all(len(set(path)) == len(path) for path in paths),
        "distinct_routes": len(set(paths)) == len(paths),
        "existing_directed_edges": all(
            destination in explorer.network.connections[source]
            for path in paths for source, destination in zip(path, path[1:])
        ),
        "at_most_ten_routes": len(paths) <= 10,
    }
    if not all(checks.values()):
        raise ValueError("The exact-leg core sampler returned an invalid route sample.")
    return {
        "test_method": "Core sampler on local data; no browser, screenshot, or layout checks.",
        "legs": 5,
        "requested_limit": 10,
        "seed": 507,
        "route_count": len(paths),
        "stop_reason": sample.stop_reason,
        "exhausted": sample.exhausted,
        "limited": sample.limited,
        "examined_edges": sample.examined_edges,
        "validity_checks": checks,
        "routes": [
            {
                "airport_ids": list(path),
                "sequence": " -> ".join(
                    f"{airport.iata or airport.icao or 'no code'} [ID {airport.airport_id}]"
                    for airport in route
                ),
            }
            for path, route in zip(paths, sample.routes)
        ],
        "sample_seconds": sample_seconds,
        "seed_context": "Seed fixes traversal order; a deadline cutoff may vary by computer.",
    }


def _print_profile(report: dict, sample: dict) -> None:
    """Print all verification evidence without creating local report files."""
    print("OPENFLIGHTS DATA VALIDATION")
    print(f"Source revision: {report['source_commit']}")
    print(f"Checked at (UTC): {report['generated_at_utc']}")
    print("Historical route snapshot: 2014; current flight availability is not checked.")

    print("\nRAW SOURCE CHECKS")
    for filename, details in report["raw_files"].items():
        print(
            f"{filename}: {details['records']:,} rows | {details['columns']} columns | "
            f"{details['bytes']:,} bytes | structure and provenance: PASS"
        )
        print(f"  SHA-256: {details['sha256']}")

    counts = report["cleaning"]
    print("\nCLEANING ACCOUNTING")
    print(
        f"Airports: {counts['airport_rows']:,} raw = {counts['airports_loaded']:,} "
        f"retained + {counts['airport_rows_skipped']:,} skipped [PASS]"
    )
    print(
        f"Routes: {counts['route_rows']:,} raw = {counts['route_rows_skipped']:,} skipped "
        f"+ {counts['duplicate_routes']:,} duplicates + {counts['unique_routes']:,} "
        "unique directed connections [PASS]"
    )
    for label, key in (
        ("Airport skip reasons", "airport_skip_reasons"),
        ("Route skip reasons", "route_skip_reasons"),
    ):
        reasons = counts[key]
        print(f"{label}:" if reasons else f"{label}: none")
        for reason, count in sorted(reasons.items()):
            print(f"  {reason}: {count:,}")

    network = report["network"]
    print("\nGRAPH METRICS")
    for label, key in (
        ("Airports", "airports"),
        ("Unique directed connections", "directed_connections"),
        ("Airports with outgoing routes", "airports_with_outgoing_routes"),
        ("Isolated airports", "isolated_airports"),
        ("Connections without a reverse edge", "edges_without_reverse"),
    ):
        print(f"{label}: {network[key]:,}")
    print("All edge endpoints belong to the retained airport catalog: PASS")

    print("\nTOP 10 AIRPORTS BY UNIQUE OUTGOING DESTINATIONS")
    print(f"{'Rank':>4} {'ID':>6} {'Code':<7} {'Destinations':>12}  Airport")
    for rank, row in enumerate(network["top_direct_destination_counts"], start=1):
        airport = row["airport"]
        code = airport["iata"] or airport["icao"] or "-"
        print(
            f"{rank:>4} {airport['airport_id']:>6} {code:<7} "
            f"{row['destinations']:>12,}  {airport['name']}"
        )

    print("\nTIMING CONTEXT")
    print(f"Load and graph construction: {report['load_seconds']:.6f} seconds")
    print(f"Complete data validation: {report['validation_seconds']:.6f} seconds")
    print(report["timing_context"])

    print("\nEXACT-LEG CORE SAMPLER CHECK")
    print(sample["test_method"])
    print("Requested: 5 legs; up to 10 routes; seed 507")
    print(
        f"Returned: {sample['route_count']} routes | status: {sample['stop_reason']} | "
        f"candidate edges examined: {sample['examined_edges']:,}"
    )
    if sample["route_count"]:
        for check in sample["validity_checks"]:
            print(f"{check.replace('_', ' ').capitalize()}: PASS")
        for number, route in enumerate(sample["routes"], start=1):
            print(f"{number:>2}. {route['sequence']}")
    elif sample["exhausted"]:
        print("The completed search proved that this dataset has no five-leg simple routes.")
    else:
        print("The search stopped before finding a route; eligible routes may still exist.")
    if sample["limited"] and sample["route_count"]:
        print("The search stopped early; additional eligible routes may exist.")
    print(f"Core sampler query: {sample['sample_seconds']:.6f} seconds")
    print(sample["seed_context"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir", type=Path, default=PROJECT_ROOT / "data",
        help="directory containing the raw data and source_metadata.json",
    )
    parser.add_argument("--json", action="store_true", help="print full evidence as JSON to stdout")
    args = parser.parse_args()
    try:
        report = validate(args.data_dir)
        sample = _sample_exact_leg_routes(args.data_dir)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        parser.exit(2, f"Data verification failed: {error}\n")
    if args.json:
        print(json.dumps({"validation": report, "exact_leg_sample": sample}, indent=2))
    else:
        _print_profile(report, sample)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
