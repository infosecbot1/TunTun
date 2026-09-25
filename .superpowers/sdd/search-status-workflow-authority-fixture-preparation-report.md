# B2/C genuine SQL authority fixture — source-only recipe

2026-09-23. Brief SHA-256:
`5819770144d845083e7a1590607d7dba5ae8ac36a2f498ad901dff961d8790f5`.
Only this new report is written. The earlier caller report is unchanged. No
imports, collection, Python, SQL, tests, statics, Git, external activity or
children occurred. B1 retains sole runtime. This is source-backed feasibility
and an exact setup recipe, not executed proof or an implementation release.

Abbreviations: `core/` = `apps/core/src/tuntun_core/`; `container` =
`core/bootstrap/container.py`; `identity-tests/` = `tests/integration/identity/`.

## 1. Smallest usable source-backed setup

One synthetic ADULT suffices; owner creation/current_owner_authority is not a
prerequisite of self WEB_SEARCH consent. Persist that adult through the actual
`SqlProfileRepository.insert` facade. Produce its consent through the actual
`LocalAuthenticationService.start/verify` grant and
`IdentityMutationCoordinator.grant_consent`; the coordinator consumes the issued
grant and signs/inserts the receipt and current pointer in one transaction.
Do not manufacture an AuthContext or use identity_env's in-memory grant.

This is a smaller valid fixture than `ProfileService.create`: that method needs
an existing owner and prohibits ordinary owner creation (`identity/profiles.py:
174–224`). Repository fixture creation is already exercised by
`identity-tests/test_profile_consent_migration.py:2080–2148`, which inserts real
Profile models through `uow.profiles.insert`. For this recipe choose only ADULT,
real ProfileCrypto encryption, and no direct positive subject SQL.

| Actual consumer predicate | Exact producer / resulting relationship |
| --- | --- |
| `search/route_authorization.py:1356–1377`, active adult/owner, household, authority generation | `SqlProfileRepository.insert` at `adapters/sqlcipher/identity_repositories.py:665–698`; reload adult through `uow.profiles.get`. Start generation/version 1, active True, revoked_at None. |
| Same file `:1380–1442`, current self WEB_SEARCH receipt and count | `IdentityMutationCoordinator.grant_consent` at `identity/consent.py:1163–1183` calls real grant consumption, ConsentService signing `:357–409`, repository atomic receipt/pointer CAS `identity_repositories.py:549–607`. First WEB_SEARCH receipt gives counted generation 1. |
| Same file `:1444–1461`, exact SQL review version | Real review commissioning `providers/review.py:427–505`; `SqlcipherCurrentProviderReviews:666–689` reopens same database and verifies synthetic runtime identity. First review is integer 1 and route carries string `"1"`. |
| Same file `:1328–1333`, open privacy generation and policy | Actual PrivacyAuthorityStore and StaticSearchPolicyVersion; same objects at policy/authorizer/execution, captured native generation not a literal guessed number. |
| Same file `:1346–1353`, citation review | Real CitationPresentationComplianceStore populated by its exact `replace` method; existing `compliance_store(now=clock.now())` helper returns version `citation-review-v1`. |
| Same file `:1463–1490`, reservation and transport | Actual shared BudgetGuard/owned SearchBudgetService; policy creates route from returned reservation/pricing. Actual authorizer consumes once, changing not_claimed to claim_begun before execution revalidates. |

## 2. Concrete construction and ordered setup

The following is report-only recipe code, with existing public/private test
imports resolved explicitly below. `database` is the unchanged temporary
SQLCipher `_Database` fixture in
`tests/integration/search/test_search_status_budget_writes.py:78–106`;
`clock=route_clock` is its 2026-09-23 clock; `catalog` and `budget_evidence` are
from `tests/fixtures/budget.py`. Run setup before any status_graph fixture or
other consumer opens `database.factory()`.

```python
F = database.factory                       # use this SAME factory everywhere
clock = route_clock
now = clock.now()
keys = task1_test_identity_keys()
identities = RuntimeIdentities()            # existing synthetic project fixture
reviews = SqlcipherCurrentProviderReviews(identities)
guard = BudgetGuard(
    F, clock, catalog, reviews, budget_evidence,
    hard_limit=150_000_000, soft_limit=100_000_000,
)
install_task1_sqlcipher_repository_facades(F, clock, keys, guard)
privacy = PrivacyAuthorityStore(uuid4())
privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
identity = build_task1_identity_container(
    F, clock, keys, budget_guard=guard,
    search_feature_state="present", privacy_authority=privacy,
)
services = identity.identity_services
```

`install_task1_sqlcipher_repository_facades` is `container:3981–3997`; the full
identity constructor at `:4265–4383` checks that its accounting facade is bound
to this exact guard/factory and registers real revocation commit signals.
Both must precede the first `F()` call: `AsyncUnitOfWorkFactory.__call__:598–601`
seals registration, and `register_repository_facades:494–512` then rejects.
Do not call `build_test_task1_accounting_factory` on this engine: it would make a
second factory and its `build_test_budget_guard` uses a no-op review port and a
different pricing/evidence configuration (`tests/identity_support.py:172–256`).

The privacy reopen above is the existing synthetic native-state fixture recipe
(`identity-tests/test_production_container_wiring.py:503`;
`tests/integration/privacy/test_transport_reconciliation.py:183–184`). It
establishes the actual native state required by these tests; it is not evidence
of a production owner-reopen ceremony. The consent grant below independently
requires genuine locally issued/consumed test authentication proof. No real
passkey, Keychain, installed credential, device, or external service is involved.

### Subject, credential and genuine consent grant

```python
household_id, subject_id = uuid4(), uuid4()
crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
adult = Profile(
    id=subject_id, household_id=household_id,
    guardian_id=None, guardian_generation=0, profile_class=ProfileClass.ADULT,
    encrypted_display_label=crypto.seal_display_label(
        household_id, subject_id, 1, "Synthetic search adult"
    ),
    encrypted_persona_traits=None, current_consent_receipt_ids=(),
    active=True, authority_generation=1, version=1,
    next_reenrollment_reminder_at=None, created_at=now, updated_at=now,
    revoked_at=None,
)
async with F() as uow:
    await uow.run_sync(lambda tx: _insert_household(tx, household_id, now))
    await uow.profiles.insert(adult)
    await uow.commit()

auth = services.authentication              # actual LocalAuthenticationService
credential_id = await _bootstrap(auth).provision_credential(
    household_id=household_id, subject_id=subject_id,
    factor="passkey", capability="adult_self_consent",
    secret=_OWNER_PASSKEY_SECRET,            # public synthetic test constant
)
parameters = {
    "disclosure_version": "phase1-disclosure-v1",
    "expected_latest_receipt_id": None,
    "guardian_generation": None,
    "policy_version": "phase1-v1",
    "purpose": ConsentPurpose.WEB_SEARCH.value,
    "subject_id": str(subject_id),
}
binding = _binding(
    keys, household_id=household_id, actor_id=subject_id,
    action_name="consent.grant", resource_type="consent",
    resource_id=subject_id, parameters=parameters,
)
command = GrantConsent(
    subject_id=subject_id, actor_id=subject_id,
    purpose=ConsentPurpose.WEB_SEARCH, expected_latest_receipt_id=None,
    guardian_generation=None, action_binding=binding,
    policy_version="phase1-v1", disclosure_version="phase1-disclosure-v1",
)
assert consent_parameters(command) == parameters
challenge = await auth.start(AuthenticationRequest(
    subject_id=subject_id, binding=binding,
    requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
))
grant = await auth.verify(AuthenticationResponse(
    challenge_id=challenge.challenge_id,
    response=_OWNER_PASSKEY_SECRET, occurred_at=clock.now(),
))
receipt = await services.mutations.grant_consent(command, grant.grant_id)
consents = _SearchConsentRepository(uow_factory=F, consents=services.consents)
receipt_id, consent_generation = await consents.require_current(
    subject_id, ConsentPurpose.WEB_SEARCH, clock.now()
)
assert receipt_id == receipt.id and consent_generation == 1
async with F() as uow:
    persisted_adult = await uow.profiles.get(subject_id)
    await uow.rollback()
assert persisted_adult.current_consent_receipt_ids == (receipt.id,)
assert persisted_adult.authority_generation == 1
```

Existing helpers reused unchanged: `_insert_household` at
`identity-tests/test_profile_consent_migration.py:1981–1985` (only the household
container row; not subject/consent authority); `_bootstrap` and `_binding` at
`identity-tests/test_local_authentication.py:3919–3923,4166–4195`; its
`_OWNER_PASSKEY_SECRET` constant at `:43` is explicitly fixture material and works
with the adult_self_consent capability. `task1_test_identity_keys` at
`tests/identity_support.py:154–169` supplies five distinct valid local key roots.
ProfileCrypto is `adapters/sqlcipher/profile_crypto.py:14–44`.

Authentication provenance is concrete: bootstrap writes a credential tied to
the real active adult generation (`auth/local.py:929–979`); start checks the
credential and exact requested capability (`:334–406,1070–1103`); verify produces
a persisted grant (`:408–426`); coordinator consumes that grant with exact
ActionBinding in the same UoW as consent (`identity/consent.py:1169–1183`).
`consume_in_uow` rejects absent/consumed/expired/stale-subject/mismatched grants
(`auth/local.py:684–710`). Do not call `auth.consume()` first: that would spend
the grant before the coordinator. A constructed AuthContext alone proves none
of this. The actual helper test at local-auth `:103–177` demonstrates this
start/verify/consume pipeline; its direct-SQL `_seed_subject` is not reused.

ConsentService enforces self actor and current adult, commits receipt HMAC,
and atomically updates pointer. This first receipt has `actor_id=subject_id`,
`guardian_id=guardian_generation=None`, `granted=True`, `created_at=now`,
`expires_at=None`. Pointer CAS does not increment subject authority_generation
or version (`identity_repositories.py:595–607`). Counted consent generation is
per household/subject/purpose up to receipt timestamp, not subject generation
or profile version; `_SearchConsentRepository:1977–1997` computes it exactly.

### Genuine local provider-review source and shared policy inputs

```python
def commission_review(tx):
    return commission_openai_provider_review_for_owner_attended_ceremony(
        tx, identities,
        source_capture=b"synthetic reviewed policy",
        hard_limit_response=(
            b'{"object":"project.spend_limit","threshold_amount":10000,'
            b'"currency":"USD","interval":"month",'
            b'"enforcement":{"status":"enforcing"}}'
        ),
        observed_project_id=PROJECT_ID,
        expected_provider_version=1,         # first absent record uses 1, NOT 0
        expires_at=now + timedelta(days=1),
        allow_attended_commissioning=True, now=now,
    )
async with F() as uow:
    review = await uow.run_sync(commission_review)
    await uow.commit()
assert review.review_version == 1
citations = compliance_store(now=now)
policy_versions = StaticSearchPolicyVersion("search-policy-v1")
policy_reviews = _AsyncSqlcipherProviderReviewsForSearchPolicy(
    uow_factory=F, provider_reviews=reviews,
)
prerequisites = SqlSearchRouteAuthoritativePrerequisites(
    provider_reviews=reviews, citation_compliance=citations,
    privacy_authority=privacy, policy_versions=policy_versions,
)
routes = SqlSearchRouteAuthorizations()
authorizer = SearchRouteAdapterAuthorizer(
    uow_factory=F, routes=routes, prerequisites=prerequisites, clock=clock.now,
)
```

Reuse `RuntimeIdentities` and `PROJECT_ID` unchanged from
`tests/integration/storage/test_openai_speech_policy_worker_boundary.py:29–58`.
They bind the synthetic project string to its actual SHA-256 and exact
RuntimeProviderIdentity(project_service_account, admin_key_present=False).
The commissioning call is that file's `_seed:60–79` producer recipe, adapted
to this SAME async factory and clock. Do not reuse `_seed` unchanged: it opens
another synchronous UoW and hardcodes September 9/10 validity. Synthetic
`allow_attended_commissioning=True` is the same explicit test input as that
fixture, not a claim of an actual owner ceremony or real provider review.
The real producer derives source/dashboard/settings commitments, validates
runtime identity, inserts the canonical record and verifies readback.

`compliance_store` at `tests/unit/search/test_mode_policy.py:189–209` is reusable
unchanged with `now=now`; it constructs the real store and exact review record.
Do not reuse `ProviderReviews`, `ConsentRepo`, `CurrentReviews`, or an allow-all
prerequisite fake. `_AsyncSqlcipherProviderReviewsForSearchPolicy` at
`container:2032–2064` and `_SearchConsentRepository:1941–1997` are real read
adapters, not no-op ports. They use this same F and the real services above.

## 3. Exact binding into owned route, authorizer and dispatch

This setup supplies the missing authority sources to the real owned workflow.
After all registration/setup above, install status coverage with the real
repository and use the one existing graph. Its bridge epoch comes from
`privacy.state_snapshot().process_epoch`; tracker is
`PrivacyOperationTracker(privacy)`, with actual turn admission through
`capture_privacy_permit(privacy)` (`providers/privacy_admission.py:68–85`).
Do not use tracker(None)/permit=None with this native authority.

Construct the real policy with `WebModePolicy(clock=clock.now, consents=consents,
budget=SearchBudgetService(guard, status=bridge._worker_facet(),
status_repository=repository), routes=_SqlSearchRoutePersistence(uow_factory=F,
routes=routes, status=bridge._worker_facet(), status_repository=repository),
citation_compliance=citations, provider_reviews=policy_reviews,
policy_versions=policy_versions)`. Enter via the actual workflow's same-task
decide/answer as specified by the B2 caller report; do not borrow `_owner`'s
different handoff or directly persist a positive route.

| Bound value | Exact source / value for this fixture |
| --- | --- |
| household / subject / generation | `adult.household_id`, `adult.id`, reloaded authority generation 1. Profile is ADULT; identity state identified. |
| session / turn | Fresh UUIDs retained by actual SessionAdmission and actual workflow plan. Every policy/request/citation instance uses that same pair. |
| web consent | `receipt.id`, generation from `consents.require_current` (1 on clean fixture). No random consent ID. |
| privacy | `privacy.current_generation` after actual reopen; same object at authorizer and dispatch. |
| provider/model/purpose | `openai` / `gpt-5.6-sol` / `web_search` in policy, review, catalog, route, execution. |
| review / policy / citation | `str(review.review_version)` = `"1"`; `search-policy-v1`; `citation-review-v1`. Existing fake `provider-review-v1` is not valid here. |
| pricing | Actual returned reservation.pricing_version: `openai-web-search-2026-08-27` with `tests/fixtures/budget.py` catalog. Do not use `openai-web-search-test-v1` from the alternate identity-support guard. |
| usage ceiling / month | WebSearchUsageUnits one web_search_call, e.g. 2048 input and 2048 output; month `singapore_month_key(clock.now())`. Clock remains before catalog expiry 2026-09-26 and route/claim expiry. |
| wire root/key | One synthetic 32-byte root, e.g. `b"w" * 32`, key `search-wire-v1`, used by workflow and execution. Distinct identity keys stay in identity services. |

For an actual SearchRequestIntent with query `"current synthetic weather"`,
locale `"en"`, freshness `"current"`, result_cap 4, the workflow's
first_pass_wire_body_builder must call
`build_openai_search_wire_body_for_intent(OpenAISearchWireIntent(...))` with
those exact fields. Its commitment is
`commit_private(root, key_id, "provider.request.web_search", wire_body)`.
Actual WebModePolicy uses that commitment and returns a route with source_cap 8,
pass_number=pass_cap=1, issued_at=clock.now(), expires_at=issued_at+30 seconds
(`search/mode_policy.py:232–270`). Keep request.result_cap=4 <= route.source_cap.

The actual authorizer call is
`await authorizer.authorize(route_authorization_id=route.route_authorization_id,
turn_id=turn_id, query_fragment=intent.query_fragment, locale=intent.locale,
freshness_need=intent.freshness_need, result_cap=intent.result_cap,
pass_number=route.pass_number)`. It validates not_claimed prerequisites, then
consumes and commits (`search/route_authorization.py:1845–1889`). Use its returned
SanitizedSearchRequest unchanged: claim request/attempt/reservation IDs come
from the persisted route; provider-call and consumption IDs come from the actual
consume transaction; claim.expires_at equals route.expires_at.

`build_openai_search_wire_request(request)` returns payload and the same wire
bytes as the intent builder (`adapters/openai/search.py:173–190`). Route and
claim identifiers are not substituted into a different body. Execution's
`_mark_sent` recomputes the exact HMAC with route.request_commitment.key_id and
the configured root, compares the persisted route, then re-runs the real
prerequisites with claim_begun (`search/provider_execution.py:323–411`).

Construct actual `ProviderCallRepository(F, clock,
RedactionReceiptRepository(F, clock), evidence=budget_evidence)` and
`ProviderGateway(route_authorizer, guard, calls, budget_evidence, clock)`.
For this existing preclaimed-only assembly, `route_authorizer=object()` is the
unused generic-provider route leaf already used by
`tests/integration/search/test_search_execution_authority.py:193`; it must never
be dispatched via gateway.send. No search prerequisite is replaced.
`SearchProviderExecutionAuthority(uow_factory=F, routes=routes,
prerequisites=prerequisites, budget=guard, gateway=gateway,
budget_evidence=budget_evidence, clock=clock, commitment_root=root,
provider_circuit_breaker=CircuitBreaker(clock=clock,
transient_errors=(TimeoutError,), failure_threshold=2,
recovery_timeout_seconds=30.0))` can be supplied to actual OpenAISearch with
synthetic local response transport and real SearchOutputValidator.
First-pass status commit/exit/ack must precede invoking this adapter; validation
must await its genuine gateway finish/usage attestation/guard settlement. This
report neither runs the chain nor supplies fabricated success/accounting DTOs.

## 4. Remaining seams, precisely bounded

All constructors and producer calls needed for actual SQL subject/self-consent/
review and authorizer+dispatch prerequisites exist. The missing work is wiring
this recipe before first factory use into the newly authorized B2/C fixture,
then running actual gates under the runtime owner. Existing status_graph fixtures
that install coverage first cannot be decorated afterward with identity facades;
construct the combined graph at their earlier factory setup boundary.

A complete `_ProductionSearchTurnAuthorityProvider.prepare` additionally needs
real SessionManager/active context lease and current IdentityDecision from the
identity-context boundary (`container:2067–2143`). Its profile projection can use
`services.profiles`, which reads this actual encrypted Profile, but it also
requires CLOUD_REASONING consent (`:2224–2247`). Issue that second purpose using
the SAME genuine grant recipe with a NEW binding/challenge/grant, purpose
CLOUD_REASONING and expected_latest_receipt_id=None; WEB_SEARCH counted generation
stays 1. The current test `_AuthorityProvider` hardcodes different IDs/generations
and fabricated reasoning receipt IDs and is not reusable unchanged. The synthetic
current IdentityDecision/active session attachment remains a full-workflow fixture
integration seam outside this report's authorizer/dispatch setup boundary; no
fabricated consumed grant or no-op SQL prerequisite is proposed to fill it.

Production AttemptBackedSearchOrchestratorFactory also uses SearchAdapterRegistry
and its genuine capability-probe admission, whereas the bounded actual authorizer/
OpenAISearch fixture can compose the actual adapter directly. Do not call that
bounded setup full production registry/probe acceptance. C's owned receipt path
and D's durable cleanup/completion remain independent prior-report dependencies.

## 5. Source fingerprints

| Source | SHA-256 |
| --- | --- |
| core/services/search/route_authorization.py | 5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba |
| core/services/identity/consent.py | 253910309db7b3caf22471219865b04dc5bf3efc671671d3d6eedab121dcfc17 |
| core/adapters/sqlcipher/identity_repositories.py | e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251 |
| core/services/auth/local.py | 3824d724b6e515b90769018d41d580faf015903f54c5d9f88adb9f7bf10bac04 |
| container | 775f3de48b9afe8a93aecef53af5d2ea9a811b6ac9e16eefcd91342e7f35ff4a |
| core/services/providers/review.py | ffb65ab7b38beb7ddcfa2fe06cb06532bea770d7332841dc372df18e023385e6 |
| tests/identity_support.py | 25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97 |
| identity-tests/test_profile_consent_migration.py | 689392458d6989df25d503769b5c9c1188f615b99c357a32a7a2e752cfa64f98 |
| identity-tests/test_local_authentication.py | 4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9 |
| tests/integration/storage/test_openai_speech_policy_worker_boundary.py | 26550578e60b70fbbe215e3f347c319f9c339a97189c0febb706bb8488bd419f |
| tests/unit/search/test_mode_policy.py | 5e3d0e1600d7beea912cb6a1ea9f830d36e2ca044b2def3ca7c463fe866b65a4 |
| tests/fixtures/budget.py | 2c394e5fa979d07cb40a02cb077436acddacc48e406f2a4706f20953fb5b73b2 |
| tests/integration/search/test_search_status_budget_writes.py | fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85 |
