Living document — update these diagrams when adding features. Last reviewed 2026-12-18.

# qa-ceg — Architecture

Cause-effect graphing QA system. One doctrine: **a good .ceg never uses an
OR gate** — all logic is mapped with AND plus carefully constrained inputs.
Every input on the page goes in the graph, every requirement maps to
effects, every possible outcome is evaluated, then the test suite is
generated. The graphs are the contract, and the contract must be total.

**Authoring doctrine update (Kit, 2026-11-12, in `CEG_FORMAT.md`):** a proper
.ceg opens with a root one-and-only-one (`O(...)`) split so each branch
generates on its own; in success testing nothing is unconstrained (every
input is `O` or `I`); the failure side is handled with masking (`M(...)`);
an input that is never used does not belong in the file. Functionality a
split graph is not permuting is present as **stubs** — fixed traversals
along known stable valid paths — and the stub selection is **rotated each
regression** so no blind spot bakes in. **Standing hold (Kit, 2026-11-12):**
the paradigm cleanup comes before any further graph generation — no new
.ceg graphs are authored and no suites are regenerated until the cleanup
is recorded DONE (GPT queue task CEG-PARADIGM-CLEANUP) or Kit lifts the
hold. The bible-project model is now split by functionality: the monolith
`bible-project.ceg` plus per-area graphs for account, interlinear,
variants, verse, and word pages.

**Production-set update (2026-12-04, PRs #3 and #4; this revision
2026-12-05):** the CEG production set landed as six commits plus two
merges. The model grew from 16 to **22 graphs**: two new bible-project
splits (`bible-project-api.ceg`, `bible-project-greek.ceg`, taking
bible-project to 8 graphs) and a new target area, the bible-project MCP
gateway's PR #33 surface (4 graphs: `mcp-gateway-pr33.ceg`,
`mcp-gateway-pr33-edit.ceg`, `mcp-gateway-pr33-exec.ceg`,
`mcp-gateway-pr33-root.ceg`). The same set updated `ceg.py`, added the
`stub_harness/` package (a fake adapter for stub traversals), and added
the discipline documents `DECISIONS.md`, `FAILURE_MASK_AUDIT.md`,
`PRODUCTION_NOTES.md`, and `ROUTE_CONTRACTS.md`. PR #4 then gave two
previously Lampy-local components a canonical home in this repo:
`ceg_api.py` — a dependency-free HTTP API (Python `http.server`) that
serves the suite list and per-graph run XML by reusing `ceg.py`'s own
parser/enumerator — and `qa-nightly.sh`, the nightly orchestrator
(safe-by-default preflight; it reads the GPT queue's
CEG-PARADIGM-CLEANUP status line, checks the CEG API, and writes run
evidence reports under the queue's `evidence/` directory). The ERD is
unchanged: the new graphs are `CEG_FILE` rows and the API adds no store.

**Execution-engine and nightly-preflight update (2026-12-08):** two
previously unmodeled pieces are now in the diagrams. (1) `perform.py`
plus the `drivers/` package form a standalone execution engine that
runs generated suites against the deployed systems through five
product drivers and writes `logs/perform-<date>.md`; it is a parallel
execution path — `qa_daily.py` never references it — so the DFD now
carries it as its own process (7.0) with its own output store (D6),
distinct from the `qa_daily.py test` path (3.0). (2) `qa-nightly.sh`'s
preflight reads the GPT queue's **active** queue file
(`$BASE/../gpt-queue/QUEUE.md`) for the CEG-PARADIGM-CLEANUP status
line; since the 2026-12-07 queue reorganization the authoritative
completed-task status lives in `QUEUE-COMPLETED-LOG.md`, so that
lookup is a known defect (see Grounding notes).

**Diagram rebuild (2026-12-18, Wave 3 — ERD → DFD → context, in that
order):** the ERD (§3) was reviewed first and required no change for the
audited gaps. The DFD (§2) was reviewed next; its process grounding now
carries a port-collision annotation for the CEG API's former 8899
default (see Process grounding, 6.0; the default moved to 8901 on
2026-12-19). The context diagram (§1) was rebuilt last: the
GPT-queue paradigm-cleanup gate flow now carries a KNOWN DEFECT marker
(2026-12-08; the gate is broken, not clean — see §1), and the
target-product scope note now describes the MCP gateway's current live
surface instead of the 2026-12-04 PR #33 snapshot. No code was changed
by this revision — `qa-nightly.sh` and `ceg_api.py` are annotated, not
fixed.

**Role boundary:** the QA manager finds and flags issues with reproduction
steps only. It NEVER debugs and NEVER fixes — programmers debug their own
issues.

## 1. Context diagram (level 0)

```mermaid
flowchart LR
    E1["Kit - QA manager"]
    E2["Target products"]
    E3["Live test targets"]
    E4["GitHub issues"]
    E5["GPT queue"]
    P0("qa-ceg system")
    E1 -->|"runs daily QA, reviews findings"| P0
    E2 -->|"new commits, behavior changes"| P0
    P0 -->|"HTTP probes and static checks"| E3
    E3 -->|"responses and page content"| P0
    P0 -->|"files qa-labeled bug reports"| E4
    E4 -->|"issue state for sync"| P0
    P0 -->|"QA report with reproduction steps"| E1
    E5 -->|"queue status lines (paradigm-cleanup gate) — KNOWN DEFECT 2026-12-08: gate broken, see defect note below"| P0
    E5 -->|"active queue file QUEUE.md read by nightly preflight — KNOWN DEFECT: QUEUE.md-only lookup"| P0
    DEF1["KNOWN DEFECT (2026-12-08): paradigm-cleanup gate does NOT work as drawn — qa-nightly.sh reads QUEUE.md only; completed-task status lives in QUEUE-COMPLETED-LOG.md since the 2026-12-07 queue reorganization, so preflight dies 'status line not found' regardless of the cleanup's real status (NOT_DONE, 0/8 graphs accepted)"]
    E5 -.->|"defect applies to the two gate flows above"| DEF1
    P0 -->|"nightly run evidence reports"| E5
    P0 -->|"performed suite results (perform logs)"| E1
    P0 -->|"driver probes via product drivers"| E3
```

Target products: r-theory-rewrite (1 graph), the forum app in lampy-admin
(3 graphs: forum, forum-search, forum-thread), lampy-installer (5 graphs),
bible-project (8 graphs: the monolith plus account, api, greek,
interlinear, variants, verse, and word splits), the bible-project MCP
gateway (4 graphs: pr33, pr33-edit, pr33-exec, pr33-root — authored
against the gateway's PR #33 surface, the 2026-12-04 snapshot; the
gateway itself is now live at 35 tools, v2.1.0 — 35 since the
2026-12-18 D2 pass, incl. `inbox_send_status` — so the PR #33
enumeration no longer describes the full surface under test),
and the Facebook profile daily routine (1 graph; standing daily
management, not a repo) — 22 .ceg files in total.

Context notes (2026-12-08; defect marker added 2026-12-18):
**KNOWN DEFECT (2026-12-08) — the paradigm-cleanup gate flow above is
broken, not clean.** For `qa-nightly.sh`, the GPT-queue flow is
specifically a read of the active queue file
`QUEUE.md` in the sibling `gpt-queue/` directory (store D7 in the
level-1 DFD) — not a read of `QUEUE-COMPLETED-LOG.md`, where
completed-task status has lived since the 2026-12-07 queue
reorganization. Mechanism, exactly as recorded in the Grounding notes:
`qa-nightly.sh` line 5 sets `QUEUE="$BASE/../gpt-queue/QUEUE.md"` and
line 18 greps that file for the CEG-PARADIGM-CLEANUP heading, so the
preflight dies "status line not found" when the heading is absent from
the active file, regardless of the cleanup's real status (recorded
NOT_DONE, 0/8 graphs accepted, in the completed log). The diagram
therefore no longer presents this gate as working; `qa-nightly.sh`
itself is unchanged. The performed-suite flow to Kit is the output of the
standalone `perform.py` engine (process 7.0 / store D6 in the DFD),
separate from the daily pipeline's test flow.

## 2. Level-1 data flow diagram

```mermaid
flowchart LR
    E1["Kit - QA manager"]
    E2["Target product repos"]
    E3["Live test targets"]
    E4["GitHub issues"]
    E5["GPT queue"]
    P1("1.0 Detect changes")
    P2("2.0 Regenerate suites - HELD 2026-11-12 pending paradigm cleanup")
    P3("3.0 Execute tests")
    P4("4.0 File and sync issues")
    P5("5.0 Serve CEG API and export run XML")
    P6("6.0 Orchestrate nightly QA run")
    P7("7.0 Perform generated suites via product drivers")
    D1[("D1 .ceg model files")]
    D2[("D2 generated suites")]
    D3[("D3 bug database and ledger")]
    D4[("D4 state watermarks")]
    D5[("D5 GPT-queue evidence reports")]
    D6[("D6 perform logs")]
    D7[("D7 GPT-queue active queue file QUEUE.md")]
    E1 -->|"hand-maps new behavior"| P1
    E2 -->|"new commits"| P1
    P1 -->|"change signals"| D4
    D4 -->|"watermarks"| P1
    P1 -->|"updated graphs"| D1
    D1 -->|"graphs"| P2
    P2 -->|"test suites"| D2
    P2 -->|"uncovered requirements"| E1
    D2 -->|"test cases"| P3
    E3 -->|"probe responses"| P3
    P3 -->|"pass-fail results"| E1
    P3 -->|"failures with repro steps"| P4
    P4 -->|"deduped qa issues"| E4
    E4 -->|"issue state"| P4
    P4 -->|"synced bugs"| D3
    D3 -->|"ledger export"| E1
    D1 -->|"graphs"| P5
    P5 -->|"suite list and run XML over HTTP"| E1
    E5 -->|"active queue file"| D7
    D7 -->|"paradigm-cleanup status line"| P6
    P6 -->|"preflight checks and suite runs"| P5
    P6 -->|"run evidence reports"| D5
    D5 -->|"evidence reports"| E5
    D2 -->|"generated suites (.tests.json)"| P7
    P7 -->|"driver calls (setup, perform, teardown)"| E3
    E3 -->|"observed effects"| P7
    P7 -->|"perform results (PASS, FAIL, SKIP)"| D6
    D6 -->|"perform logs"| E1
```

Process grounding: `qa_daily.py detect` (1.0: new commits since watermarks in
`state.json`); hand-mapping of new behavior into the .ceg (1.0, human step);
`qa_daily.py regen` → `ceg.py --all` (2.0: parser, Cartesian enumerator,
constraint evaluator, suite generator; exit code = number of requirements
with no covering case, must be 0); `qa_daily.py test` (3.0: theory site via
SSH tunnel, forum flows, installer statics, bible statics + DB checks,
profile routine); `qa_daily.py issues` → `bugs.py` (4.0: files deduped
GitHub issues, label `qa`); `qa_daily.py sync` (4.0: two-way reconciliation
of `bugs.db` with GitHub). 5.0 is `ceg_api.py` (canonical home 2026-12-04,
PR #4): a dependency-free `http.server` API listing suites from `ceg/`
and serving per-graph run XML, reusing `ceg.py`'s parser/enumerator
(its `parse_graph` normalizes wrapped effect descriptions in a temp
file; sources untouched). 6.0 is `qa-nightly.sh` (canonical home
2026-12-04, PR #4): preflight-by-default orchestrator — it requires the
GPT queue file, reads the CEG-PARADIGM-CLEANUP status line as its gate,
compile-checks `ceg.py`/`ceg_api.py`, probes the API at
`CEG_API_BASE` (default `http://127.0.0.1:8901`), and writes
`QA-RUN-<stamp>` evidence reports into the queue's `evidence/`
directory. **Port-collision note (2026-12-18, cascade check; RESOLVED
2026-12-19):** the CEG API previously defaulted to port 8899 —
`qa-nightly.sh` line 8 set
`API_BASE="${CEG_API_BASE:-http://127.0.0.1:8899}"` and `ceg_api.py`
line 204 bound `ThreadingHTTPServer(("127.0.0.1", 8899), Handler)` —
but port 8899 is held by artifact-catalog-web, and the lampy-admin
Windows app that previously used 8899 moved to 8900. The CEG API
default therefore collided with artifact-catalog-web on any host
where both run. On 2026-12-19 the default moved to 8901 (verified
free on Lampy): `qa-nightly.sh` line 8 and the `ceg_api.py` bind and
banner now use 8901. Its preflight queue dependency is exact: line 5 sets
`QUEUE="$BASE/../gpt-queue/QUEUE.md"`, line 18 greps that active queue
file for the heading `## 5. CEG-PARADIGM-CLEANUP — `, line 19 dies
`CEG-PARADIGM-CLEANUP status line not found` if the heading is absent,
and line 74 holds `--full` until the parsed status reads `DONE`.
7.0 is `perform.py` plus the `drivers/` package (canonical files in
this repo; a standalone execution engine, not called by `qa_daily.py`
— `qa_daily.py` contains no reference to `perform.py`): it reads
`suites/<name>.tests.json` (store D2), groups combinations by outcome
signature, and executes one representative per group through a product
driver. `SUITE_MODULES` maps the five default suites to drivers —
`bible-project` → `drivers/bible.py`, `forum` → `drivers/forum.py`,
`lampy-installer` → `drivers/installer.py`, `profile` →
`drivers/profile.py`, `r-theory-rewrite` → `drivers/rtheory.py` —
each implementing `setup_run(suite)`, `perform(inputs, want_success,
want_fail)` returning observed effects (True / False / None =
unobservable, recorded as SKIP), and `teardown_run()`. It sets
`QA_TUNNEL_PORT` (default 8906, `--tunnel-port`), writes results to
`logs/perform-<date>.md` (store D6) and stdout, and exits with the
number of failed groups (capped at 125).

## 3. Entity–relationship diagram

```mermaid
erDiagram
    PRODUCT ||--|| CEG_FILE : modeled_by
    CEG_FILE ||--o{ CEG_INPUT : declares
    CEG_FILE ||--o{ CEG_EFFECT : declares
    CEG_FILE ||--o{ CEG_REQUIREMENT : declares
    CEG_FILE ||--o{ CEG_CONSTRAINT : constrained_by
    CEG_FILE ||--o{ STUB_PATH : stubbed_by
    CEG_FILE ||--|| TEST_SUITE : generates
    TEST_SUITE ||--o{ TEST_CASE : contains
    TEST_CASE }o--o{ CEG_REQUIREMENT : covers
    TEST_CASE ||--o{ BUG_REPORT : fails_as
    BUG_REPORT }o--|| GITHUB_ISSUE : files_as
    BUG_REPORT ||--o{ SYNC_LOG : records
    TEST_SUITE ||--o{ PERFORM_GROUP : grouped_into
    PERFORM_LOG ||--o{ PERFORM_GROUP : records

    PRODUCT {
        string name PK
        string kind
    }
    CEG_FILE {
        string name PK
        string page
    }
    CEG_INPUT {
        string ceg_name FK
        string input_id
        string states
    }
    CEG_EFFECT {
        string ceg_name FK
        string effect_id
        string rule
    }
    CEG_REQUIREMENT {
        string ceg_name FK
        string req_id
        string text
    }
    TEST_SUITE {
        string ceg_name PK_FK
        int combo_count
        int uncovered
    }
    TEST_CASE {
        string case_id PK
        string suite FK
        string signature
        string verdict
    }
    BUG_REPORT {
        int bug_id PK
        string title
        string repro
        string status
    }
    GITHUB_ISSUE {
        int number PK
        string repo
        string title
    }
    SYNC_LOG {
        int log_id PK
        int bug_id FK
        string direction
        string at
    }
    CEG_CONSTRAINT {
        string ceg_name FK
        string kind
        string causes
    }
    PERFORM_LOG {
        string log_file PK
        string date
        int total_pass
        int total_fail
        int total_skip
    }
    PERFORM_GROUP {
        string group_id PK
        string suite FK
        string case_id
        string verdict
    }
    STUB_PATH {
        string stub_id PK
        string ceg_name FK
        string functionality
        string valid_path
        string last_regression
    }
```

Notes on the ERD: the public repo holds the model and the generated
suites; the bug database is private by design. `CEG_INPUT.states` is the
bifurcated state list (`name : off | on`, index 0 always the off state);
`CEG_EFFECT.rule` is the AND-only success/fail logic (`e1 <= c1=real`,
`f1 <= c1=spam`); `CEG_CONSTRAINT.kind` is `O` (one-and-only-one — the
root split of a properly authored graph), `I` (inclusive), `R` (requires),
or `M` (masks); success graphs carry no unconstrained inputs (Kit
2026-11-12). `STUB_PATH` records the fixed valid-path traversals standing
in for functionality a split graph does not permute; `last_regression`
supports the rotate-every-regression hygiene rule. `TEST_SUITE.combo_count` is the Cartesian enumeration
total (e.g. 13,824 for bible-project v2, 2,880 for lampy-installer); the
unsplit `bible-project.ceg` monolith audited at 46,006,272 combinations on
2026-11-12 (empty [CONSTRAINTS] — all 20 inputs bifurcating freely), which
is what made its run un-generatable and motivated the split + root-`O`
doctrine;
`uncovered` must be 0. The `.tests.json` full suites, `bugs.db`,
`PRIVATE_LEDGER.md` (regenerated export of the bug database), `state.json`
watermarks, and `logs/` stay local via `.gitignore`; only the `.tests.md`
grouped suites are published. `GITHUB_ISSUE` is an external record mirrored
into the sync, not an owned entity. `PERFORM_LOG` / `PERFORM_GROUP`
model the `perform.py` output store (D6): one dated log file
(`logs/perform-<date>.md`) recording one line per outcome group
(`G001`, `G002`, …; verdict PASS, FAIL, SKIP, or ERROR) plus per-suite
and total PASS/FAIL/SKIP counts; inert combinations (no asserted
effects) are counted in the log header, not performed. Like the other
`logs/` contents, perform logs stay local via `.gitignore`. The GPT
queue's `QUEUE.md` (D7) is an external file store read by
`qa-nightly.sh`, not an owned entity in this ERD.

## Grounding notes

- OBSERVED (repo tree, 2026-09-28): 16 files — `CEG_FORMAT.md`, `ceg.py`
  (285 lines), `bugs.py` (378 lines), `qa_daily.py` (393 lines),
  `ceg/*.ceg` (5 graphs), `suites/*.tests.md` (5 published suites),
  `.gitignore`, `README.md`.
- OBSERVED (2026-11-14 run, commits 2026-11-11/12 since the 2026-10-13
  watermark 0ca035e5; 5 commits): `CEG_FORMAT.md` at HEAD a3493634 gained
  the standing hold (paradigm cleanup before further generation), Kit's
  authoring lesson (root one-and-only-one split; success never
  unconstrained; failure via masking; unused inputs removed), and the
  stubs doctrine (fixed stable valid paths for unpermuted functionality,
  rotated each regression) — commits adcd0360 (re-authoring), 6bccd38f
  (hold), a3493634 (stubs). The bible-project CEG catch-up (d1d04729,
  2026-11-11) split the model: `ceg/` at HEAD holds 16 graphs —
  bible-project x6 (monolith + account, interlinear, variants, verse,
  word), forum x3, lampy-installer x5, profile, r-theory-rewrite. The
  same `CEG_FORMAT.md` records the monolith audit: 46,006,272
  combinations with an empty [CONSTRAINTS] section.
- OBSERVED (2026-12-05 run, commits since the 2026-11-14 watermark
  02aab9c5; 9 commits): PR #3 merge 016564bd (CEG production set
  2026-12-04, six part commits) modified `CEG_FORMAT.md` and `ceg.py`,
  revised most existing graphs, and added `ceg/bible-project-api.ceg`,
  `ceg/bible-project-greek.ceg`, the four `ceg/mcp-gateway-pr33*.ceg`
  graphs, `stub_harness/` (`__init__.py`, `fake_adapter.py`), and
  `DECISIONS.md`, `FAILURE_MASK_AUDIT.md`, `PRODUCTION_NOTES.md`,
  `ROUTE_CONTRACTS.md`. PR #4 merge 9e2cf9dd added `ceg_api.py` (206
  lines; header: "Dependency-free HTTP API for CEG generation and XML
  export"; reuses `ceg_engine` parse/enumerate) and `qa-nightly.sh`
  (113 lines; preflight default, `CEG_API_BASE` default
  `http://127.0.0.1:8899` — the default has since moved to 8901,
  evidence under the sibling gpt-queue).
  Directory listing of `ceg/` at HEAD 9e2cf9dd confirms 22 graph files:
  bible-project x8, forum x3, lampy-installer x5, mcp-gateway-pr33 x4,
  profile, r-theory-rewrite.
- INFERRED: the `CEG_CONSTRAINT` and `STUB_PATH` entities — the .ceg text
  format carries constraints inline in each file's [CONSTRAINTS] section
  and stubs are a run-time traversal choice, not stored tables; both are
  modeled as entities because the format and the rotation rule give them
  identity and lifecycle, per the ERD conventions of this document.
- OBSERVED (`README.md`): the no-OR doctrine; `O(...)` exclusive / `I(...)`
  inclusive / bifurcate naming; success and fail graphs separated with
  `M(a, b)` masks; inputs bifurcated with state index 0 as off;
  `ceg.py --all` must exit 0; daily phases detect → regen → test → issues →
  sync; QA manager role = find and flag with repro steps, never debug or
  fix; issues filed with label `qa` deduplicated by title; `bugs.db` and
  `PRIVATE_LEDGER.md` private, synced two-way with GitHub.
- OBSERVED (`ceg/profile.ceg`): PAGE/INPUTS/SUCCESS/FAIL/REQUIREMENTS
  sections; e.g. `c1 = friend_request : none | real | spam`,
  `e1 <= c1=real`, `f1 <= c1=spam`; Jennifer messages surface as NEEDS YOU
  with no autonomous reply; planned posts carry the AI content flag.
- OBSERVED (`qa_daily.py`): `cmd_detect`, `cmd_regen`, `cmd_test`
  (`check_theory` via SSH tunnel, `check_forum`, `check_installer`,
  `check_bible`, `check_profile`), `cmd_issues`, `cmd_sync`; `state.json`
  watermarks via `load_state`/`save_state`.
- OBSERVED: measured suite sizes recorded 2026-09-28 — bible-project v2:
  13,824 combos, 0 uncovered; lampy-installer: 2,880 combos, 0 uncovered,
  12 groups; forum model debugged to 54/54 PASS.
- INFERRED: the numbered process boundaries 1.0–4.0 follow the daily
  pipeline's named phases; the human hand-mapping step is 1.0's "detect"
  companion (the pipeline detects commits, the QA manager maps behavior).
- INFERRED: entity key shapes in the ERD follow the file formats described
  in `CEG_FORMAT.md`/README; the bug-database table shapes (`repos`,
  `issues`, `sync_log`) are per the 2026-09-28 design note — `bugs.db`
  itself is private and was not read.

- OBSERVED (`perform.py`, at HEAD 8991a654): header "Perform generated
  .ceg test suites against the deployed systems"; reads
  `suites/<name>.tests.json`, groups by outcome signature with one
  representative per group, inert combinations counted not performed;
  `SUITE_MODULES` = bible-project→bible, forum→forum,
  lampy-installer→installer, profile→profile, r-theory-rewrite→rtheory
  (all five default); results to `logs/perform-<date>.md` and stdout;
  exit code = number of failed groups. OBSERVED (`drivers/` listing at
  the same HEAD): `__init__.py`, `bible.py`, `forum.py`,
  `installer.py`, `profile.py`, `rtheory.py`; each driver implements
  the `setup_run` / `perform` / `teardown_run` contract stated in the
  `perform.py` header.
- OBSERVED (`qa_daily.py`, at HEAD 8991a654): no reference to
  `perform.py` anywhere in the file — the perform engine is a parallel
  execution path, not a phase of the daily pipeline.
- OBSERVED (`qa-nightly.sh`, at HEAD 8991a654): line 5
  `QUEUE="$BASE/../gpt-queue/QUEUE.md"`; line 18 greps `$QUEUE` for
  `## 5. CEG-PARADIGM-CLEANUP — `; line 19 dies
  "CEG-PARADIGM-CLEANUP status line not found" if absent; line 74
  holds `--full` until the parsed status reads `DONE`.
- KNOWN DEFECT (2026-12-08, `qa-nightly.sh` preflight): the status
  lookup reads only the active queue file `QUEUE.md`. Since the
  2026-12-07 queue reorganization, completed-task status lives in
  `QUEUE-COMPLETED-LOG.md`, so the preflight blocks structurally —
  it dies "status line not found" when the heading is absent from the
  active file — regardless of the cleanup's real status (recorded
  NOT_DONE, 0/8 graphs accepted, in the completed log). Documentation
  only: `qa-nightly.sh` itself was not changed by this revision.
- INFERRED: `PERFORM_LOG` and `PERFORM_GROUP` — perform logs are
  dated Markdown files, not stored tables; both are modeled as
  entities because the log format gives each group a stable id
  (`G<nnn>` per suite per run) and a verdict lifecycle, per the ERD
  conventions of this document.
