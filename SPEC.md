# Airport Connection Explorer — System Contract

## 1. Purpose and scope

Given local OpenFlights airport and route snapshots, the CLI and Streamlit app
support searching airport metadata, listing direct destinations, and finding
one route with the fewest flight legs. The Streamlit app also provides a fourth
interaction: randomly exploring up to ten routes with an exact requested leg
count. Both interfaces use the same service. The application uses the full shipped
snapshot, rather than a country-restricted subset.

A flight leg is one directed edge between two distinct airports. A returned route
with `L` legs has `max(L - 1, 0)` transfers. These are historical dataset
connections, not an itinerary with guaranteed booking or feasible layovers.

## 2. Source data and access

Source: [OpenFlights data documentation](https://openflights.org/data.php), public
UTF-8 comma-separated files without headers. The `.dat` extension does not change
the CSV format. `download_data.py` pins repository revision
`ce6e3d3b3443bff5e88d8024f91e459051f5c758`, validates record widths, and saves
response bytes unchanged. The files were downloaded December 2, 2026 (New York)
and copied unchanged into this standalone project December 3. Provenance records
download URLs, UTC timestamp, byte counts, row counts and SHA-256 values.

| Source | Raw records | Fields used (zero-based positions) |
| --- | ---: | --- |
| `data/airports.dat` | 7,698 | ID 0; name 1; city 2; country 3; IATA 4; ICAO 5; latitude 6; longitude 7; type 12 |
| `data/routes.dat` | 67,663 | source airport ID 3; destination airport ID 5; stops 7 |

Airport metadata is joined to routes by numeric source ID. Route-file airport
codes are not the join key: codes can be missing, reused or changed. Airline,
equipment and codeshare fields do not change connectivity for this project.
The route source ceased updating in June 2014; airport metadata can be newer.
The resulting graph describes only the successfully joined records.

## 3. Data cleaning contract

Source files are read once at startup. Cleaning affects in-memory records only.

Airport records are checked in this order:

1. Require exactly 14 CSV fields.
2. Require type `airport`, after stripping whitespace.
3. Require a positive ASCII-digit ID; strip surrounding whitespace and leading
   zeros. Empty, all-zero, signed, decimal and missing IDs are rejected.
4. Require a nonempty name after trimming and treating literal `\N` as missing.
5. For duplicate normalized IDs, retain the first usable record.

City and country may be empty. Empty/`\N` IATA and ICAO values become `None`.
Other text is trimmed. Optional latitude and longitude must be finite numbers
within `[-90, 90]` and `[-180, 180]`; invalid values become `None`, while the
airport remains usable. All retained airports enter the graph, including those
with no valid routes.

Route records are checked in this order:

1. Require exactly 9 CSV fields.
2. Require stops to equal the literal string `0` after trimming; values such as
   `00`, `+0` and `0.0` are rejected along with positive or missing stop counts.
3. Normalize both airport IDs by the airport ID rule.
4. Require both IDs in the retained airport catalog.
5. Reject self-loops, which do not represent a flight between distinct airports.
6. Merge repeated directed `(source, destination)` pairs, including records for
   different airlines. Do not add a reverse edge automatically.

Malformed-width records, including blank CSV records, are counted and skipped.
Broken CSV quoting or invalid UTF-8 fails loading with a clear `ValueError`;
missing source files raise `FileNotFoundError`. UTF-8 BOMs are accepted. Each
skipped record receives its first applicable reason. Duplicate routes are counted
separately from skipped routes. The accounting identities are:

```text
airport_rows = airports_loaded + airport_rows_skipped
route_rows = route_rows_skipped + duplicate_routes + unique_routes
```

Measured shipped snapshot: 7,698 retained airports; 36,906 directed unique
connections; 904 skipped route records and 29,853 duplicate route records.
Skipped route reasons: 423 invalid IDs, 469 unknown retained airport IDs,
11 invalid/nonzero stop fields, and one self-loop. No airport records were skipped.

## 4. Objects and query contracts

`Airport` is an immutable metadata record. `FlightNetwork` copies an adjacency
mapping, deduplicates and sorts neighbors and keys lexicographically, and exposes
read-only tuples and a read-only mapping. Destination-only vertices receive empty
adjacency entries. The graph abstraction can accept arbitrary string labels for
algorithm tests; the production loader supplies normalized source IDs and rejects
self-loops. Query state is local to each call.

`AirportExplorer` joins the read-only airport catalog with the network and builds
an exact code-to-ID lookup. Its constructor rejects catalog/network ID mismatches.

| Operation | Input | Output and guarantees |
| --- | --- | --- |
| `search_airports(query, country=None)` | text, optional exact country | case-insensitive substring match on ID, name, city, country, IATA or ICAO; trimmed blank query matches all; optional country matches exactly ignoring case; sorted by country, city, name (casefolded), then ID |
| `get_airport(identifier)` | trimmed ID or exact IATA/ICAO code | matching `Airport`; numeric IDs normalize leading zeros and take precedence; codes ignore case; unknown or ambiguous code raises `ValueError`; an ID disambiguates duplicate codes |
| `direct_destinations(identifier)` | resolvable airport | all unique outgoing neighbors as `Airport` records in the search sort order; empty list if none; direction preserved |
| `find_route(source, destination)` | resolvable endpoints | list of `Airport` records from source to destination using the fewest edges, or `None` when disconnected; unknown/ambiguous endpoints raise `ValueError` |
| `FlightNetwork.shortest_path(start, destination)` | exact known graph labels | endpoint-inclusive ID list with the fewest edges; same known endpoint returns `[start]`; disconnected returns `None`; unknown endpoint raises `ValueError` |
| `FlightNetwork.sample_routes(legs, limit=10, seed=None, ...)` | nonnegative exact leg count, positive result limit | immutable distinct ID sequences, each with `legs + 1` unique airports and only directed graph edges; randomized traversal; completion status distinguishes exhaustion from resource cutoff |
| `AirportExplorer.sample_routes(...)` | same sampling inputs | identical route/status guarantees, with each ID joined to its `Airport` metadata |

For shortest-path queries, any one of multiple equally short routes satisfies
the contract. Every adjacent pair in any returned route must be an existing
directed edge. Queries do not modify the network. Shortest-path queries remain
deterministic; sampling uses a query-local random generator, with an optional
seed for repeatable tests. Caller mutations to constructor inputs or returned
route lists cannot alter the stored graph.

The UI displays at most 100 airport search matches or selector candidates and
asks the user to refine the query when more exist. Direct destinations and route
stops are shown in full. Selected airports are stored as IDs, so duplicate names
or missing codes do not conflate records. The CLI provides the same three modes,
an overview, and an interactive menu. Invalid user/data input is reported without
a traceback (exit 2); a valid query with no results is exit 0.

### Fixed-leg random route contract

The fourth tab accepts a positive integer `k` up to `max(V - 1, 1)`. A route has
exactly `k` directed edges and `k + 1` distinct airport IDs. It may start and end
anywhere, and need not be a shortest route between those endpoints. Two paths
with the same endpoints but different intermediate airports are distinct. Codes
and names are not used for route deduplication.

The core API also permits `k = 0`, returning singleton-airport routes. Counts
(`legs`, `limit`, `max_expansions`) must be actual integers rather than booleans;
`legs >= 0`, `limit >= 1`, `max_expansions >= 1`. The deadline must be a finite
positive numeric value, not a boolean. An empty graph or `k > V - 1` is proven
empty without enumeration.

Starts and neighbor orders are shuffled by a local `random.Random(seed)`. This
is a varied randomized-order sample, **not uniform sampling from all paths**.
Iterative depth-first backtracking uses a path-local visited set and never revisits
an airport within a route. It stops when ten routes have been found, when every
eligible path has been explored, or when a resource limit is reached.

`RouteSearchResult`/`AirportRouteSample` include immutable route tuples,
`examined_edges`, and `stop_reason`:

- `limit_reached`: the requested result limit was found; no total count is claimed.
- `exhausted`: traversal finished or the vertex-count bound proves emptiness;
  all eligible routes are included. If fewer than ten exist, they are all shown.
- `search_budget` / `time_limit`: search stopped early; any returned subset is
  valid, but must be described as possibly incomplete. Zero partial results do
  not prove that no route exists.

The defaults are 100,000 examined candidate edges and a two-second deadline,
checked during enumeration. The deadline is a responsiveness guard, not a strict
end-to-end wall-time guarantee including loading, allocation and rendering.

The UI generates only on button press, stores the submitted leg count with its
result, and hides that result when the input differs. Unrelated reruns do not
resample. Each route has one nonwrapping table row, with dynamically generated
departure/transfer/arrival columns and horizontal overflow scrolling. Compact
airport labels have escaped full-record tooltips; source text is HTML-escaped.
Incomplete and exhausted outcomes are described differently.

## 5. Algorithm decision and complexity

Chosen representation: a directed, unweighted adjacency list, stored as a
dictionary of neighbor tuples. BFS uses `collections.deque`, marks vertices when
first discovered, records predecessors and reconstructs the path when the
destination is first discovered. Its layers enumerate airports reachable in
0, 1, 2, ... legs, so first discovery gives the minimum leg count. Visited tracking
prevents cycles from causing repeated traversal.

Alternative: iterative DFS that returns the first found route. It can find a
valid connection but does not minimize the edge count. On `A → B → D → E` and
`A → C → E`, exploring B first returns 3 legs with DFS; BFS returns 2.
Both traversals are `O(V + E)` worst case with `O(V)` auxiliary space. BFS is
chosen for its guarantee, not an asymptotic speed advantage. Enumerating all
simple paths to choose the shortest can grow factorially on dense graphs and is
used only as a tiny-test shortestness oracle. The new fixed-leg explorer has a
different objective: enumerate randomized simple-path prefixes until enough
exact-length examples are collected, with explicit resource limits.

Let `A` and `R` be source airport/route record counts, `V` retained airports,
`E` unique edges, `d(v)` an airport's outdegree, `M` search matches, and `L` the
total searchable metadata text length (including IDs/codes).

| Operation | Expected/worst query work as applicable | Extra storage |
| --- | --- | --- |
| Load and build deterministic graph | expected `O(A + R)` ID/set operations, plus `O(V log V + Σ d(v) log d(v))` sorting and input text parsing | `O(V + E)` graph plus metadata text |
| Exact ID/code resolution | expected dictionary lookup `O(1)` after reading/normalizing the identifier | code index `O(V)` references |
| Airport search | `O(L + M log M)` under bounded sort-key lengths | `O(M)` results |
| Direct destinations | `O(d(v) log d(v))` to sort displayed metadata | `O(d(v))` results |
| Fewest-leg BFS | `O(V + E)` worst case; can stop early | `O(V)` predecessor map, queue and route |
| First-found DFS alternative | `O(V + E)` worst case; no minimum guarantee | `O(V)` visited/predecessors/stack |
| Exact-leg route sampling | exponential simple-path-prefix enumeration in unrestricted depth; stopped at result/edge/time limits; neighbor-list shuffling also processes outgoing neighbors | `O(V + E)` starts/path/retained shuffled neighbors, plus `O(limit * (k + 1))` output |

Complexity uses standard expected hash-table costs and bounded-size airport
labels/text comparisons; large text labels add string-processing costs. Timings
in `reports/benchmark.json` exclude data loading and graph construction. Synthetic
work counters come from a separately instrumented BFS over the same adjacency,
checked against production reachability and route length; they are not counters
inside the timed production method.

## 6. Verification and falsification

**Falsification line:** If a returned route contains an absent directed edge, a
shortest-path result is longer than an independently enumerated minimum (or misses
an existing connection), or an exact-leg sample has the wrong length/repeated
airports or falsely claims an incomplete search is exhaustive, the contract is
broken.

`tests/test_network.py` checks all 64 directed three-airport graphs and all nine
endpoint pairs per graph against simple-path enumeration: 576 queries. It also
checks direct routes, cycles, disconnection, zero-leg routes, ties, direction,
input-copy behavior and repeated calls. Loader tests exercise malformed data,
missing values, duplicate IDs/edges, skipped references and accounting.
Service tests verify metadata search, exact resolution, ambiguity and joins.
CLI and AppTest cases exercise actual input and displayed outputs.
`tests/test_snapshot.py` verifies shipped source hashes, cleaning counts, direct
DTW–LHR and three-leg DTW–PPG paths.

`tests/test_sampling.py` independently enumerates permutations to check complete
route sets on tiny graphs, including every three-node directed graph for leg
counts 0–3. It tests exact length even in the presence of a shortcut, distinct
intermediate paths, cycles, sampling limits, seeds, input validation and honest
edge/deadline cutoffs. Service tests verify metadata/status joins. The HTML table
and AppTest cases check dynamic columns, nonwrapping markup, escaped labels,
generation, insufficient results, empty results and state persistence.

`scripts/validate_data.py` audits raw source structure/hashes and loaded graph
counts. `scripts/benchmark.py` records the tiny BFS/DFS counterexample, six real
queries, and chains/branching trees of 100, 1,000 and 5,000 vertices. It validates
every returned edge and separately measures traversal work. These modest data
sizes do not establish that a naive traversal must time out or that a particular
grade tier has been achieved. See measured evidence in `reports/VALIDATION.md`.

## 7. Limits and reproducibility

No claims about present-day service, shortest physical distance, cheapest fares,
flight duration, visas, schedules, missed connections, or enumerating all optimal
routes. Historical route coverage is incomplete; isolated airports may reflect
the mismatch between metadata coverage and route coverage. Airport codes/names
are shown from the shipped airport catalog. Changing the source files requires
regenerating the profile, benchmark and pinned-snapshot acceptance expectations.

The application is read-only and requires no credentials or network after
installation. The Streamlit catalog is cached by data directory until process
restart or explicit cache clearing; restart after replacing files in the same
directory. The CLI reloads local files on each process invocation. `README.md`
documents the tested Python version, dependencies, launch and validation commands.
