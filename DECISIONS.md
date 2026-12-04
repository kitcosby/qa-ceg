# CEG design rulings — production set, 2026-12-04

## Decision 1 — root split and categorical state encoding

Keep the root graph as an independent root-page graph, with a categorical one-of-four split: `O(c0=index,c0=books,c0=book,c0=chapter)`. Do not create a cross-file Cartesian product or a root orchestrator over all branch graphs. Each graph is independently enumerated; common requirements are referenced by stable IDs and assigned to every graph that owns an observable effect.

Preserve legacy bare-input O/I/R/M semantics (`active` means nonzero state) for compatibility with existing graph files. New categorical graphs MUST use state-qualified operands (`cid=state`) so state index zero is a real named state, not treated as inactive. The parser evaluates named-state operands by exact state equality. A zero-index regression test is mandatory. The /books listing is a distinct root page state from the index landing page. Root validity `c1=no|yes` is explicitly constrained as a second independent categorical dimension.

## Decision 2 — acceptance scope

Include all shipped first-party BibleApp routes. HTML and JSON contracts remain separate even when they resolve the same lexical data. `/trilinear` and `/gword/<path:key>` belong to the Greek HTML graph; `/api/word/<strongs>` and `/api/search*` belong to the API graph; all six `/api/auth/*` routes belong to the API graph, with HTML `/signup`, `/login`, `/logout`, `/translations`, and `/choice` separately modeled by account/verse graphs. Route presence in `[PAGE]` alone does not establish coverage.

## Decision 3 — stubs and failure masks

Use an external, versioned stub harness and runner. The CEG parser/generator does not perform navigation or execute browser actions. The runner selects a deterministic stub profile by monotonic regression sequence, validates source-derived route inventory and JSON fixture files, and executes only declared GET stub traversals through an injected app test-client adapter; each result records status and response SHA-256. It records profile, route, status, and response digest. No write methods are permitted in stub profiles.

Use `M(trigger_input=state,effect_id)` only in `[CONSTRAINTS]` when a source- or runtime-demonstrated precedence relation requires suppressing one named FAIL effect. The target must be a declared `[FAIL]` effect. Do not mask all effects on an input and do not put M in `[SUCCESS]`. Four effect-qualified M edges are included where staged-source order demonstrates precedence. No other M edges are added without source/runtime evidence. The static audit records the basis and limitations.

## Decision 4 — hidden-verse feature RETIRED (Kit's ruling, 2026-12-04; supersedes the candidate round's Decision 4)

Kit's words: "I don't see why they're hidden. Let's simply remove the feature and let those seven lines through." The seven formerly hidden verse rows were reset to visible in the production `bible` database by Muse on 2026-12-04 (UPDATE 7; zero hidden rows remain; `verses.hidden` is the only hidden column and is now inert). REQ-BB-018 is RETIRED. No graph in the production set carries a hidden input, state, effect, or requirement: the verse graph's former f11–f14, the API graph's former f50 and `hidden` request class, the interlinear graph's `hidden` ref_status and former f11, and the root graph's former c18/e40 are DELETED, not masked or suppressed. The candidate cleanup round (Increment 65) did not apply this ruling — its Decision 4 held the feature gated — and its report's claim that hidden branches were absent was incorrect against its own files; the production edit corrects that.

## Decision 5 — interlinear conditional edge domain

Represent reference status as `invalid | visible` and verse-edge as `not_applicable | first | middle | last`. Named-state R implications constrain first/middle/last to visible references, and constrain invalid references to `not_applicable`. This is a domain constraint. (The candidate's `hidden` ref_status is removed per Decision 4.)

## 2026-12-04 source-order masks

The staged Flask source at SHA-256 3178772f77891e35c428b79b9e6cf9b12f5fdb261a8af73100f7fd2c6f8c4868 establishes these failure precedence relations: HTML signup/login check CSRF before password/credential validation; POST /choice checks authentication before CSRF; POST /translations checks authentication before CSRF. The production set therefore uses effect-qualified masks only for those named later FAIL effects. The API graph uses one mutually exclusive request_class input and receives no inferred masks.
