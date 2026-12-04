# Failure-mask audit — CEG cleanup round 2026-12-04

## Rule

A failure mask is not a generic way to suppress inconvenient failures. A new
M(trigger_input=state,effect_id) edge is justified only when source or runtime
evidence demonstrates a precedence relation in which one named FAIL effect
must suppress another named FAIL effect for the same state. Masks never
suppress SUCCESS effects and never target an entire input.

## Source-backed masks added

The following edges are grounded in the staged Flask source
/opt/stage/flask/app_v2.py, SHA-256
3178772f77891e35c428b79b9e6cf9b12f5fdb261a8af73100f7fd2c6f8c4868:

- Account graph: M(c26=invalid,f10) and M(c26=invalid,f12). HTML /login checks
  CSRF before credential lookup; HTML /signup checks CSRF before password
  length validation. Thus invalid CSRF suppresses the later wrong-credentials
  or password-policy failure.
- Account graph: M(c16=logged_out,f14). POST /translations checks for an
  authenticated user before CSRF, so the unauthenticated rejection suppresses
  the later CSRF failure.
- Verse graph: M(c5=logged_out,f16). POST /choice checks authentication before
  CSRF, so the unauthenticated rejection suppresses the later CSRF failure.

The graph uses distinct FAIL effect IDs where needed so a mask cannot suppress
a CSRF failure on an unrelated route. Relevant source lines: signup 570–583;
login 609–620; choice 1157–1161; translations POST 1232–1236.

## No-mask dispositions

The remaining graphs have no source-demonstrated overlapping failure effects
that require an M edge. The API graph uses one mutually exclusive request_class
input for its primary request classification; it does not independently
represent simultaneous Origin/CSRF/auth failures, so adding masks there would
invent a state relation not encoded by the graph. Root, Greek, interlinear,
variants, and word failure conditions are route/state disjoint in the current
model.

## Qualification boundary

This audit is a source/logic review only. It is not a full combination
enumeration, suite generation, evaluator run, or runtime test. The masks are
source-order deductions, not runtime demonstrations. Muse should independently
verify the source line ranges and parser behavior. Any later mask must identify
the two named FAIL effects, triggering state, evidence, and a regression proving
only the intended failure is masked.
