# Owner budget and provider status reads

## Purpose and authority

Complete the two currently unavailable owner reads, their real internal runtime
composition, generated contracts, client validation and English/Hindi console.
This is one cohesive Phase 1 increment, not an assessment-only deliverable.
The user has preapproved small design changes. These are read-only projections
of existing authorities; no new capability, commissioning ceremony or effect is
introduced. The installed owner listener and household/RP discovery remain
separate, unfinished work; this increment must not claim an installed console.

Use the existing linked worktree. No Git writes, installations, dependencies,
network, listener/browser launches, installed database/Keychain, provider calls,
robot/VPN operations, capture, signing or release actions. Offline tests use
private synthetic SQLCipher, ephemeral keys and substituted external boundaries.
Preserve the 306-path `owner-budget-provider` baseline and accepted accounting.

## Design choices

1. **Chosen: GET-specific DTOs and shared source assessment.** Existing PATCH
   provider/budget and POST review receipt DTOs remain byte-for-byte unchanged.
   New GET models express missing, invalid, unavailable and temporal states
   without changing mutation authority or success semantics.
2. Extending the shared DTOs would widen mutation receipts and retain misleading
   provider-wide price hashes. Rejected for unnecessary coupling.
3. Leaving reads unavailable, or returning healthy fixture/default values, would
   not deliver the console. Rejected. A transient source failure is represented
   truthfully, while real sources are required in owner composition.

Existing card styles are retained. No visual companion or browser session is
needed. Clarifications about new authority are not resolved by this design.

## Shared assessment contracts

All times are exact aware UTC datetimes. All numeric facts are exact integers,
not booleans, strings or floats. Assessment functions are read-only/pure: they do
not query SQL, read Keychain, invoke providers, load files or mutate enforcement.

`ProviderReviewAssessment` is a frozen slots dataclass with `state`,
`review: ProviderReviewV1 | None`, `reviewed_at: datetime | None`, and
`next_change_at: datetime | None`. Define `assess_openai_review(*, raw: object,
updated_at: object, model: str, purpose: str, observed_at: datetime,
runtime_identity: RuntimeProviderIdentity | None) -> ProviderReviewAssessment`
in `services/providers/review.py`, alongside the canonical parser and predicates.

Review states and precedence:

- `missing`: both row values absent; metadata absent.
- `invalid`: malformed/noncanonical stored review or timestamp, nonpositive or
  over-90-day interval, malformed/self-inconsistent hard-limit commitment.
  Metadata absent. An accepted-only record never implies rejection.
- `not_yet_valid`: structurally valid record, observation before reviewed_at.
- `stale`: structurally valid record, observation at/after expiry.
- `not_covered`: valid current record omits the exact configured purpose/model.
- `unavailable`: record is otherwise current but fresh runtime identity was not
  available or has an invalid representation.
- `drifted`: a well-formed observed runtime identity differs from the record's
  project/credential binding. This is identity drift, not inferred source drift.
- `current`: existing `_require_current_review_for_identity` accepts the exact
  route and fresh identity. No invented identity derived from the review itself.

Only missing/invalid omit stored metadata. Future reviewed_at and current expiry
are next-change boundaries. Unsupported caller route/time is an argument error,
not a fabricated source state. The only configured tuples are
`(cloud_stt,gpt-transcribe,stt)`, `(cloud_reasoning,gpt-5.6-sol,llm)` and
`(cloud_tts,tts-1,tts)`.

Add `services/budget/catalog_assessment.py` with frozen slots
`PriceAssessment(state, records: tuple[PriceRecord,...], next_change_at)` and
`FxAssessment(state, record: FxRecord | None, next_change_at)`; functions
`assess_route_prices(catalog: PriceCatalog, *, provider: str, model: str,
category: str, observed_at: datetime)` and
`assess_fx(catalog: PriceCatalog, *, observed_at: datetime)`.
States are `current | missing | stale | not_yet_valid | ambiguous | invalid`.
Revalidate exact immutable catalog/record shapes, numeric bounds, strings,
intervals and existing schedule invariants; dataclass construction alone does
not prove a subsequently tampered object valid. Reuse `current_prices/current_fx`
for current selection. Different overlapping schedules are ambiguous, with no
selected metadata. For no active price schedule, select the uniquely earliest
future schedule, otherwise the uniquely latest expired schedule; ties are
ambiguous. No matches means missing. Invalid/missing/ambiguous carry no metadata.
Each route retains its actual source digest; no synthesized aggregate digest.
Read-assessment metadata must fit the strict GET representation: versions exclude
C0/C1/DEL controls while retaining ordinary Unicode, and exposed source/dashboard
digests are nonzero lowercase SHA-256 hex. A source outside those bounds is invalid
with absent metadata; it must not assess current then fail DTO reconstruction.
This projection-only check does not alter existing effect-time enforcement.
Next-change is the earliest relevant future start/current expiry, including a
future overlapping schedule's start. FX is assessed independently.

## GET-only public contracts

Create `api/provider_budget_read_dtos.py` using existing strict OwnerApiModel
patterns. Register its models; change only GET response/port names. Keep every
legacy mutation model and the provider path parameter's legacy enum unchanged.
Unknown fields and inconsistent state/metadata combinations are rejected in
Python and TypeScript. Digests are nonzero; versions exclude C0/C1/DEL controls.
Digests/versions are bounded, exact UTC and unique frozen
route tuples are checked. Aggregate totals allow 0..9,000,000,000,000,000 (the
canonical accounting limit), not the per-charge 1,000,000,000,000 limit.

Exact model fields:

| Model | Fields |
| --- | --- |
| OwnerReviewEvidenceView | state (review enum), reviewed_at?, expires_at?, source_sha256?, dashboard_sha256?, hard_limit_micros_usd? |
| OwnerPriceEvidenceView | state (price enum), pricing_version?, effective_at?, expires_at?, source_sha256? |
| OwnerFxEvidenceView | state (price enum without ambiguous), fx_version?, effective_at?, expires_at?, source_sha256?, micros_sgd_per_usd? |
| OwnerActivationEvidenceView | state=current/missing/unavailable/not_required, issued_at?, expires_at? |
| OwnerProviderRouteView | purpose, category, model, availability=ready/blocked/unavailable, review_state, pricing, activation |
| OwnerProviderView | provider=openai/qwen, configuration_enabled:bool/null, toggle_supported:bool, availability=ready/blocked/disabled/unavailable, review:OwnerReviewEvidenceView/null, routes, updated_at:null |
| OwnerProviderListView | generated_at, runtime_identity_observed_at?, fx, providers |
| OwnerBudgetFreezeView | state=none/present/invalid/unavailable, reason_code?, recorded_at? |
| OwnerBudgetView | generated_at, month_key, timezone=Asia/Singapore, soft_limit_micros_sgd, hard_limit_micros_sgd, spent_micros_sgd?, reserved_micros_sgd?, projected_micros_sgd?, accounting_state=recorded/unknown/unavailable, freeze, state=ok/soft_warning/hard_stopped/unavailable, provider_review_state, pricing_state, updated_at:null |

Question marks mean required nullable fields, not omitted keys. All metadata in a
valid evidence group is present together, otherwise all null. Review metadata
needs positive <=90-day lifetime. Activation has metadata only when current;
`not_required` is only reasoning. Configuration and aggregate mutation time are
not invented. OpenAI has configuration_enabled=null, toggle_supported=false,
exactly the three routes and a review. Optional Qwen is omitted when absent;
when configured it has its actual enabled flag, toggle_supported=true, no review
and no routes. False config means disabled; true means unavailable, not healthy.
No public search route is added merely because its name occurs in a review.

Route `ready` requires current review, price and list FX plus current speech
activation (reasoning requires `not_required`). `unavailable` means identity or
activation could not be verified; other failed evidence means blocked. OpenAI
aggregate: ready if every route ready; otherwise unavailable if any unavailable,
otherwise blocked. Review aggregate precedence is invalid, drifted, unavailable,
missing, not_covered, not_yet_valid, stale, current. Price aggregate precedence is
invalid, ambiguous, missing, not_yet_valid, stale, current, including FX.
These are administrative evidence observations, never live provider-health probes
or authorization tokens. UI must say this explicitly.

## Runtime and authenticated transaction

`OwnerProviderBudgetReadSources` is a frozen repr-redacted slots bundle with the
exact effective `provider_defaults`, `price_catalog`, `runtime_identities`, and
`activation_evidence`. Define it in `bootstrap/owner_provider_budget_sources.py`.
ProductionContainer.build constructs it internally from the SAME defaults,
catalog and runtime identity used by Core/BudgetGuard and a receipt-key-derived
SQL activation store. Add a private slot and fail-closed accessor; do not add
identity/bundle injection to ProductionContainer.__init__ or build. The existing
production identity-ownership invariant remains intact. No private BudgetGuard
attribute inspection or new defaults-file reload is needed.

Require this bundle in both `build_owner_profile_mutation_runtime` and
`build_owner_read_ports`. Their already-required household/authentication/RP are
not guessed from Guest/Reachy state. Wire `SqlOwnerProviderBudgetReader.providers`
and `.budget` instead of the two unavailable functions. Update existing internal
composition fixtures with explicit synthetic sources. Other nine unavailable
sources remain truthful, unchanged. Source bundle exposure does not start a server.

Each read validates exact current owner context/household, performs an initial
rollback-only owner authorization before any external identity read, then samples
the real identity off-thread outside the SQL lock. A failed ordinary identity
read becomes unavailable, not a raw exception or fabricated identity; cancellation
propagates. Sample its completion UTC time explicitly. Inside a new owner UoW,
reauthorize, observe review/activation/accounting, reauthorize immediately before
return, enforce monotonic clocks and every next-change/expiry boundary, and roll
back. Recheck time after rollback before publication. No blocking identity I/O
under SQL ownership; no detached tasks or weakened async result boundary. Transfer
only supported immutable primitives from run_sync and reconstruct public DTOs.

Move existing speech policy/pair binding into shared service helpers; do not
duplicate/weaken it. Provide `require_current_openai_speech_policy_in_transaction`
with an already observed immutable identity, and
`require_current_openai_speech_activation` with existing policy/STT/TTS evidence.
Installed PTT delegates to the same helpers. Add a public caller-UoW method to
SqlCloudActivationEvidenceStore returning canonical verified pair bytes, using
its existing HMAC/currentness verifier; never open/close another UoW there.
Missing pair rows are missing; any verification/policy/pair failure is unavailable.
The caller-UoW method raises `CloudActivationEvidenceMissing(PermissionError)`
for an absent member of an otherwise structurally valid pair; present malformed
or oversized rows raise ordinary PermissionError. Distinguish absence with a
bounded metadata/value query, not the old length-filtered query's missing result.
Current requires actual HMACs, exact policy/provenance binding, matching pair
times and key ID, distinct receipts and existing maximum age. No fabricated
subject context, provider request, consent or live health probe.

## Budget ownership, totals and freeze

Before exposing database-wide totals, require exactly one canonical nonzero
household UUID in storage matching configured and authenticated household, plus
current owner authority. Stream all budget reservations and their canonical
`budget.turn.<id>` bindings; require exact reservation/request/attempt/household
binding and a bijection (including orphan bindings). Do not add household filters
to global enforcement totals. Scope ambiguity denies the whole budget read.
No profile labels, private memory or raw provider/credential identifiers appear.

Call the accepted read_budget_accounting_snapshot in that same UoW. Do not re-sum
ledger UsageView, cap/truncate totals, or change guard comparison/write behavior.
Amounts are recorded settled charges, outstanding reserved/sent amounts, and
their exact sum. These are recorded commitments, not a final provider invoice.
Unreadable/invalid/overflowing accounting yields all three amounts null and
accounting_state=unavailable. Valid amounts with an unknown-overage or malformed
freeze retain their known recorded values but accounting_state=unknown; UI labels
them recorded amounts and says total liability may be higher. Never substitute 0.

Freeze state is presence-first: any marker stops egress. Validate <=2048-byte
canonical payload, exact keys, selected month, integer row version >=1 and canonical
nonfuture updated_at. Allowed reasons are provider_usage_partial_unknown_overage,
provider_usage_missing_unknown_overage, provider_usage_out_of_range_unknown_overage,
budget_total_missing_unknown_overage, budget_total_invalid_unknown_overage,
hard_cap_actual_exceeded, estimate_overrun, privacy_shield, deployment_lifecycle.
Unknown-overage reasons require false overage_known, null effective, bounded
nonnull hard limit and reservation UUID. Known-overrun reasons require true,
bounded numeric fields and reservation UUID; hard_cap_actual_exceeded additionally
requires effective > recorded hard limit. Privacy/lifecycle require false and
null effective/hard limit/reservation. Reservation-bearing markers must match a
real reservation/month/household binding. Recorded historical hard limit must NOT
be compared to today's limit. Marker data is recorded metadata, not an invoice.
Invalid marker keeps freeze=invalid with null reason/time. SQL failure means
freeze=unavailable. No marker means none. Valid privacy/lifecycle markers do not
by themselves make accounting unknown. Do not expose unvalidated payload values.

Budget state precedence: known present/invalid freeze => hard_stopped even below
cap; otherwise unknown freeze/accounting => unavailable; otherwise committed >
hard => hard_stopped; otherwise noncurrent review/pricing => unavailable;
otherwise committed > soft => soft_warning; otherwise ok. Equality at either cap
preserves existing guard behavior. Use actual runtime defaults for limits,
0 <= soft <= hard <=150,000,000. Aggregate updated_at is always null. Check Singapore
month rollover as a publication boundary, not just provider expiries.

## Console and acceptance

Render budget, provider and existing search cards independently. Display explicit
localized state text, configuration versus activation, observation times, route
price/FX versions/digests, recorded amounts and uncertainty/freeze reasons. Null
amounts render unknown; never pass them to the currency formatter. Only Qwen may
show its existing toggle, additionally guarded by existing mutation capability.
Keep budget/review mutation flows and effects unchanged, including refresh and
session invalidation behavior. No new raw enum English in Hindi mode.

Acceptance requires pure assessment truth tables, real synthetic SQLCipher
ownership/freeze/totals/current-owner/race tests, actual authenticated ASGI GETs,
unchanged mutation-schema hashes, generated contract consistency, TS validators,
EN/HI independent-card rendering and the offline guest PTT regression after shared
activation extraction. Test source faults, missing/future/expired/ambiguous
evidence, malformed representations, equality bounds, month/expiry/revocation
races, no commits/writes, no calls under SQL lock, and optional-route absence.
Independent component and integrated reviews plus root combined verification
are required before this increment is accepted. Full Phase 1 remains active.

## Design checklist

- [x] Source context and existing alternatives inspected; no visual decision.
- [x] Small-change authority and major/out-of-scope boundaries distinguished.
- [x] GET-only compatibility and exact state semantics selected.
- [x] Self-review: no healthy defaults, fabricated identity, mixed-household
  totals, aggregate price hash, new production identity injection or live claim.
- [x] Reader/client/UI implementation and final verification accepted.
