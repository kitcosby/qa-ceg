# Production edit — CEG graphs, Muse's round, 2026-12-04

Ordered by Kit in the main chat ("Please use the existing graphs as a draft and
edit them to production value" / "I was hoping you would take a round and
produce the edit yourself"). This set replaces the active qa-ceg BibleApp
graphs and parser. Basis: the pre-existing active graphs as the draft, with
GPT's Increment 65 candidate (candidate-20261204) as the change source for the
cleanup fixes, reviewed and corrected by Muse before promotion.

## What the production edit does

1. Promotes the eight-graph set: root, account, api (new as its own graph),
   greek (new as its own graph), interlinear, variants, verse, word — with
   the per-graph defect fixes from the cleanup round (root /books split,
   account selector de-duplication and HTML/JSON separation, Greek selector
   de-duplication, interlinear middle-verse effect, variants duplicate-effect
   removal, verse page-state de-duplication).
2. Promotes the upgraded parser (state-qualified O/I/R operands; effect-
   qualified M with FAIL-target validation; legacy bare-input semantics kept).
3. APPLIES Kit's hidden-feature retirement (the candidate round did not):
   every hidden input/state/effect/requirement deleted from the four graphs
   that carried it; REQ-BB-018 retired in place with a comment record;
   DECISIONS.md Decision 4 rewritten, Decision 5 corrected. The production
   semantics test asserts the hidden state no longer exists.
4. Keeps the four source-backed failure masks (FAILURE_MASK_AUDIT.md) and the
   stub harness (manifest v2, route inventory v2, GET-only runner).

## Verification (this round)

- All eight graphs parse under the production parser; every declared input is
  represented in at least one constraint.
- Production semantics suite + stub harness suites run green (counts recorded
  in the deployment read-back, main chat report 2026-12-04).
- MANIFEST.sha256 generated over the installed production files from a single
  frozen snapshot; `sha256sum -c` must report zero failures. (The candidate's
  manifest failed 3 of 37 entries — root, api, verse graphs — one of the
  defects this round exists to close.)

## Legacy graphs — constraint discipline applied (second round, 2026-12-04)

At Kit's direction the discipline was extended the same day to the legacy
graphs of the other projects. Ten graphs gained explicit named-state O
domains for every input (forum ×3, lampy-installer ×5, profile,
r-theory-rewrite — the last keeping its existing R/M relations). The four
mcp-gateway-pr33 graphs were left byte-identical: their legacy bare-input
O/R/M constraints already cover every input and encode real cross-input
structure (attacker/race coupling) that a per-input state enumeration
would destroy. Semantics preservation was proven by exhaustive
enumeration before deployment: all 7,720 combinations of the ten edited
graphs give identical combo_ok and evaluate results before and after.
The production semantics suite again checks the whole ceg/ directory —
all 22 graphs. Originals are backed up at
backup-pre-production-20261204/ceg-legacy/.

## Not in this round

- No suite generation or evaluator/battery run yet (next step; clears the
  CEG cleanup hold for the BibleApp battery cycle, end condition 2).
- No live/staging adapter execution (stub runner still fake-adapter tested).
- No application source, database, or service changes.
