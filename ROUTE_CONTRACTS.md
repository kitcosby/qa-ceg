# BibleApp first-party route contracts — candidate reconciliation 2026-12-04

Status: source-derived route inventory from the current staging Flask source after removal of the retired hidden-feature predicates. This is a candidate acceptance map, not a claim that every route has passed runtime qualification. HTML and JSON contracts are separate even when they resolve the same lexical data.

- Source: `/opt/stage/flask/app_v2.py`
- Source SHA-256: `3178772f77891e35c428b79b9e6cf9b12f5fdb261a8af73100f7fd2c6f8c4868`
- Route decorators inventoried by Python AST: 37 unique route patterns.
- The Greek routes are present in the deployed/staging source: `/trilinear`, `/trilinear/<int:n>/<int:c>`, and `/gword/<path:key>`. The repository copy remains stale and is not the source of truth for these handlers.
- Kit retired the hidden-verse feature on 2026-12-04. The seven former hidden rows were reset to visible; REQ-BB-018 and hidden-state acceptance are retired. The legacy `verses.hidden` column remains in the schema but no route contract may depend on it.

## HTML, document, form and page routes

| Route | Methods | Contract summary | CEG owner |
|---|---|---|---|
| `/` | GET | Home/door page, optional saved-position continuation, links to reading, books, variants and translations. | root |
| `/books` | GET | Lists corpus books. | root |
| `/book/<int:n>` | GET | Lists chapters with Hebrew-word availability. | root |
| `/chapter/<int:n>/<int:c>` | GET | Lists verses in the chapter with Hebrew-word availability. | root |
| `/verse/<int:n>/<int:c>/<int:v>` | GET | Hebrew word boxes, translation-choice controls, reading/export links. | verse |
| `/choice` | POST | Authenticated, CSRF-protected translation/word choice; validates ownership and redirects to the supplied next path. | verse + account |
| `/translations` | GET, POST | Lists built-in/public and user-owned translations; POST creates an owned translation with auth and CSRF. | account + verse |
| `/reading/<tid>/<n>/<c>/<v>` | GET | Single-verse clean reader; resolves accessible translation; no chapter-navigation chrome. | verse |
| `/read` | GET | Redirects to saved reading position or first chapter. | verse |
| `/read/<int:n>/<int:c>` | GET | Chapter reader with translation selection, saved-position persistence and previous/next chapter navigation. | verse |
| `/export/<int:tid>` | GET | Plain-text translation export; unknown format is flagged for research but not rejected. | verse |
| `/word/<int:wid>` | GET | Hebrew word detail, lexical/context fields and bibliomancy. | word |
| `/variants` | GET | HTML variant explorer; variance-only dropdown, direct word-ID resolution, unknown-ID and no-variants states. | variants |
| `/papyrus-tile.png` | GET | Static repeating background asset. | root/interlinear asset |
| `/interlinear` | GET | Redirects to first interlinear verse. | interlinear |
| `/interlinear/<int:n>/<int:c>/<int:v>` | GET | Hebrew-order word controls, KJV alignment, dynamic book/chapter/verse navigation and adjacent-verse rollover. | interlinear |
| `/signup` | GET, POST | HTML account creation; CSRF and 12–1024 password policy; success authenticates and rotates CSRF. | account |
| `/login` | GET, POST | HTML login with CSRF and active-account checks. | account |
| `/logout` | POST | HTML/session logout with CSRF; clears session. | account |
| `/trilinear` | GET | Redirects to `/trilinear/1/1`. | Greek |
| `/trilinear/<int:n>/<int:c>` | GET | Greek/Hebrew trilinear chapter with edition controls and chapter/book navigation. | Greek |
| `/gword/<path:key>` | GET | Greek lexical card by Strong's key or `lemma:<lemma>`, with occurrence links. | Greek |

## JSON API routes

| Route | Methods | Contract summary | CEG owner |
|---|---|---|---|
| `/api/books` | GET | Ordered corpus book identifiers/names/testament. | API |
| `/api/chapters/<int:n>` | GET | Available chapter-number array; empty array is valid for no match. | API |
| `/api/verses/<int:n>/<int:c>` | GET | Available verse-number array; empty array is valid for no match. | API |
| `/api/verse/<int:n>/<int:c>/<int:v>` | GET | Single verse JSON payload; unknown reference is 404. | API |
| `/api/chapter/<int:n>/<int:c>` | GET | Chapter JSON payload; unknown chapter is 404; per-word variants omitted for size. | API |
| `/api/word/<strongs>` | GET | Hebrew or Greek Strong's JSON lookup; separate from Greek HTML `/gword`. | API |
| `/api/word-options` | GET | Validates 1–100 numeric word IDs and returns phrase groups/lemma keys. | API |
| `/api/search` | GET | Requires non-empty query; bounded ranked YLT-computed search results; backend failure is controlled 503. | API |
| `/api/search/variants` | GET | Hebrew spelling-variant search; pointed marks stripped; malformed/non-Hebrew query rejected; exact fallback may remain available if semantic backend unavailable. | API |
| `/api/auth/bootstrap` | GET, OPTIONS | Origin validation when supplied; OPTIONS preflight; anonymous/authenticated state and CSRF bootstrap. | API + account |
| `/api/auth/login` | POST, OPTIONS | Origin, CSRF and credentials; 401 invalid credentials; authenticated JSON on success. | API + account |
| `/api/auth/signup` | POST, OPTIONS | Origin, CSRF, JSON and password policy; 409 duplicate; 201 on success. | API + account |
| `/api/auth/logout` | POST, OPTIONS | Origin and CSRF; clears session and returns anonymous state. | API + account |
| `/api/auth/csrf` | GET, OPTIONS | Preflight; authenticated GET returns CSRF; anonymous GET 401. | API + account |
| `/api/auth/token` | POST, OPTIONS | Origin, authenticated session and CSRF; token issuance or controlled 4xx/5xx failure. | API + account |

## Acceptance distinctions

- HTML `/trilinear` and `/gword` are not interchangeable with JSON `/api/word`.
- HTML account routes and JSON auth routes have separate method, CSRF, origin, status and response contracts.
- `/reading/<tid>/<n>/<c>/<v>` is a single-verse reader; `/read` and `/read/<n>/<c>` are saved-position/chapter-reader contracts.
- Root page effects, word-detail effects, variants HTML, Greek HTML, interlinear HTML, and JSON API effects remain separate graph ownership domains.
- This route inventory establishes source presence and method signatures only. It does not close route-family runtime coverage or graph requirement coverage.
- Hidden-feature removal is complete at the data ruling level and source-predicate level in the current deployed/staging files. No hidden branch remains in candidate graph acceptance; no schema column drop is performed.

## 2026-12-04 hidden-feature retirement supersession

Kit's 2026-12-04 ruling retires hidden-verse functionality and REQ-BB-018;
the seven formerly hidden rows were reported reset to visible. Consequently,
the historical query-level observations above about missing/present hidden
predicates are no longer acceptance requirements for this CEG round and must
not be represented as hidden-state success/failure branches. The old notes
remain as provenance of the earlier investigation only. This CEG filing does
not edit deployed or staging SQL/source, alter database rows, or deploy the
separately proposed suppression patch.
