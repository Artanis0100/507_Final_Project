"""Download an unchanged, reproducible OpenFlights data snapshot."""

import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen


# Pin the source revision so another download uses exactly the same snapshot.
SOURCE_COMMIT = "ce6e3d3b3443bff5e88d8024f91e459051f5c758"
SOURCE_BASE = (
    "https://raw.githubusercontent.com/jpatokal/openflights/"
    f"{SOURCE_COMMIT}/data"
)
DATA_DIR = Path(__file__).resolve().parent / "data"
EXPECTED_COLUMNS = {"airports.dat": 14, "routes.dat": 9}


def main():
    """Validate CSV structure, then save the original response bytes."""
    downloads = {}
    metadata = {
        "source": "OpenFlights",
        "documentation": "https://openflights.org/data.php",
        "source_commit": SOURCE_COMMIT,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "files": {},
    }

    for filename, column_count in EXPECTED_COLUMNS.items():
        url = f"{SOURCE_BASE}/{filename}"
        request = Request(url, headers={"User-Agent": "SI507-Airport-Project"})
        with urlopen(request, timeout=60) as response:
            content = response.read()

        rows = list(csv.reader(io.StringIO(content.decode("utf-8"))))
        if not rows or any(len(row) != column_count for row in rows):
            raise ValueError(f"Unexpected CSV structure in {filename}")

        downloads[filename] = content
        metadata["files"][filename] = {
            "url": url,
            "bytes": len(content),
            "records": len(rows),
            "columns": column_count,
            "sha256": hashlib.sha256(content).hexdigest(),
        }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for filename, content in downloads.items():
        (DATA_DIR / filename).write_bytes(content)
        details = metadata["files"][filename]
        print(f"{filename}: {details['records']:,} records, {len(content):,} bytes")

    (DATA_DIR / "source_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
