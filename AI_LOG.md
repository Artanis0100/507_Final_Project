# AI_LOG

Prompts include summaries of actual questions and reconstructed prompts used to split larger tasks; not every entry represents a separate conversation. File changes reflect the implementation. Entries without file changes only cover confirmations about project scope, interfaces, features, or delivery and omit kept/changed.

## Entry 1 | 2026-12-02

- **Prompt:** The professor said he likes ideas 1 and 3. Which one would be easier to implement?
- **AI output:**

  1. Compared the implementation, testing, and explanation of airport BFS and episode-planning DP, and recommended the airport connection explorer.
  2. No file changes; this entry confirmed the project topic and implementation difficulty.

## Entry 2 | 2026-12-02

- **Prompt:** What would the general workflow for idea 1 look like? Could you explain it briefly?
- **AI output:**

  1. Explained reading the two datasets, building a directed graph, running BFS, and displaying results, and identified the three basic queries.
  2. No file changes; this entry confirmed the project workflow and feature scope.

## Entry 3 | 2026-12-02

- **Prompt:** Approximately how large would the required data be?
- **AI output:**

  1. Checked the official data and estimated a total of about 3-4 MB, with roughly 7,700 airports and 67,000 raw route records.
  2. No file changes; this entry confirmed the project's data scale.

## Entry 4 | 2026-12-02

- **Prompt:** First download the original data into air/data, then check the algorithm with small graphs in the test directory.
- **AI output:**

  1. Completed the download portion of the request, pinned the source revision, and recorded the source, record counts, and SHA-256 checksums. The small-graph work is listed separately in the next entry.
  2. Added the parent-directory files `air/download_data.py`, `air/data/airports.dat`, `air/data/routes.dat`, `air/data/source_metadata.json`, and data documentation.

- **What you kept / changed / why:**

  1. **Kept:** Kept the pinned download and unchanged raw-byte storage approach in full.
  2. **Why:** I thought this was a good approach because it allows the same dataset to be downloaded again.

## Entry 5 | 2026-12-02

- **Prompt:** Run BFS on a small graph first, then check cycles and unreachable destinations.
- **AI output:**

  1. Completed the small-graph verification from the previous request, checking a shorter-path counterexample and edge cases. All 14 initial tests passed.
  2. Added the parent-directory files `air/flight_network.py`, `air/test/test_flight_network.py`, `air/test/demo_small_graph.py`, initial run instructions, and test dependencies.

- **What you kept / changed / why:**

  1. **Changed:** Added tests for cycles, one-way edges, disconnected airports, identical endpoints, and repeated queries.
  2. **Why:** Checking one valid route alone does not establish that the algorithm is correct.

## Entry 6 | 2026-12-02

- **Prompt:** Which files does the data pass through after downloading? How does a user start the program?
- **AI output:**

  1. Explained the download and small-graph demo separately, provided startup commands, and clarified that the real data had not yet been connected to querying at that stage.
  2. No file changes; this entry confirmed the current data flow and startup entry points.

## Entry 7 | 2026-12-02

- **Prompt:** What does flight_network.py need as input, and what does it return?
- **AI output:**

  1. Explained the adjacency mapping, source and destination inputs, and route-list output, including None, unknown-airport errors, and zero-leg routes.
  2. No file changes; this entry confirmed the project's module input/output contract.

## Entry 8 | 2026-12-03

- **Prompt:** Complete the remaining project files under air/complete. You can create subdirectories if there are too many files.
- **AI output:**

  1. Created the standalone directory and copied the raw data first. The remaining implementation is split into the following module-specific entries.
  2. Added `complete/data/`, `download_data.py`, `.gitignore`, `requirements.txt`, `requirements-dev.txt`, `pytest.ini`, and `.streamlit/config.toml`.

- **What you kept / changed / why:**

  1. **Changed:** Placed the complete version under complete so its code and data do not depend on the parent demo files.
  2. **Why:** This makes the project easier to run, copy, and submit independently.

## Entry 9 | 2026-12-03

- **Prompt:** Read the airport and route files, handle invalid data, and count the records that are skipped.
- **AI output:**

  1. Added airport objects and a CSV loader, joined metadata and routes by airport ID, and produced cleaning statistics.
  2. Added `airport_explorer/models.py`, `airport_explorer/loader.py`, and `tests/test_loader.py`.

- **What you kept / changed / why:**

  1. **Changed:** Added ID normalization, missing-value handling, zero-stop filtering, duplicate-connection merging, and skip reasons.
  2. **Why:** Real data contains missing and duplicate records, so it needs explicit processing rules.

## Entry 10 | 2026-12-03

- **Prompt:** Turn the small-graph BFS into a network module that the complete project can use directly.
- **AI output:**

  1. Implemented an independent network class supporting direct neighbors, fewest-leg queries, and a read-only adjacency mapping.
  2. Added `airport_explorer/network.py`, `airport_explorer/__init__.py`, and `tests/test_network.py`.

- **What you kept / changed / why:**

  1. **Changed:** Copied the graph into a sorted, read-only adjacency mapping, retained airports without outgoing routes, and isolated each query's state.
  2. **Why:** This reduces the risk of external mutations or repeated queries affecting results.

## Entry 11 | 2026-12-03

- **Prompt:** Add airport search and display airport names and cities in the returned routes.
- **AI output:**

  1. Added a query service that maps route IDs back to airport objects and supports searching names, cities, countries, and codes.
  2. Added `airport_explorer/service.py` and `tests/test_service.py`.

- **What you kept / changed / why:**

  1. **Changed:** Added ID-first resolution, case-insensitive IATA/ICAO lookup, and errors for ambiguous codes.
  2. **Why:** Codes can be missing or duplicated, so using IDs internally is more reliable.

## Entry 12 | 2026-12-03

- **Prompt:** Add a terminal entry point so I can search airports, check direct destinations, and find routes.
- **AI output:**

  1. Added an interactive menu and search, direct, route, and stats commands, with concise messages for input errors.
  2. Added `main.py`, `airport_explorer/cli.py`, and `tests/test_cli.py`.

- **What you kept / changed / why:**

  1. **Changed:** Added user input/output handling around the algorithm and used exit code 2 for input or data errors.
  2. **Why:** Users can operate the program directly without writing Python calls first.

## Entry 13 | 2026-12-03

- **Prompt:** Also make a simple web interface with separate tabs and searchable airport selectors.
- **AI output:**

  1. Added three basic tabs. After integration tests exposed a selection-flow issue, made the steps explicit: search, select an airport ID, then run the query.
  2. Added `app.py` and `tests/test_app.py`, then adjusted the selectors and corresponding interaction tests during integration checks.

- **What you kept / changed / why:**

  1. **Kept:** Kept all three basic tabs, airport selectors, and result tables.
  2. **Why:** I thought the layout was good and made the three basic features easy to distinguish.

## Entry 14 | 2026-12-03

- **Prompt:** Check that the real data works, and compare the results from BFS and DFS.
- **AI output:**

  1. Verified source data and cleaning counts, checked real routes, and generated BFS/DFS and scaling reports. The basic version passed all 93 tests.
  2. Added `scripts/validate_data.py`, `scripts/benchmark.py`, `tests/test_benchmark.py`, `tests/test_snapshot.py`, and the basic verification files under `reports/`.

- **What you kept / changed / why:**

  1. **Changed:** Added source-file checks, real-data acceptance tests, a DFS counterexample, and measurements at different graph sizes.
  2. **Why:** The project needs evidence about behavior on the full dataset, not just evidence that the code runs.

## Entry 15 | 2026-12-03

- **Prompt:** Finish the run instructions and required course documents so someone receiving the folder knows how to use it.
- **AI output:**

  1. Documented installation, data flow, feature contracts, algorithm choices, limitations, and a suggested reading order for the defense.
  2. Added `README.md`, `SPEC.md`, `AI_LOG.md`, and `docs/DEFENSE_GUIDE.md`; added a complete-version link to the parent `air/README.md`.

- **What you kept / changed / why:**

  1. **Kept:** Kept all the run instructions, specification, and development log.
  2. **Why:** I thought the documents had a good division of responsibilities, separating usage instructions from the program's commitments.

## Entry 16 | 2026-12-03

- **Prompt:** What is the difference between Search airports and Direct destinations?
- **AI output:**

  1. Explained that the first searches airport metadata, while the second finds outgoing direct connections from a selected airport.
  2. No file changes; this entry confirmed the responsibilities of the project's pages.

## Entry 17 | 2026-12-03

- **Prompt:** On the Direct destinations page, put an explanation of its purpose above Search departure airport.
- **AI output:**

  1. Added the page purpose and the search, selection, and query steps. The existing direct-destinations interaction test passed.
  2. Modified `app.py` and `AI_LOG.md`.

- **What you kept / changed / why:**

  1. **Changed:** Added purpose and usage instructions above the departure-airport search field.
  2. **Why:** Both pages involve searching for airports, so the direct-destinations page should explain its own purpose first.

## Entry 18 | 2026-12-03

- **Prompt:** Add another section where I enter a leg count and get 10 random routes, or all routes if fewer than 10 exist.
- **AI output:**

  1. Implemented randomized-order DFS for routes with exactly N legs and no repeated airports, stopping at ten routes and distinguishing exhaustion from resource cutoffs.
  2. Modified `airport_explorer/network.py` and added `tests/test_sampling.py`.

- **What you kept / changed / why:**

  1. **Kept:** Kept the exact-leg sampling, path uniqueness, and search-status handling in full.
  2. **Why:** I thought the implementation was good because it supports exploration while accurately reporting whether the search finished.

## Entry 19 | 2026-12-03

- **Prompt:** Connect random routes to a new tab. Only resample when I click Generate, and hide old results when the leg count changes.
- **AI output:**

  1. Added metadata joins, a fourth tab, and submitted-query state, preserving generated results and hiding tables that no longer match the input.
  2. Modified `airport_explorer/service.py`, `app.py`, `tests/test_service.py`, and `tests/test_app.py`.

- **What you kept / changed / why:**

  1. **Kept:** Kept the fourth tab and button-triggered generation approach in full.
  2. **Why:** I thought this was good because changing other controls does not unexpectedly change the routes.

## Entry 20 | 2026-12-03

- **Prompt:** Let the route table's columns change with the leg count, but keep every route on one row and scroll horizontally if it gets too wide.
- **AI output:**

  1. Added dynamic airport columns, compact labels, full-name tooltips, consistent row heights, and nonwrapping cells.
  2. Added `airport_explorer/route_table.py` and `tests/test_route_table.py`, and modified `app.py`.

- **What you kept / changed / why:**

  1. **Changed:** Used an escaped HTML table with nowrap styling, dynamic width, and horizontal scrolling.
  2. **Why:** The table needs to retain complete route information while keeping a consistent row layout.

## Entry 21 | 2026-12-03

- **Prompt:** Check the new feature's route lengths and displayed results, then update the documentation.
- **AI output:**

  1. Checked complete route sets on small graphs, search cutoffs, and UI state, and generated ten five-leg routes from the real data. The expanded version passed all 156 tests.
  2. Expanded the sampling, service, page, and table tests; updated README, SPEC, AI_LOG, and verification reports; added `reports/random-route-ui.json`.

- **What you kept / changed / why:**

  1. **Changed:** Added exhaustive comparisons, partial-result messages, and stale-result checks, and updated the specification and test report.
  2. **Why:** Besides route validity, the tests need to verify the exact leg count and whether the search found all results.

## Entry 22 | 2026-12-04

- **Prompt:** So I only need the complete folder to run the whole program, right?
- **AI output:**

  1. Confirmed that the code and data are included, and explained that the parent virtual environment is not copied with the folder, so dependencies must be installed in the new location.
  2. No file changes; this entry confirmed the project's delivery and runtime requirements.

## Entry 23 | 2026-12-12

- **Prompt:** Print all necessary test and evaluation results in the terminal instead of saving them to local report files.
- **AI output:**

  1. Changed the validation and benchmark scripts to print data checks, cleaning statistics, five-leg route samples, and BFS/DFS paths, timings, and comparison reasons directly in the terminal. Removed saved reports and updated the verification commands; all 156 existing tests passed.
  2. Modified `scripts/validate_data.py`, `scripts/benchmark.py`, `README.md`, `SPEC.md`, and `.gitignore`. Deleted `reports/` and its six archived report files.

- **What you kept / changed / why:**

  1. **Kept:** Kept the changes that display verification results in the terminal and remove generated report files. The existing data, algorithms, and 156-test suite were retained.
  2. **Why:** I can show the evidence directly during the final video without opening separate reports or updating old result files.
