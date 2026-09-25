# Production answer-context fixture preparation — source only

2026-09-23. Scope: this NEW report only. No production/test/old-report edits,
Python, imports, collection, runtime, SQL execution, statics, Git, network,
external/device activity, cleanup, or children. This is a source-derived recipe
and gap report, not executed proof. The answer-path writer retains runtime.

`core/` below means `apps/core/src/tuntun_core/`. Anchors describe the observed
source versions in section 7; container/workflow/two_pass are concurrently owned
and may subsequently change. The prior authority recipe remains frozen at
`bf9fe61d08ee5faa9c2f09dc30cca4e1041e8f353a0df345165b452052da8249`.
Do not duplicate its setup. Apply the root's subsequent corrections: identity
container `search_feature_state="absent"` after actual Task1 capability evidence,
while controlled search stays enabled; provider-review native results cross as
canonical bytes and are decoded outside the worker.

## 1. Outcome and exact boundary

The genuine SessionManager admission/context-lease recipe exists. A complete
genuine identified production-authority + registry-probe positive recipe does
NOT currently exist in the inspected implementation: the only concrete core
identity-context implementation returns guest, and the probe execution port has
no concrete production implementation in the authoritative searches below.
Neither constructing a VERIFIED DTO nor returning a nonzero receipt UUID closes
those gaps. They remain Phase 1 requirements, not waivers.

A further mechanical native-result seam is present in identified authority:
`_subject_authority` returns the domain `ProfileClass` enum from `run_sync`;
that is not an exported contract enum allowed by the result boundary. Convert
the callback result to primitive profile-class text plus integer, then recover
`ProfileClass` outside the worker. This does not change authority policy.

## 2. Usable real session recipe

Reuse the SAME genuine SQLCipher factory `F`, actual budget guard `guard`, native
privacy authority `privacy`, clock, household/subject, consent producers and
review sources from the frozen report. Reuse its actual open native privacy
state, not a new permissive privacy double. For this extension choose fresh
nonzero `turn_id` and `session_id` and keep the same household everywhere.

```python
operations = PrivacyOperationTracker(privacy)
coordinator = TurnCoordinator(
    guard, _SyntheticReachy(), clock,
    privacy_authority=privacy, operations=operations,
)
sessions = SessionManager(coordinator)
admission = await sessions.open(
    household_id, turn_id, context_session_id=session_id,
)
async with sessions.active_context_lease(turn_id) as context:
    assert context.id == session_id
    assert context.household_id == household_id
```

These are existing constructors/methods, not proposed fixture APIs. Imports:
`PrivacyOperationTracker` from `core/services/privacy/operation_lifetime.py`,
`TurnCoordinator` from `core/services/sessions/turn_coordinator.py`,
`SessionManager` from `core/services/sessions/manager.py`.
`_SyntheticReachy` is the existing physical-only local port in
`tests/integration/budget/test_turn_cancellation_drain.py:26–36`. It returns a
synthetic SafetyReceipt and expressly cannot qualify robot safety. It is not a
no-op substitute for budget, native privacy, identity, or provider authorization.

SessionManager requires an exact TurnCoordinator (`manager:66–92`). The
coordinator checks `operations.authority is privacy_authority`
(`turn_coordinator:263–301`). `sessions.open` captures the native permit and
starts the coordinator before creating the exact SessionAdmission
(`manager:180–235`); `TurnCoordinator.start:381–424` performs operation admission.
Do NOT call `operations.admit_turn` separately first.

Use the very same `sessions`, `coordinator` and `operations` in the authority,
workflow and AttemptRunner. The workflow admission resolver must return only
`sessions.active` for the exact matching turn, rejecting absent/mismatched
admission; do not synthesize SessionAdmission independently. The actual context
lease (`manager:141–178`) checks active turn, ending/ended context, coordinator
result acceptance and lease lifetime. Tests can genuinely establish matching
context, wrong-turn rejection and shutdown/lease ordering on these real objects.
Cancellation still needs real search lifecycle/fence/settlement assertions;
opening/closing this session alone is not durable search cleanup proof.

Existing `tests/integration/search/test_search_operation_engine_handoff.py:
140–240` already uses real session/coordinator construction, but its fake
identity, policy, adapter and receipts do not prove production authority or
accounting. Borrow the session recipe, not its trust claims.

## 3. Actual identity producer gap and authentication reuse

Authoritative focused source searches performed:

* `async def require_current_for_turn|class .*IdentityContext` under core source:
  only `services/personalized_turn_context.py:91–92` (protocol) and
  `bootstrap/installed_live_cloud_production.py:419–424` (`_GuestOnlyIdentity`).
* `IdentityDecision\(|def require_current_for_turn|class .*Probe.*Execution|SearchCapabilityProbeExecutionPort`
  under `apps packages` Python sources: no concrete verified core producer;
  the testing scenario producer at `packages/testing/src/tuntun_testing/scenario.py:628`
  constructs UNKNOWN synthetic guest, not verified authority.

`_GuestOnlyIdentity.require_current_for_turn` validates a nonzero UUID then
returns None. `_Identity` in
`tests/integration/test_personalized_conversation_workflow.py:77–108` ignores
the turn and directly constructs IdentityDecision; guest-bootstrap API tests
have a comparable double. These are useful negative/shape fixtures only.
`adapters/identity/worker.py` is a bounded execution worker, not a decision
producer. No fixture method such as `attach_verified` was found or invented.

The actual `_ProductionSearchTurnAuthorityProvider` constructor is
`container:2068–2102`:

```python
_ProductionSearchTurnAuthorityProvider(
    sessions=sessions,
    identity=identity_context,  # genuine identified producer currently missing
    profiles=services.profiles,
    uow_factory=F,
    privacy_authority=privacy,
    consent_evidence=services.consent_evidence,
    clock=clock,
)
```

The `profiles` argument must expose the existing `get_persona_projection`; use
the identity services' real profile service, not a prepared PersonaProjection.
`prepare(turn_id=..., provider_context=...)` requires an exact
ProviderTurnContext, takes the real session lease, calls
`identity.require_current_for_turn`, and accepts a subject only from exact
IdentityDecision, VERIFIED status, unexpired time, exact UUID
(`container:2104–2178,2251–2260`). It then independently checks current SQL
household/subject active state, revocation, generation and real projection role.

IdentityDecision itself has no household/session/turn/evidence binding
(`packages/contracts/src/tuntun_contracts/identity.py:53–63`). IdentityRequest
does have household/session and bounded face/voice evidence (`:20–50`), but a
contract is not a producer. A consent authentication grant is action-bound and
consumed; it is not automatically a current-turn identity decision.

Minimum required production interface work: implement and compose a real
IdentityContextPort producer that establishes a current decision for the exact
admitted household/session/turn from an accepted identity source, checks
freshness/current subject, and invalidates on expiry/revocation/session end.
Do not convert the already-consumed `consent.grant` grant into VERIFIED status.
Selecting accepted identity evidence, whether local-auth can establish this
context, and its lifetime are policy/design choices requiring the governing
identity contract; they are not ordinary fixture plumbing. Once that source is
decided, wiring its current-turn reader is ordinary implementation. No new
authority bypass is suggested.

For real answer execution add CLOUD_REASONING consent through the EXISTING
local-authentication + mutation sequence in the frozen report: reuse the same
synthetic provisioned adult_self_consent credential and subject, but create a
fresh ActionBinding/GrantConsent with purpose CLOUD_REASONING, matching
parameters, and the actual latest receipt for that purpose (None if first).
Call real `auth.start(AuthenticationRequest(...))`,
`auth.verify(AuthenticationResponse(...))`, then
`services.mutations.grant_consent(command, grant.grant_id)` exactly once. Never
reuse the spent WEB_SEARCH grant or call `auth.consume` before the coordinator.
`services.consent_evidence.require(household_id,subject_id,session_id,
("cloud_reasoning",),now)` is the actual authority consumer
(`container:2231–2248`); it must yield exactly one nonzero receipt ID. Granting
cloud consent does not solve the independent identity-context producer gap.

## 4. Registry/probe admission: exact available sequence and missing link

Existing construction (`services/providers/search_capability_probe.py:247–309`):

```python
probe_runner = OpenAISearchCapabilityProbe(
    client=synthetic_client,
    validator=SearchOutputValidator(
        clock=clock, commitment_root=commitment_root,
        commitment_key_id=commitment_key_id,
    ),
    runtime_identities=identities,
    provider_reviews=synchronous_current_review_reader,
    citation_reviews=citation_compliance,
    execution=probe_execution,  # genuine production implementation missing
    request_builder=build_openai_search_capability_probe_wire_request,
    usage_observer=observe_search_accounting,
    timeout_seconds=1.0, clock=clock,
    attestation_root=commitment_root, attestation_key_id=commitment_key_id,
)
probe = await probe_runner.run()
registry = SearchAdapterRegistry(
    runtime_identities=identities,
    provider_reviews=_ProbeBoundSearchAdapterProviderReviews(probe),
    citation_reviews=citation_compliance, clock=clock,
    attestation_root=commitment_root, attestation_key_id=commitment_key_id,
)
registry.register_openai(probe, actual_search_adapter)
```

The request builder is `core/adapters/openai/search.py:193–201`; it uses the
actual search payload builder with a synthetic capability query, locale en,
freshness source_attribution and result cap 1. Use existing
`tests/integration/search/test_search_capability_probe.py:39–112` local response
shape/client as the synthetic transport seam only: a completed web_search_call,
sources, output text with citations and observed usage. No live SDK/network is
needed for a local producer test. Preserve real response validation and actual
execution/accounting underneath the synthetic response.

The missing `SearchCapabilityProbeExecutionPort.execute` signature is explicit
(`:121–134`): provider, model, project commitment, exact request bytes, invoke,
observe -> GatewayResult. The only inspected implementation is test
`_ProbeExecution` (`test_search_capability_probe:114–139`), which invokes and
observes but returns a fixed `UUID(int=99)`. Probe run (`:429–442`) checks an
exact GatewayResult/dict/nonzero receipt ID; it does NOT reopen a ledger to
prove that receipt settled. Therefore this double can drive attestation/registry
validation tests, but cannot establish genuine settlement or production probe
provenance. Manually signing a record or substituting an arbitrary UUID is not
an alternative producer.

Minimum implementation: a concrete probe execution adapter/composition path
that owns admission, exact request/project binding, reservation/authorization,
call attempt, observation and real receipt/settlement, returning that actual
GatewayResult. Existing SearchProviderExecutionAuthority.execute takes a
previously authorized/consumed Search request, not this protocol's argument
shape. Adapting it needs genuine pre-admission, not an invented unchecked grant.
The owned probe admission/lifecycle and who authorizes commissioning require
the applicable design decision; once established, reuse its real producer
chain. Do not introduce unowned reserve/persist compatibility calls.

Also bridge current review correctly: probe's `require_current` is synchronous
(`:314–324`). `_AsyncSqlcipherProviderReviewsForSearchPolicy` cannot be passed
directly. Production registry uses `_ProbeBoundSearchAdapterProviderReviews`
(`container:2003–2031`), a synchronous snapshot bound to an already-attested
probe, while durable review revalidation remains on policy/immediate-I/O paths.
That snapshot cannot bootstrap the probe that creates it. A legitimate
SQL-backed current review preflight/snapshot source before the probe (or a
scoped async interface adaptation) remains necessary, with actual runtime
identity/version/expiry checks; do not replace it by SimpleNamespace truth.

Registry registration (`:618–714`) revalidates record, HMAC, current window,
runtime project, review/citation versions and adapter shape; get (`:715–793`)
rechecks freshness/versions. Production composition accepts an optional already
made probe, not a concrete probe executor. Factory `build_for` calls
`registry.get(planned.route.provider)` before first-pass entry
(`workflow:812–850`), so the unregistered factory cannot bootstrap its own
capability proof. Preserve this fail-closed ordering.

## 5. Real reasoning/redaction and native DTO boundaries

Actual reasoning redaction producer exists: `ExactBodySearchReasoningRedactionReceipts`
(`workflow:682–753`) takes real `RedactionReceiptRepository(F,clock)`, the same
commitment root/key, policy version and HOUSEHOLD sensitivity. It checks exact
SearchReasoningInput, canonical wire bytes and cloud_reasoning output HMAC,
generates a fresh ID, and calls repository.record with a body-bound receipt.
Repository `services/providers/redaction_repository.py:38–128` writes a real
row and immediate-I/O binding checks require its purpose/commitment/sensitivity.
This is an actual no-removal receipt for an already minimized body; it does not
prove arbitrary raw content was redacted.

Retain production composition `container:3192–3199`. AttemptBackedSearchReasoner
builds the exact canonical payload/body, records that receipt, and passes its
ID as the context-factory override before actual attempt execution. The
authority's observed `redaction_receipt_id=privacy_receipt_id`
(`container:2169`) is a placeholder fallback, NOT redaction authority. Never
seed a fake redaction row under that privacy ID or omit the real producer and
call the resulting path equivalent. If testing unoverridden context creation,
it must fail at real binding validation, not gain authority from the placeholder.

Factory recipe must use exact AttemptRunner with the shared real route
authorizer, guard, coordinator, clock and operations, and real provider gateway
(`container:3175–3191`; `providers/attempts.py:170–196`). Use actual
`build_openai_search_reasoning_wire_request` and the production reasoner-builder
closure with synthetic external response only. SearchReasoningAttemptExecutionAuthority
(`search/reasoning_execution.py:167–287`) binds provider body, actual privacy,
cloud consent and redaction receipts, then calls the runner/gateway. A reasoner
stub returning SearchAnswer bypasses this proof.

All native callbacks must return detached accepted data, never transaction,
cursor, lazy result, coroutine, service, or arbitrary Pydantic/domain object.
`adapters/sqlcipher/repository_facade.py:130–170,1373–1494` permits exact atomic
types, recursively inspected built-in containers, exact registered contracts,
exported contract enum singletons and checked frozen/owned records. It does
not generally permit every StrEnum. `container:147` imports ProfileClass from
`core/domain/profile.py:12–17`, not `tuntun_contracts.__all__`.
`_subject_authority.require_subject` currently returns that domain enum
(`container:2198–2221`): return its primitive value plus integer and reconstruct
after run_sync. This is a concrete minimal mechanical fix, not a reason to
weaken result inspection. Preserve the root's provider-review canonical-bytes
fix for the same class of boundary constraint.

## 6. What B2+C can honestly prove now

* Real session admission/lease and missing/stale/wrong-turn rejection can be
  tested directly with genuine manager/coordinator/native privacy objects.
* Real production authority with guest identity can prove fail-closed behavior;
  real SQL profile/generation and consent consumers can be tested with an
  explicitly labeled bounded identity double, but that is NOT current identity
  provenance. Mechanical native-result repair is required for its adult branch.
* Exact factory wiring, redaction producer, canonical body, real second-pass
  attempt/gateway/accounting and receipt ownership can be tested with a bounded
  planned authority and explicitly isolated registry setup. This establishes
  those components' actual producers, not missing identity/probe authorization.
* Genuine registry no-probe rejection needs no fake positive prerequisite.
  Probe/registry positive shape/HMAC/version/expiry tests using the existing
  execution double remain bounded validation tests, not settled-probe proof.
* Existing real WEB_SEARCH SQL subject/consent/review/authorizer/dispatch recipe
  plus B2+C owner/fence/receipt paths can establish all their exercised outcome
  branches. No-results, blocked sources, success and cancellation need their
  own real status/receipt/finance assertions. Label any remaining bounded
  `_Authority`/`_Dispatch`/reasoner seams individually; do not count the suite as
  full production factory/authority end-to-end readiness.

No contract weakening or no-op prerequisite is needed. Close the mechanical
DTO seam in normal implementation. Schedule actual verified identity production
and owned settled-probe admission/execution/composition with their governing
policy choices; until then retain precise bounded test claims and fail-closed
production admission. Full Phase 1 completion requires those gaps closed.

## 7. Observed SHA-256 versions

Hashes were read after focused inspection; no runtime verification was run.
Concurrent writer ownership means these are observed versions, not a freeze.

| Source | SHA-256 |
| --- | --- |
| core/bootstrap/container.py | c7ffb877de10fa74ce621df8954db945fbb445f995dd48166c893bb775fbb4fe |
| core/services/search/workflow.py | 0d79345e1ee39f770d35645d8136559e46f8ccb8abf60aeaee665799b21438de |
| core/services/search/two_pass.py | 74e083ff1863d2066e70f872dbe201bdd81e00bf2538ac3d6587aeb220375a04 |
| core/services/sessions/manager.py | 948947986f587554d976ecf250d420eefb868cf59962375586a3244fb57d088d |
| core/services/sessions/turn_coordinator.py | 977cae8403194e49e468a768d26f6350679a02a206b483216e89318be18bd04f |
| core/services/providers/search_capability_probe.py | 2e37dad67af98569824ca1be9cdb74d5ad745f8e8c070a1e185114da74f3957b |
| core/bootstrap/installed_live_cloud_production.py | 4728c122079186ab0b44ca1b29b899541206c4c123786f150d9f4ca1f79b99f4 |
| core/services/personalized_turn_context.py | 3e10a824fd105e0cfcc06e13baf45b037550144d60b5c24c3a864ed81115ce30 |
| packages/contracts/src/tuntun_contracts/identity.py | c64533613a97f1ff511aaf24f18259893d3e0de7a8dfcb570b94b9e30cfe748f |
| core/adapters/sqlcipher/repository_facade.py | dee0e2a762904c6dde8947ed8708a45a2984cca4749e24f7a8d9aa30d5694c21 |
| core/services/providers/redaction_repository.py | 9eb4238a2adba93a7784592a80ba3225cd83190b1e629219fa09ee88d16a8f19 |
| core/services/search/reasoning_execution.py | efd78613cb8e9f65a94589d17cf18a75ec1717fb93b3dc4e88e265be09ea5af8 |
| tests/integration/search/test_search_capability_probe.py | fe3f3720d319cf4a6f87c94ecd2b8c7c566a20fe05105676e521b839fd3e7fa8 |
| tests/integration/search/test_search_operation_engine_handoff.py | a285563c1a68a6eed35046bbd53eec4395706cebed76ee1c8ce9827343078b62 |
| tests/integration/test_personalized_conversation_workflow.py | 83fd9edbb3efa8719eeb41190cd98b8491c939b09e969ce830f438e64278e4d6 |
