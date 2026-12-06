"""Verify the shipped snapshot and write an auditable data-cleaning profile."""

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
            "matches_download_metadata": True,
        }

    started = perf_counter()
    explorer = AirportExplorer.from_directory(data_dir)
    load_seconds = perf_counter() - started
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
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": metadata["source_commit"],
        "raw_files": raw_files,
        "cleaning": counts,
        "load_seconds": load_seconds,
        "network": {
            "airports": explorer.network.airport_count,
            "directed_connections": explorer.network.route_count,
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=PROJECT_ROOT / "data")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "reports/data_profile.json")
    args = parser.parse_args()
    try:
        report = validate(args.data_dir)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        parser.exit(2, f"Data verification failed: {error}\n")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["cleaning"], indent=2))
    print(f"Raw checksums and graph counts verified. Report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
