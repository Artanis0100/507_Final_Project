# OpenFlights raw data

Originally downloaded on December 2, 2026 (America/New_York) from the official
[OpenFlights repository](https://github.com/jpatokal/openflights), pinned to commit
`ce6e3d3b3443bff5e88d8024f91e459051f5c758`.

| File | Records | Columns | Bytes |
| --- | ---: | ---: | ---: |
| `airports.dat` | 7,698 | 14 | 1,127,225 |
| `routes.dat` | 67,663 | 9 | 2,377,148 |

Copied unchanged into this standalone project on December 3, 2026. These files
contain the original downloaded bytes. They are UTF-8 CSV files
without headers, despite their `.dat` extension. No records have been cleaned,
filtered, or deduplicated. `source_metadata.json` records the download URLs,
revision, UTC download timestamp, record counts, and SHA-256 checksums.

Field definitions and licensing are documented on the
[official data page](https://openflights.org/data.php). Airport IDs connect the
two files. The literal `\N` means missing data. Routes are directed, and the same
airport pair can appear for multiple airlines. The route data is a historical
snapshot from 2014, rather than current flight availability.

OpenFlights publishes these databases under the
[Open Database License](https://opendatacommons.org/licenses/odbl/1.0/) and individual
contents under the
[Database Contents License](https://opendatacommons.org/licenses/dbcl/1.0/).
Keep the source attribution when distributing the data or a derived dataset.

To download the same pinned snapshot again, run from the repository root (the
directory containing `download_data.py` and this `data/` directory), after creating
the local `.venv` environment as described in [the main README](../README.md).

Windows:

```powershell
.\.venv\Scripts\python.exe download_data.py
```

macOS/Linux:

```bash
./.venv/bin/python download_data.py
```

The script checks CSV column counts and saves response bytes unchanged.
