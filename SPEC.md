# Airport Connection Explorer - System Contract

This specification follows the four required parts of the revised SI 507 Final
Deliverables document. It describes the submitted implementation and its limits.

## 1. What the system claims to do

### 1.1 Purpose, inputs, and outputs

Airport Connection Explorer uses local OpenFlights snapshots to search airport
metadata, list direct destinations, find a route with the fewest flight legs,
and explore routes with an exact requested number of legs. The first three query
modes are available in both the CLI and Streamlit app; exact-leg exploration is
the fourth Streamlit tab.

A flight leg is one directed connection between two distinct airports. A route
with `L` legs has `max(L - 1, 0)` transfers.

System inputs are:

- A local directory containing `airports.dat` and `routes.dat`, with the formats
  and cleaning rules in Section 2. The default is the project's `data/` directory.
- Airport search text and an optional country filter.
- Exact airport IDs or IATA/ICAO codes for CLI and service queries; the web app
  stores selected airport IDs.
- A positive integer leg count for the web sampler. The core sampler also accepts
  zero legs, an optional seed, and result/search limits.

Query outputs and errors are:

| Operation | Input | Output and guarantee |
| --- | --- | --- |
| `search_airports(query, country=None)` | Search text; optional country | A list of matching `Airport` objects. Matching is a case-insensitive substring search over ID, name, city, country, IATA, and ICAO. A trimmed blank query matches all airports. A country filter matches exactly, ignoring case. Results sort by casefolded country, city, name, then ID. |
| `get_airport(identifier)` | An exact ID or code, with surrounding whitespace removed | One `Airport`. Positive numeric IDs normalize leading zeros and take precedence; codes ignore case. Unknown or ambiguous identifiers raise `ValueError`. Use a numeric ID to disambiguate codes. |
| `direct_destinations(identifier)` | A resolvable airport | All unique outgoing neighbors as `Airport` objects, in the search sort order. Returns an empty list when there are none. No reverse connection is implied. |
| `find_route(source, destination)` | Resolvable endpoints | An endpoint-inclusive list of `Airport` objects using the fewest directed legs, or `None` if disconnected. Unknown or ambiguous endpoints raise `ValueError`. Identical known endpoints return one airport, representing zero legs. |
| `FlightNetwork.shortest_path(start, destination)` | Exact known graph labels | The corresponding endpoint-inclusive ID list, `None` if disconnected, or `ValueError` for unknown endpoints. Any equally short route satisfies the contract. |
| `FlightNetwork.sample_routes(legs, limit=10, seed=None, ...)` | An exact nonnegative leg count and a positive result limit | A `RouteSearchResult` containing distinct ID sequences, each with exactly `legs + 1` different airports, plus search-completion information. |
| `AirportExplorer.sample_routes(...)` | The same sampling controls | An `AirportRouteSample` with the same sequences and status, joined to `Airport` metadata. |

Every adjacent pair in a returned route must be an existing directed edge.
Queries do not modify the graph. Shortest-path results are deterministic for the
stored neighbor order; any minimum-length tie is valid.

Noninteractive CLI queries exit with code 0 for valid requests, including empty
results, and code 2 for airport-input or data-loading errors. The interactive menu
prints ordinary airport-input errors and continues accepting requests. The web
app displays loading errors and stops that run.

### 1.2 Objects and presentation

`Airport` is a frozen metadata dataclass. The loader, rather than the dataclass
constructor, enforces production ID/name rules and normalizes missing fields.

`FlightNetwork` copies its input mapping, merges duplicate neighbors, and sorts
keys and neighbors lexicographically. Its public adjacency view is a read-only
mapping of tuples. Destination-only and isolated vertices have entries. The
low-level graph accepts string labels for algorithm fixtures; the production
loader supplies normalized source IDs and removes source self-loops.

`AirportExplorer` combines the catalog, graph, and cleaning report and builds an
exact code-to-ID index. Its constructor checks that catalog and graph key sets
match. The public catalog view is read-only. External changes to the graph's
constructor inputs or returned route lists do not change the stored graph.

The web app displays at most 100 airport-search matches or selector candidates.
It asks for a narrower search when more match. Direct destinations and route
stops are displayed in full. Selection uses IDs so duplicate names or missing
codes do not conflate records.

The exact-leg table has one nonwrapping row per route, dynamic
departure/transfer/arrival columns, and horizontal scrolling. Source text is
HTML-escaped. Hover text contains `Airport.label`: the preferred available code,
name, available city/country, and ID. It is a readable airport label, not every
field in the record; coordinates and the secondary code are not in the tooltip.

### 1.3 Exact-leg sampling contract

The fourth tab accepts integer `k` from 1 through `max(V - 1, 1)`, where `V`
is the retained airport count. Each result has exactly `k` directed edges and
`k + 1` distinct IDs. Routes can start and end anywhere and need not be shortest
between their endpoints. Paths with the same endpoints but different
intermediate airports are distinct.

The core API permits `k = 0`, producing singleton-airport routes. `legs`,
`limit`, and `max_expansions` must be actual integers, not booleans, with
`legs >= 0`, `limit >= 1`, and `max_expansions >= 1`. The time limit must be
a positive finite numeric timer value, not a boolean. An empty graph or
`k > V - 1` is proven empty without enumeration.

Starts and neighbor orders are shuffled using a query-local
`random.Random(seed)`. This is randomized-order exploration, not uniform
sampling over all possible routes. A seed fixes traversal choices; a deadline
cutoff can still change how much of a long search completes on different runs.

The result includes immutable route tuples, `examined_edges`, and `stop_reason`:

- `limit_reached`: the requested number of routes was found, default 10.
  No total number of eligible routes is claimed.
- `exhausted`: every eligible branch was explored, or the vertex-count bound
  proves emptiness. All eligible routes are included. If fewer than the requested
  limit exist, they are all returned.
- `search_budget` or `time_limit`: the search stopped early. Returned routes
  are valid, but the result may be incomplete. Zero partial results do not prove
  that no route exists.

Defaults are 100,000 examined candidate edges and a two-second deadline checked
during enumeration. The deadline is a responsiveness guard, not a strict
end-to-end wall-time bound including loading, allocation, and rendering.

Generation occurs only on button press. The web app stores the submitted leg
count with its result, hides the result when the input differs, and does not
resample on unrelated reruns. Exhausted and resource-limited outcomes have
different messages.

### 1.4 Scope and runtime limits

The system describes historical connectivity. It does not guarantee current
service, bookable flights, valid layovers, visas, shortest distance, lowest fare,
or minimum travel time, and does not enumerate every optimal route.

Ordinary queries use local files and require no external API, credentials, or
network connection. Dependency installation and re-downloading data require
internet access. Queries leave the source files unchanged.

The CLI loads data on each process invocation. Streamlit caches the loaded
catalog by resolved data-directory path and backend schema-version argument.
The cache does not monitor file modification times. Restart the app or clear its
cache after replacing files at the same path. Installation and launch commands
are in [README.md](README.md).

## 2. Data contract

### 2.1 Sources, access, and provenance

Source: [OpenFlights data documentation](https://openflights.org/data.php).
The public files are UTF-8 CSV without headers, despite their `.dat` extension.

`download_data.py` pins source revision
`ce6e3d3b3443bff5e88d8024f91e459051f5c758`, checks record widths, and saves
response bytes unchanged. The files were downloaded on December 2, 2026
(America/New_York) and copied unchanged into this standalone project on December 3.

`data/source_metadata.json` records URLs, revision, download timestamp, record
counts, byte counts, and SHA-256 values. It supports validation; the application
loader itself requires only the two `.dat` files. `.gitattributes` disables
line-ending conversion for those raw files to preserve their checksums.

| Source | Raw records | Fields used, with zero-based positions |
| --- | ---: | --- |
| `data/airports.dat` | 7,698 | Airport ID 0; name 1; city 2; country 3; IATA 4; ICAO 5; latitude 6; longitude 7; type 12 |
| `data/routes.dat` | 67,663 | Source airport ID 3; destination airport ID 5; stops 7 |

Airport metadata and route connectivity are joined by source airport ID.
Route-file airport codes are not used as join keys. Airline, equipment, and
codeshare fields do not create additional connectivity edges.

### 2.2 Format and completeness assumptions

- Each file uses the documented headerless CSV schema: 14 airport fields and
  9 route fields. Quoting is handled by Python's strict CSV reader; UTF-8 BOMs
  are accepted.
- The literal `\N` denotes missing data. Airport codes can be absent, reused,
  or different from codes in the older route file.
- IDs identify records within the supplied snapshots. A route is usable only
  when both normalized IDs refer to retained airport records; missing references
  are discarded rather than inferred from names or codes.
- The project interprets the trimmed stops string `0` as one nonstop graph edge.
  It does not infer schedules, frequencies, or airline availability.
- Route-source updates stopped in June 2014. Airport metadata can be newer,
  and coverage can be incomplete. Successful ID joins do not make the source
  current or establish that an absent route never existed.
- Airports without usable edges remain searchable. An isolated graph vertex can
  reflect source coverage, rather than an airport without real-world service.

### 2.3 Airport cleaning and transformation

Airport records are checked in this order:

1. Require exactly 14 fields.
2. Require type `airport` after stripping whitespace.
3. Require a positive ASCII-digit ID. Strip surrounding whitespace and leading
   zeros; reject empty, all-zero, signed, decimal, and missing IDs.
4. Require a nonempty trimmed name, treating literal `\N` as missing.
5. Keep the first usable record for a duplicate normalized ID.

Missing city/country become empty strings. Missing IATA/ICAO become `None`;
other text is trimmed. Optional coordinates must be finite and within
`[-90, 90]` for latitude and `[-180, 180]` for longitude. Invalid coordinates
become `None` without discarding an otherwise usable airport.

All retained airports become graph vertices, including those without valid
incoming or outgoing routes.

### 2.4 Route cleaning and transformation

Route records are checked in this order:

1. Require exactly 9 fields.
2. Require stops to equal literal `0` after trimming. Reject `00`, `+0`,
   `0.0`, and positive or missing stop counts.
3. Normalize both IDs using the airport-ID rule.
4. Require both IDs in the retained catalog.
5. Reject self-loops because a production flight leg connects distinct airports.
6. Merge duplicate directed `(source, destination)` pairs, including different
   airlines' records. Do not create reverse edges automatically.

Malformed-width records, including blank CSV records, are counted and skipped.
Broken CSV quoting or invalid UTF-8 raises a clear `ValueError`; missing files
raise `FileNotFoundError`. Each skipped record receives its first applicable
reason. Duplicate routes are counted separately from skipped records.

### 2.5 Accounting and the shipped snapshot

`LoadReport` supplies these accounting identities:

```text
airport_rows = airports_loaded + airport_rows_skipped
route_rows = route_rows_skipped + duplicate_routes + unique_routes
```

The shipped snapshot retains 7,698 airports and 36,906 unique directed connections.
No airport rows are skipped. Of 67,663 route rows, 904 are skipped and 29,853
are merged as duplicates. The skipped records comprise 423 invalid IDs,
469 unknown retained airport IDs, 11 invalid/nonzero stop fields, and one
self-loop. These counts are snapshot-specific and are checked in the acceptance
tests and printed by `scripts/validate_data.py`.

## 3. DS&A decision and expected complexity

### 3.1 Primary decision: BFS rather than first-found DFS

Chosen representation: a directed, unweighted adjacency list stored as a
dictionary of neighbor tuples. For minimum-leg routing, the application chooses
BFS using `collections.deque`, a discovered/predecessor map, and path
reconstruction. The FIFO queue explores layers of 0, 1, 2, ... legs, so an
airport is first discovered at its smallest leg count. The predecessor map
rebuilds that path. Discovery tracking prevents repeated traversal through cycles.

The alternative is DFS that returns its first discovered route, using an
iterator stack and predecessor tracking. It can return a valid route with more
legs. With the edges below, DFS exploring B first returns two legs, while
BFS takes the direct one-leg connection:

```text
A -> B -> C       (2 legs)
A -> C            (1 leg)
```

Both traversals have `O(V + E)` worst-case time and `O(V)` auxiliary space.
BFS is chosen for its minimum-leg guarantee, not a universal or asymptotic speed
advantage. Exhaustive simple-path enumeration can grow factorially on dense
graphs and is used only as a tiny-graph shortestness oracle.

The user-facing minimum-leg query runs BFS. The first-found DFS alternative is
implemented in `scripts/benchmark.py` for separate comparison experiments; the
app does not run that comparison on each route query. This comparison is distinct
from the sampler's use of DFS below.

### 3.2 Separate decision: exact-leg route exploration

The sampler uses randomized iterative depth-first backtracking, a path-local
visited set, and a separate iterator stack. It seeks distinct simple paths of
exactly `k` legs, with a requested result limit. This objective differs from
minimum-leg routing: a route remains eligible even when a shorter connection
exists between its endpoints.

Sampling all eligible routes first could require excessive enumeration and
storage. Instead, the implementation stops at the result limit or reports an
explicit resource cutoff. Simple-path-prefix enumeration can still grow
exponentially with depth. A ten-result cap alone does not establish a linear
search bound. Neighbor-list copying/shuffling and initial start ordering also
have costs. The completion-status rules in Section 1.3 prevent partial results
from being mislabeled as all routes.

### 3.3 Costs under the chosen and alternative routing designs

For this comparison, the alternative replaces only the minimum-leg BFS traversal
with first-found DFS. Both designs retain the same loader, catalog, lookup
indexes, adjacency mapping, and exact-leg sampler. Shared operations therefore
have the same costs.

Let `A` and `R` be source airport/route row counts; `P` total input-text length;
`V` retained vertices; `E` unique directed edges; `d(v)` an outdegree; `M`
search matches; `L` searchable catalog-text length; `Q` search/filter input
length; and `I` an exact-identifier length. Hash-table operations use their
standard expected costs. Sorting/comparison terms assume bounded airport-field
and sort-key lengths, as in the shipped catalog.

| Major operation | Chosen BFS routing design | Alternative first-found DFS design |
| --- | --- | --- |
| Read, clean, build graph, and sort adjacency | `O(P + A + R + V log V + sum(d(v) log d(v)))` | Same loader and graph-construction cost |
| Resolve an exact ID or code | `O(I)` text normalization/hashing plus an expected `O(1)` index lookup | Same lookup cost |
| Search metadata and sort matches | `O(Q + L + M log M)` under the stated bounded-field assumptions | Same search and sorting cost |
| Resolve an airport and list sorted direct destinations | `O(I + d(v) log d(v))` | Same direct-destination cost |
| Route traversal after IDs are resolved | `O(V + E)` worst-case time and `O(V)` auxiliary space; guarantees the fewest legs | `O(V + E)` worst-case time and `O(V)` auxiliary space; may return a longer route |
| Exact-leg sampler | Potentially exponential enumeration in depth, bounded in practice by the configured result/edge/deadline stops | Same separate sampler; this is not a first-found shortest-route query |

The graph needs `O(V + E)` storage plus airport metadata. Search and direct
results require `O(M)` and `O(d(v))` output references. The sampler's randomized
starts, active path/visited set, and retained shuffled neighbor lists use at most
`O(V + E)` working storage, with up to `O(limit * (k + 1))` output references.
Service-level routing also pays for resolving both input identifiers.

### 3.4 Comparison evidence

`scripts/benchmark.py` validates returned edges and prints a tiny counterexample,
six real-data queries, and synthetic chains/branching trees with 100, 1,000,
and 5,000 vertices. The terminal output includes the input graph, actual BFS/DFS
routes and leg counts, measured times, traversal counters, and interpretation.
Run it from the repository root using the local environment:

```powershell
.\.venv\Scripts\python.exe scripts/benchmark.py --repetitions 7
```

Timings measure production BFS separately from loading and graph construction.
Traversal counters come from a separate instrumented BFS over the same adjacency;
its reachability and route length are checked against production results.
Measurements illustrate the actual implementation and do not prove that a naive
traversal must fail on this dataset or that BFS is always faster.

## 4. Falsification line and verification

### 4.1 Falsification line

**If a minimum-leg query returns an invalid directed route, returns more legs
than an independently enumerated shortest path, or reports no route when that
enumeration finds one, the routing contract is broken.**

This single sentence states a concrete failure condition for the primary routing
claim. The other input, data-cleaning, and sampling contracts above are also
checkable through their corresponding tests.

### 4.2 Tests tied to the contracts

| Contract or possible failure | Existing evidence |
| --- | --- |
| A valid route is returned but it is not shortest | `tests/test_network.py::test_bfs_beats_first_path_dfs_in_both_branch_orders` checks the two-leg/three-leg counterexample. |
| Invalid edges, incorrect minimum length, or a missed connection | `tests/test_network.py::test_all_three_airport_directed_graphs_match_exhaustive_oracle` enumerates all 64 directed three-node graphs and all nine endpoint pairs: 576 queries. Its oracle enumerates simple paths without using BFS. |
| An evaluation that would accept a plausible nonshortest implementation | `tests/test_network.py::test_same_oracle_rejects_first_found_dfs_shortestness_mutant` runs actual first-found DFS through the same graph inputs and route-contract checker. It confirms 24 shortestness failures out of 576 queries and explicitly checks the two-leg A -> B -> C route against the one-leg A -> C minimum. |
| Direction, cycles, isolation, zero legs, unknown airports, mutation, or state leaking between queries | The remaining cases in `tests/test_network.py`. |
| Malformed data, duplicate IDs/edges, missing values, bad references, or incorrect cleaning counts | `tests/test_loader.py`; `tests/test_snapshot.py` also checks raw hashes and the pinned real-data counts and routes. |
| Wrong exact-leg length, repeated airports, or missing routes in a completed tiny search | `tests/test_sampling.py::test_all_tiny_graphs_return_every_exact_leg_simple_route` checks permutation-enumerated results on every three-node directed graph at leg counts 0-3. |
| A truncated search falsely claims all/no routes | The edge-budget and mocked-deadline tests in `tests/test_sampling.py`, plus the corresponding UI cases. |
| Metadata/identifier joins or command behavior differ from the contract | `tests/test_service.py` and `tests/test_cli.py`. |
| Dynamic table shape, escaping, stale-result handling, or button behavior differs from the contract | `tests/test_route_table.py` and `tests/test_app.py` inspect HTML and actual Streamlit interactions; these are not screenshot-layout tests. |

For the final video's falsification demonstration, show the sentence in
Section 4.1 and both oracle tests above, then run those tests using the
Python environment installed according to [README.md](README.md). For a
repository-local Windows environment:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_network.py -k oracle -v -s
```

The two tests pass when BFS meets the contract and the same checker rejects
first-found DFS specifically for nonminimum routes. The terminal also prints the
DFS rejection count and three-airport counterexample.

### 4.3 Reproducibility and acceptance evidence

`scripts/validate_data.py` prints source hashes, CSV structure checks, cleaning
accounting, graph counts, and checked five-leg sample routes. The full-data tests
include direct DTW-LHR and three-leg DTW-PPG routes. `python -m pytest -v` prints
individual test results and the overall summary. The documented verification
commands print their evidence in the terminal without creating report files;
timing values are local measurements, not performance guarantees. See
[README.md](README.md) for installation and all verification commands.

The exhaustive oracle covers only three-airport graphs. On the real 7,698-airport
graph, the tests and benchmark check selected route queries, rather than every
endpoint pair. This is a limit of the empirical evaluation, distinct from the
algorithm's minimum-leg argument and from the source's historical-data limits.

Before final submission, clone the repository into a new empty folder and follow
the README's installation, data, test, and interface-start commands. This is an
acceptance check to perform, not a claim here that a separate fresh installation
has already been verified.

Changing the raw snapshot requires rerunning data validation and the benchmark and
reviewing the pinned-snapshot test expectations. Read this contract beside the
submitted code; any future behavior change must be reflected here.
