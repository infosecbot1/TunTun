# Search probe execution: approved-contract mapping

2026-09-23; source only. Only this new report written; no code, old-report,
Python/import/SQL/test/static/Git/runtime/external/installed/device actions.
`core/` means `apps/core/src/tuntun_core/`. Concurrent writer versions are
observations, not a freeze. This maps implementation prerequisites; it adopts no
new design or authority exception.

## Finding

Existing policy already permits an explicitly initiated provider capability
probe, but does not exempt it from search identity, consent, privacy or household
budget. The no-new-policy implementation direction is a fixed synthetic probe
inside a genuine owner/adult admitted search operation, using existing owned
reservation/route/call/settlement producers. A concrete first-pass-only owned
composition is missing. It cannot currently be assembled just by filling the
probe's `execution` argument with an existing production object.

A separate commissioning principal, consent-free probe, synthetic household
budget, startup probe or independent commissioning allowance is NOT established
by the inspected policy. Introducing one would be a major authority decision,
not fixture plumbing. No such exception is needed to preserve the approved
owner/adult path; its implementation still depends on genuine current identity
production identified in the frozen context report.

## Normative authorization

Anchor §12.3 requires the deployment/account probe before enabling search
(`anchor-design:456–462`); §13 exposes advanced-owner probes without weakening
authentication/policy (`:494`). Controlled-web execution globals 4–6 require
current owner/adult, adult self WEB_SEARCH consent and reservation before every
attempt (`controlled-web:18–20`). Globals 18,23–24 require cancellation,
conservative settlement, disabled SDK retries and an explicit live-probe flag
(`:32,37–38`). The probe's synthetic query changes content, not authority.
Ordinary tests remain entirely local/synthetic.

Anchor budget §12.4 (`:464–472`) requires token-plus-tool prices, Singapore-month
atomic S$150 cap and the dedicated current project-scoped non-admin credential;
provider hard-limit review is defense in depth, not local budget permission.
`docs/operations/provider-setup.md:3–12` requires explicit owner decision,
security/budget review, approval evidence and rollback. Thus an explicit flag
alone is insufficient. There is no search-specific owner action/approval DTO
defined by these probe passages; composing the existing owner-authorized entry
without expanding its authority is implementation, while inventing a new
approval power would need review.

## Minimum concrete producer chain

1. Before probe execution, obtain a genuine current owner/adult context on the
   real SessionManager admission, exact household/context-session/turn, shared
   native PrivacyAuthorityStore and PrivacyOperationTracker. Require actual
   WEB_SEARCH consent, current provider/citation reviews, online preflight and
   signed current search price. Preserve any additional existing cloud-reasoning
   prerequisite if using the current production turn-authority provider; do not
   silently remove it because this is first-pass-only.
2. Use the fixed `build_openai_search_capability_probe_wire_request()` body
   (`adapters/openai/search.py:193–201`), including its result cap 1, and bind its
   canonical bytes using `provider.request.web_search`. Probe execute receives
   provider/model/project/body, NOT household/session/turn. Therefore its concrete
   producer must retain a genuine admitted operation, not infer authority from
   those arguments or probe validation UUIDs. Reject any provider/model/project/
   body mismatch before claim.
3. Reuse `WebModePolicy.decide` (`search/mode_policy.py:140–272`) under actual
   handoff/record ownership. It checks consent/reviews, derives Singapore month,
   mints request/attempt IDs, calls `SearchBudgetService.reserve_one_call`, and
   persists the route with real reservation/pricing, subject generation,
   household/session/turn, consent/privacy generations and 30-second TTL.
   `consent_budget.py:78–117` uses mandatory owned status reservation and exactly
   one WebSearchUsageUnits tool call. `BudgetGuard.reserve:744–746` explicitly
   rejects generic WEB_SEARCH reserve. No direct legacy reserve/persist shortcut.
4. Call `SearchRouteAdapterAuthorizer.authorize` (`route_authorization.py:
   1844–1890`) for the exact fixed intent: real current SQL prerequisites,
   unconsumed route and atomic provider-call claim produce SanitizedSearchRequest.
   Pass this to `SearchProviderExecutionAuthority.execute` (`provider_execution:
   477–560`) with exact probe bytes, invoke and observer. Its SQL checks bind
   budget.turn to household/turn/request/attempt (`:231–299`); route binds session
   and subject. Project binding comes from the real current provider review and
   runtime identity, not a project column in BudgetReservationRequest; the
   adapter must additionally compare the probe's supplied project commitment to
   that same identity before dispatch.
5. Execution marks the exact reservation/call sent, invokes real
   `ProviderGateway.send_preclaimed`, observes usage, finishes the actual call
   and shields BudgetGuard settlement before returning the genuine GatewayResult
   (`provider_execution:323–417,477–560`; `gateway:264–320`). Probe.run validates
   source/citation contract and requires exact observed usage before acceptance
   (`search_capability_probe:462–520`). Missing/invalid usage cannot establish
   the first capability proof; still terminalize financially. Registry admission
   follows only the actual accepted attestation, never precedes it.

## Missing composition, cancellation and review snapshot

Current ControlledSearchWorkflow owns start/decision/plan (`workflow:906–932`),
but its only resumption is answer: consume -> registry factory -> first-pass ->
two-pass result (`:1311–1367`). Factory calls registry.get before a probe can
register an adapter (`:812–850`). No owned first-pass-only probe entry/terminal
producer exists. Required implementation must reuse the private ownership
machinery without exposing records/permits, fabricating a plan, manually
resuming its private state from a fixture, or treating a probe as a user answer.
Its status terminal source must represent the actual probe outcome, not a
fabricated search answer/receipt. Exact event/terminal-source integration is a
scoped internal contract design prerequisite; the current status contract must
not be bypassed or weakened to avoid it.

The approved search-handoff design (`handoff-design:28–57,76–146`) requires one
existing admitted lease before the first await through reservation, execution
and cleanup; seal/fence, actual producer quiescence, shared cancellation-safe
cleanup and sticky failed proof. The probe executor must participate in real
subject revocation/active-task cancellation and session/privacy shutdown, not
just await invoke. `ActiveTaskTrackedSearchAdapter.search:99–116` is the existing
search-task registration mechanism, but its signature/result differs from raw
probe invocation. Preserve equivalent actual registration in the scoped
composition; do not add an untracked optional mode.

Pre-send rejection uses execution's exact release-or-settle evidence
(`provider_execution:417–446`); potentially sent/cancelled calls settle
conservatively. Neither cancellation nor probe failure proves unsent. Verify
the final dispatch await boundaries: preclaimed gateway supplies no generic
RoutePrivacyPermit (`gateway:264–307`); calling it directly does not establish
native privacy/active cancellation coverage. This is a concrete covering-test
obligation, not a claim that generic gateway fencing covers the probe.

Probe requires a synchronous `require_current(provider,model,purpose,now)`
(`search_capability_probe:109–119,314–324`). Actual
`SqlcipherCurrentProviderReviews.require_current` needs a native transaction
(`review.py:666–689`). Required bridge: async preflight through the same F,
actual SQL reader plus runtime identity, canonical review bytes across the native
boundary, then a bounded immutable synchronous snapshot validating tuple/time/
project. Recheck authoritative SQL review immediately before I/O through existing
dispatch prerequisites, and reject snapshot/version drift. Never keep an open
transaction or return an awaitable from the synchronous method.
`_ProbeBoundSearchAdapterProviderReviews` accepts an already-attested record and
cannot bootstrap that record. The snapshot bridge is normal implementation,
not authority to synthesize a review.

Owner-attended review commissioning (`review:427–505`) creates the real current
review without provider calls; it does not admit a billable probe. Speech
commissioning (`openai_speech_activation_commissioning:222–228,636–740`) is
purpose/model-closed to STT/TTS, storing distinct governance runtime records. Its
UUID-named reservation is not the ordinary household WEB_SEARCH budget ledger.
Do not generalize it into search permission or reuse its receipt as settlement.

## Required local tests and limits of existing tests

Add a producer-level test with genuine admitted identity/consent/review, owned
status reservation/route, real authorizer, gateway, call repository and settlement;
only external response is synthetic. Reopen SQL and verify exact household/month,
turn/session route, provider project review, call/receipt/reservation linkage,
one tool charge and final accounting before accepted registry registration.

Cover wrong/missing admission, child/guest, consent/review/project/pricing drift,
body mismatch, duplicate execution, cap denial, missing/invalid usage, rejected
source contract, and cancellation at reserve, consume, mark-sent, invocation,
receipt finish and settlement. Assert zero invocation for preflight denial;
no second claim, outstanding producer or false unsent refund after cancellation;
registry stays closed on any unproven probe. Test synchronous snapshot expiry,
native result handling and drift between snapshot and dispatch.

Existing probe tests `:460,728,736,858,939,1445–1486` cover shape/drift/cancel but
their `_ProbeExecution:114–139` returns fixed UUID 99. Execution-authority tests
`:257–442` cover dispatch/wire/privacy/cancellation locally; they do not create a
probe producer. Owned-budget tests `:449–675,1441–1453` cover financial ownership
and reject generic search reserve. The old provider-execution test `:27–95`
uses legacy generic reserve and fabricated route fields: not a usable genuine
probe fixture. No test was run here; full readiness remains open.

## Exact observed hashes / anchor key

`anchor-design` = docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md;
`controlled-web` = docs/superpowers/plans/2026-08-27-tuntun-phase1-controlled-web-execution.md;
`handoff-design` = docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md.
Service filenames above are within core/services/search or core/services/providers
as named. Test anchors are under tests/integration/search.

| File | SHA-256 |
| --- | --- |
| anchor-design | 99b76bfce30f82ce32462def71902beabe917f7f9ef4bb5db026d9fcb3672084 |
| controlled-web | b7205c20f0e050d53de9c0d615316a4988e1e1a4bfc344c0d8edcdccd2a97f9c |
| handoff-design | be53390776373b3dfaad0922bf75cdb6cae7b541f1e69e2739726ba9d535960f |
| docs/operations/provider-setup.md | 0c824bb0b021624766a1b25d2b3544681a8ce6353f6e24f8424c2abab175b9e1 |
| search/consent_budget.py | 36efc2bbed9f592d3cfc1c85f4ca288ecfc638aa5ee1b5d4a43177fe626d7d05 |
| search/mode_policy.py | 77733f5b7a44e08e7c7ac7d3df85656cd9c5411240fc11adf48f9a8b916be161 |
| search/provider_execution.py | 614ad0c631bef4f98dba24b37ec10b96f552e15630b8f738abef7bca1eb6a43c |
| search/route_authorization.py | 5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba |
| search/workflow.py | 0d79345e1ee39f770d35645d8136559e46f8ccb8abf60aeaee665799b21438de |
| providers/review.py | ffb65ab7b38beb7ddcfa2fe06cb06532bea770d7332841dc372df18e023385e6 |
| providers/search_capability_probe.py | 2e37dad67af98569824ca1be9cdb74d5ad745f8e8c070a1e185114da74f3957b |
| providers/gateway.py | 0bcbe6df44bfe95b9f2cecbb393f30c9f61dd27f438e54a294bfff6dca45a17c |
| providers/openai_speech_activation_commissioning.py | 7e4efbd81b6da2915438b0bb182d800db84f3b3fb89be9c14b7a319ba403ed6a |
| test_search_capability_probe.py | fe3f3720d319cf4a6f87c94ecd2b8c7c566a20fe05105676e521b839fd3e7fa8 |
| test_search_status_budget_writes.py | fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85 |
