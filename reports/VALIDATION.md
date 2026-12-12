# Verification results — December 3, 2026

These are actual local measurements for the shipped snapshot, not performance
guarantees or a statement of an awarded grade. Tested on Windows 11 with Python
3.12.8, Streamlit 1.68.0 and pytest 9.2.0. The measurements below retain their
original environment and results; the commands reproduce the checks from any
checkout directory. Run them from the repository root, containing `app.py` and
`requirements.txt`, after following the Python 3.12 setup and dependency
installation instructions in [README.md](../README.md). They use a repository-local
`.venv`; on macOS/Linux, replace `.\.venv\Scripts\python.exe` with
`./.venv/bin/python`.

## Functional verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q --junitxml=reports/pytest-results.xml
```

Latest result: **156 passed in 23.40 seconds**, with no failures or warnings in the
pytest summary. The machine-readable result is [pytest-results.xml](pytest-results.xml).
The initial three-feature release previously passed 93 cases; this result
includes the exact-leg route sampler, metadata joins, table rendering and new
page interaction cases.

The suite covers source cleaning, airport search and code ambiguity, directed
connectivity, path validity, shortestness, cycles, disconnected and zero-leg
queries, caller mutation and repeated queries. The network oracle checks all
64 directed three-node graphs and 576 endpoint queries by independently
enumerating simple paths. Five additional acceptance cases verify the shipped
real-world snapshot's hashes, cleaning counts and example routes.

Fifteen Streamlit AppTest cases use the actual input widgets: search, selecting an
airport and querying outgoing destinations, choosing route endpoints, displaying
the shortest route/counts, no-route messages, same-airport zero-leg routes, and
disabling a query after an unmatched search, plus fixed-leg generation, dynamic
columns, exhaustive/limited results, stale-result hiding and rerun persistence.
These simulate interactions in
process; they are not screenshot or visual-layout tests. The first full run found
UI selection/test-flow issues; explicit ID selection corrected them before this
final successful run.

A temporary live Streamlit process on `127.0.0.1:8517` returned `ok` from its
HTTP health endpoint and HTML from the root page. It was stopped immediately
after the check; [server-smoke.log](server-smoke.log) records startup. This
separately checks server launch and HTTP response, while AppTest checks app
behavior. No externally hosted deployment was created.

## Exact-leg random route extension

New core tests independently enumerate simple paths using permutations on tiny
graphs, including all 64 directed three-node graphs at leg counts 0–3. They
check exact length, edge direction, no repeated airports, distinct intermediate
paths even when endpoints match, deterministic seeds, result limits and resource
cutoffs. A direct shortcut does not suppress valid longer exact-leg routes.

Table tests verify a column for each airport position, one row per route,
escaped text/tooltips and scoped `white-space: nowrap`/horizontal overflow CSS.
AppTest checks real generated HTML, stale input handling, regeneration, fewer
than ten routes, proven absence, and incomplete-search messages.

A fresh full-data AppTest produced ten distinct five-leg routes, with six
airport columns plus the route number on every row. The actual table included
the nonwrapping and horizontal-scrolling CSS. This is an HTML/interaction check,
not a visual screenshot test; recorded output is [random-route-ui.json](random-route-ui.json).

Additional real-data smoke queries at 1, 2, 3, 5, 10, 50 and 500 legs (seed 42)
each produced ten valid, nonrepeating exact-leg routes. Checked every output
edge against the network. This demonstrates ordinary-data behavior, not a
worst-case guarantee for arbitrary leg counts or graphs.

The sampler reports exhaustion separately from the 100,000-edge/two-second
resource limits. Only an exhausted search can claim all results or proven
absence. Large fixed-depth simple-path searches can require exponential work;
these are distinct from the `O(V+E)` shortest-route BFS measurements below.

CLI smoke checks against the full dataset passed:

- `.\.venv\Scripts\python.exe main.py search Detroit`: three matching airport records.
- `.\.venv\Scripts\python.exe main.py route DTW LHR`: one direct leg.
- `.\.venv\Scripts\python.exe main.py route DTW PPG`: `DTW → NRT → HNL → PPG`, three legs and two transfers.
- `.\.venv\Scripts\python.exe main.py stats`: counts matching the profile below.
- Unknown airport input: friendly error and exit code 2.

Python compilation checks for source, scripts and tests passed, and
`.\.venv\Scripts\python.exe -m pip check` reported no broken requirements.

## Source and data-cleaning audit

```powershell
.\.venv\Scripts\python.exe scripts/validate_data.py
```

[data_profile.json](data_profile.json) contains the full profile and source hashes.
Both files match the recorded byte counts, SHA-256 values, record counts and CSV
widths. Loading does not change them.

| Measure | Count |
| --- | ---: |
| Raw airport records | 7,698 |
| Retained airport records | 7,698 |
| Raw route records | 67,663 |
| Skipped route records | 904 |
| Merged duplicate route records | 29,853 |
| Unique directed connections | 36,906 |

The 904 skipped routes comprise 423 records with invalid IDs, 469 referencing an
airport missing from the retained catalog, 11 invalid/nonzero stops values, and
one self-loop. Thus `67,663 = 904 + 29,853 + 36,906`.

There are 3,199 airports with outgoing connections and 4,484 airports with neither
incoming nor outgoing connections. Another 15 airports have incoming connections
only. There are 810 directed connections without a reverse connection. These
properties explain why some searches find airports but cannot produce a route;
they also show why the code preserves direction. They do not establish that
present-day airports have no service.

The largest outgoing destination count in this joined snapshot is Frankfurt
(`FRA`), with 239. These are unique destination airports, not daily flights or
airline frequencies. The full top ten is in the profile JSON.

## Algorithm comparison and scale

```powershell
.\.venv\Scripts\python.exe scripts/benchmark.py --repetitions 7
```

[benchmark.json](benchmark.json) records source hashes, platform, full routes,
path-edge checks and timings. Every timed operation is warmed once and measured
seven times using `perf_counter`; values below are median milliseconds. Data
loading and graph construction are outside query timings. DFS is an iterative,
first-found-path baseline with visited/predecessor tracking.

The tiny counterexample returns `A → C → E` with BFS (two legs), while DFS
follows `A → B → D → E` (three legs). This directly demonstrates why the
fewest-leg contract needs BFS rather than first-found DFS.

| Full-data query | BFS legs | DFS legs | BFS median ms | DFS median ms |
| --- | ---: | ---: | ---: | ---: |
| DTW → LHR | 1 | 68 | 0.0156 | 0.0445 |
| JFK → NRT | 1 | 321 | 0.0069 | 0.3262 |
| LAX → SYD | 1 | 392 | 0.0067 | 0.3921 |
| ATL → JFK | 1 | 635 | 0.0167 | 0.6976 |
| DTW → PPG | 3 | 376 | 1.1189 | 2.8948 |
| DTW → DTW | 0 | 0 | 0.0004 | 0.0003 |

Long DFS routes reflect this deterministic neighbor order, not the best path
DFS could encounter under every possible ordering. Every returned path was
checked for the requested endpoints and existing directed edges. The real-data
comparison is against a baseline; independent exhaustive shortestness checks
apply to tiny graphs, not enumeration of all paths in the world network.

| Synthetic shape | Vertices | Edges | BFS median ms | Reached vertices | Examined edges |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chain | 100 | 99 | 0.0285 | 100 | 99 |
| Chain | 1,000 | 999 | 0.2738 | 1,000 | 999 |
| Chain | 5,000 | 4,999 | 1.3583 | 5,000 | 4,999 |
| Binary tree | 100 | 99 | 0.0178 | 100 | 99 |
| Binary tree | 1,000 | 999 | 0.1690 | 1,000 | 999 |
| Binary tree | 5,000 | 4,999 | 0.8615 | 5,000 | 4,999 |

The production `FlightNetwork.shortest_path` is timed. Work counters come from
a separate instrumented BFS on the same ordered adjacency; its reachability and
leg count are asserted equal to production results. Counters are collected
outside timing. The two synthetic shapes are sparse (`E = V - 1`); their counts
and timings illustrate traversal scaling without claiming exhaustive coverage of
dense graphs or proving a bound from timing alone.

Both BFS and this DFS baseline have `O(V+E)` worst-case time and `O(V)` auxiliary
space. BFS guarantees the fewest legs; these samples do not establish a universal
speed advantage or that another straightforward traversal cannot handle this
dataset. Reruns naturally produce different timings.
