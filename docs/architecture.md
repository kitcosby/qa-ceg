Living document — update these diagrams when adding features.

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
    E5 -->|"queue status lines (paradigm-cleanup gate)"| P0
    P0 -->|"nightly run evidence reports"| E5
```

Target products: r-theory-rewrite (1 graph), the forum app in lampy-admin
(3 graphs: forum, forum-search, forum-thread), lampy-installer (5 graphs),
bible-project (8 graphs: the monolith plus account, api, greek,
interlinear, variants, verse, and word splits), the bible-project MCP
gateway PR #33 surface (4 graphs: pr33, pr33-edit, pr33-exec, pr33-root),
and the Facebook profile daily routine (1 graph; standing daily
management, not a repo) — 22 .ceg files in total.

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
    D1[("D1 .ceg model files")]
    D2[("D2 generated suites")]
    D3[("D3 bug database and ledger")]
    D4[("D4 state watermarks")]
    D5[("D5 GPT-queue evidence reports")]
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
    E5 -->|"paradigm-cleanup status line"| P6
    P6 -->|"preflight checks and suite runs"| P5
    P6 -->|"run evidence reports"| D5
    D5 -->|"evidence reports"| E5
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
`CEG_API_BASE` (default `http://127.0.0.1:8899`), and writes
`QA-RUN-<stamp>` evidence reports into the queue's `evidence/`
directory.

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
into the sync, not an owned entity.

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
  `http://127.0.0.1:8899`, evidence under the sibling gpt-queue).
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
