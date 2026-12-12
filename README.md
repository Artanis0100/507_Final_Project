# Airport Connection Explorer

An SI 507 project for exploring airport connectivity. Users can search airports, view direct destinations, find a route with the fewest flight legs, and explore random routes with a specified leg count. The repository includes local data, a command-line interface, a Streamlit web app, pytest tests, and the required course documentation.

**Data scope:** The project uses a historical OpenFlights route snapshot whose route updates stopped in 2014. Results describe connections in the dataset, without live flights, fares, schedules, or guaranteed layover feasibility. Airport metadata and route records may come from different periods and are joined by airport ID.

## Get the repository

Install **Python 3.12** and **Git** first. The project was verified on Windows with Python 3.12.8; corresponding macOS/Linux commands are also provided below.

Clone the repository into a new directory. The example uses `airport-connection-explorer` as the local folder name; you can choose another name and use it in the `cd` command:

```bash
git clone https://github.com/Artanis0100/507_Final_Project.git airport-connection-explorer
cd airport-connection-explorer
```

**Run all commands below from the repository root: the directory containing `README.md`, `app.py`, `main.py`, and `requirements.txt`.**

The cloned directory itself is the project root, regardless of its name or location. Keep `airport_explorer/`, `data/`, `scripts/`, and `tests/` directly inside it. Default data paths are resolved from the source files' locations within this root. Create `.venv/` inside this same directory; all commands below use that local environment.

The `.venv` directory is excluded from Git. Each user needs to create an environment and install dependencies in their own checkout before the first run.

## First-time setup and web app startup

### Windows: PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If the `py` command is unavailable, first check that `python --version` reports Python 3.12.x, then replace the first line with `python -m venv .venv`.

### macOS / Linux

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m streamlit run app.py
```

If `python3` points to Python 3.12 on your system, you can create the environment with `python3 -m venv .venv`.

These commands call the environment's Python directly, so activation is not required. The single `requirements.txt` installs Streamlit and pytest for both running and testing the project.

### Open and stop the app

Manually open the local URL printed in the terminal, usually `http://localhost:8501`, in your browser. Keep the terminal running and press `Ctrl+C` to stop the service.

For later runs, rerun the final `streamlit run app.py` command shown for your operating system, including its virtual-environment interpreter path, from the repository root. You do not need to recreate the environment each time.

## Web app features

The app has four tabs:

1. **Search airports**: Search by name, city, country, airport code, or ID, with an optional country filter. Results display airport metadata.
2. **Direct destinations**: Search for and select a departure airport, then run the query to display every unique direct destination.
3. **Fewest-leg route**: Search for and select both endpoints, then run the query. Results include the airports along the route, flight legs, and transfers.
4. **Random routes by legs**: Enter a positive integer leg count and generate up to 10 random routes with exactly that many legs. Routes may start and end anywhere, without repeated airports. If a completed search finds fewer than 10 routes, all are displayed.

Selectors display at most the first 100 matches. Use a more specific name, city, or code to narrow the results. After searching, explicitly select an airport from the dropdown before running the query. Airports without codes can still be found by name or ID.

Try searching for `Detroit`, then finding a route from `DTW` to `LHR` or from `DTW` to `PPG`.

The random-route table adds columns based on the requested leg count and keeps each route on one row. Compact labels show an airport code and city; airports without codes use their ID and name. Hover for the full airport label. Wide tables scroll horizontally without wrapping cells. Changing the leg count requires generating new results; unrelated page reruns do not resample automatically.

Route exploration uses randomized traversal order, not equal-probability sampling from all routes, and does not require a route to be shortest between its endpoints. Each search examines at most 100,000 candidate edges and uses a two-second search deadline. If it stops early, the app labels the results as potentially incomplete and does not treat an unfinished search as proof that no route exists.

## Command-line interface

The CLI supports airport search, direct destinations, fewest-leg routes, and a dataset overview. Random-route exploration is available in the web app. The CLI uses only the Python standard library and can run before third-party dependencies are installed.

Windows examples:

```powershell
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py search Detroit
.\.venv\Scripts\python.exe main.py search London --country "United Kingdom"
.\.venv\Scripts\python.exe main.py direct DTW
.\.venv\Scripts\python.exe main.py route DTW PPG
.\.venv\Scripts\python.exe main.py stats
```

On macOS/Linux, use the same arguments with `./.venv/bin/python` as the interpreter. For example:

```bash
./.venv/bin/python main.py route DTW PPG
```

Running without a subcommand opens the interactive menu. `direct` and `route` accept a numeric airport ID or an exact IATA/ICAO code; use `search` for names. Unknown or ambiguous identifiers produce an error message. Use an ID to resolve ambiguous codes.

To use another dataset with the same format, place `--data-dir` before the subcommand:

```powershell
.\.venv\Scripts\python.exe main.py --data-dir "./other-data" route DTW LHR
```

Successful queries, including those with no route, exit with code 0. Data-file or airport-input errors exit with code 2.

## Data

The repository already contains these files, so an additional download is normally unnecessary:

- `data/airports.dat`: Original airport records.
- `data/routes.dat`: Original route records.
- `data/source_metadata.json`: Source revision, record counts, and SHA-256 checksums.

The data files total about 3.5 MB. After dependencies are installed, ordinary queries require neither API keys nor an internet connection.

If the raw files are missing or you want to restore the same pinned snapshot, run this from the repository root:

```powershell
.\.venv\Scripts\python.exe download_data.py
```

On macOS/Linux, replace the interpreter path with `./.venv/bin/python`. Downloading requires internet access, overwrites both raw data files, and updates the provenance record. See [data/README.md](data/README.md) and [data/source_metadata.json](data/source_metadata.json) for sources, licensing, and checksums.

## Tests and validation

The same `requirements.txt` includes everything needed to run the app and tests. Use the repository-local `.venv` created during setup.

Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe scripts/validate_data.py
.\.venv\Scripts\python.exe scripts/benchmark.py --repetitions 7
```

macOS/Linux:

```bash
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pytest -v
./.venv/bin/python scripts/validate_data.py
./.venv/bin/python scripts/benchmark.py --repetitions 7
```

Tests use local CSV fixtures and small graphs and also check the shipped real dataset. They do not download data. The small-graph checks compare 576 shortest-route queries across all 64 loop-free directed three-node graphs with an independent exhaustive oracle. The same checks also run against actual first-found DFS and reject 24 queries specifically for nonminimum routes, including A -> B -> C when A -> C is available. UI tests use Streamlit AppTest to inspect actual controls and displayed results.

All verification results are printed directly in the terminal:

- `python -m pytest -v` displays each test's status and the final summary. The suite contains **157 test cases**, including the added DFS-rejection check; use the current run's summary to confirm that they pass.
- `scripts/validate_data.py` displays source hashes, CSV checks, cleaning counts and skip reasons, graph statistics, top destination counts, and a checked sample of five-leg routes.
- `scripts/benchmark.py` displays the tiny input graph and actual BFS/DFS paths, real-data comparisons, traversal counters, and scaling timings. It explains why BFS guarantees the fewest legs while first-found DFS does not. Timings vary between computers.

These commands do not create or update JSON, XML, or log report files. The validation scripts read the source files and provenance in `data/`.

For the video's falsification demonstration, show the shared oracle and both checks in `tests/test_network.py`, then run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_network.py -k oracle -v -s
```

On macOS/Linux, replace the interpreter path with `./.venv/bin/python`. This selects two cases from the 157-case suite: BFS agrees with the oracle on all 576 queries, while the negative-control test confirms that the same oracle rejects first-found DFS on 24 of those queries. `-s` displays the rejection count and concrete counterexample. Both tests pass because BFS is correct and the unsuitable alternative is detected.

## Update an existing checkout with git pull

After cloning the repository and creating `.venv`, stop any running app with `Ctrl+C`, then update the code and dependencies from the repository root.

Windows:

```powershell
git pull
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

macOS/Linux:

```bash
git pull
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m streamlit run app.py
```

Continue using the existing virtual environment for both the app and tests.

## Troubleshooting

- **No module named streamlit**: Use the full virtual-environment interpreter path shown above, and install `requirements.txt` with that same interpreter.
- **app.py or requirements.txt cannot be found**: Check that the terminal is in the repository root, where both files are located.
- **airports.dat or routes.dat is missing**: Check `data/` and restore the files using the commands in the Data section.
- **The default port is occupied**: Append `--server.port 8502` to the web startup command, then open the new URL shown in the terminal.

## Files and data flow

```text
airport-connection-explorer/
├── app.py                  Streamlit web entry point
├── main.py                 CLI entry point
├── airport_explorer/
│   ├── models.py           Airport metadata objects
│   ├── loader.py           CSV loading, cleaning, ID joins, and counts
│   ├── network.py          Adjacency mapping, BFS, and exact-leg sampling
│   ├── service.py          Search, code resolution, and metadata joins
│   ├── route_table.py      Dynamic columns and single-row route tables
│   └── cli.py              CLI arguments and interactive menu
├── data/                   Raw data and provenance
├── tests/                  Unit, integration, and UI interaction tests
├── scripts/                Terminal data validation and BFS/DFS measurements
├── .streamlit/             Shared web app configuration
├── .gitignore              Local environments, caches, and secrets
├── download_data.py        Download the pinned raw snapshot
├── requirements.txt        Application and test dependencies
├── pytest.ini              Test configuration
├── README.md               Installation and usage
├── SPEC.md                 Data rules, algorithm contracts, and limits
└── AI_LOG.md               AI assistance log
```

Data flow: `OpenFlights → download_data.py → data/*.dat → loader.py → Airport + FlightNetwork → service.py → app.py / cli.py → displayed results`. Both interfaces share the query logic. The loader cleans records in memory and leaves the raw files unchanged.

See [SPEC.md](SPEC.md) for the project contract, algorithm comparison, and limitations. Section 4 includes the falsification line and its test command. For the final 3-5 minute video, demonstrate at least three interaction modes, explain the BFS/DFS choice with a distinguishing example, read the falsification line and show and run its test, then state one limitation.
