# Search second-pass prerequisite source map

2026-09-23. SOURCE ONLY. This NEW report is the sole authored file. No changes to
the frozen six-test module/report or any existing file; no Python/import/collection,
SQL execution, statics, tests, installed state, network, Git writes or children.
The active implementation writer remains sole runtime owner. Observed versions
below are not its source freeze. `core/` abbreviates `apps/core/src/tuntun_core/`.
This map is neither an implementation release nor positive runtime proof.

## 1. Existing policy supports a generic current-subject adapter

The owner-only generic adapter is an integration mismatch with the accepted
contract, not evidence that adult cloud reasoning requires a new product policy.

- Anchor `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:253`
  expressly separates cloud STT/reasoning/TTS/search consent. Adults grant/revoke
  their own; guardians independently grant/revoke the child's three cloud purposes.
  Guest has separate session cloud disclosures; child/Guest search stays disabled.
- Anchor `:254` requires locked active/non-revoked subjects, monotonic generation,
  transactional invalidation and revoke-versus-consume ordering. It does not make
  ordinary provider use an owner-only administrative operation.
- Anchor `:261–266` makes controlled search eligible for owner/adult and preserves
  separately consented cloud functions under child/Guest no-web. Experimental search
  is a separate owner-only capability. These gates must remain independent.
- Identity execution plan
  `docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:207`
  explicitly names `ProfileService.require_current_active_in_uow`; `:211` separates
  owner/adult self search consent from K2/N1 denial; `:2296` requires every provider
  authority to capture the current subject generation and compare it on consume.

Actual generic contract `core/services/providers/route_authorization.py:202–210`
asks for household, subject and optional expected generation, not owner/guardian
authorization. `SqlRoutePrerequisites:688–715` bypasses subject lookup only for
Guest/None with no generation, otherwise requires an exact positive int and exact
expected-generation equality. Authorize calls it in the original native UoW at
`:949`; consume calls it again with the envelope generation at `:1088`. Real
consent verification, privacy, reviews, budget and active durable-session speaker
checks remain additional gates. Returning a generation alone never authenticates a
speaker or grants provider permission.

In contrast, container `:1660–1681` currently implements the port with
`_SqlCurrentOwnerGuardianRouteSubjectAuthority`, calling
`profiles.require_current_owner_guardian_generation`. That repository method
(`core/adapters/sqlcipher/identity_repositories.py:766–795`) joins
current_owner_authority and requires OWNER plus current owner generation. Its
rejection of ADULT is intentional for that owner/guardian method; reusing it as
the generic subject adapter is the mismatch. Do not weaken or rename the actual
owner/guardian repository gate used by administrative and child-consent actions.

## 2. Reusable real producer and safe subject seam

Existing `ProfileService.require_current_active_in_uow(uow, household_id,
subject_id)` at `core/services/identity/profiles.py:275–285` calls the supplied
UoW's real `profiles.get_scoped` and rejects inactive/revoked rows. It returns the
current persisted Profile, whose `authority_generation` is an exact constrained
int in `core/domain/profile.py:188–213`. SQL implementation
`identity_repositories.py:701–723` reads detached row primitives in `run_sync`,
constructs Profile outside the worker, and rejects household mismatch. Its
`get_optional_scoped` is for optional projection; it must not convert missing or
invalid route subject state into accepted Guest authority.

Safe existing-contract seam, retaining the OWNER-specific invariant: inject the actual
`task1_identity.identity_services.profiles` service into a generic route subject
adapter. In the SAME supplied route UoW, call require_current_active_in_uow,
then branch on the real profile.profile_class. For OWNER retain the existing
same-UoW `profiles.require_current_owner_guardian_generation(household_id,
subject_id, clock.now())` check. It requires the exact current owner pointer and
owner generation == subject authority generation. For ADULT/K2/N1 use the real
profile.authority_generation. Require exact positive int and compare any expected
subject generation in both branches; return only that int. The outer prerequisite
already performs the same exact-int/equality checks and sanitizes failures. No new
schema or nested read UoW is needed. Purpose consent and search restrictions stay
where the accepted policy enforces them. Guest remains `subject_id=None`, not a
persisted or invented profile. No broader class or unauthenticated profile choice
is introduced by this seam.

Why preserve that branch:
`docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:215`
explicitly forbids
current-owner authority inferred from a historical OWNER role and requires the
canonical pointer;
`docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:1505`
requires recovery replacement to change pointer and
revoke the old subject/sessions atomically. Proper recovery should therefore also
make the old profile inactive, but removing the existing pointer check would newly
accept an inconsistent still-active historical OWNER row. The bounded repair must
not silently lower that existing defense. `core/services/identity/current_owner.py:
79–133` implements pointer installation/generation monotonicity; it does not itself
perform the whole old-owner cascade. `tests/unit/identity/test_current_owner_repository.py:
104–120` expects replaced/stale-generation/stale-version/revoked owner rejection.
The generic provider contract stores subject generation, not a profile-version
snapshot; preserve its existing pointer/generation check without claiming it proves
the separate admin-principal profile-version contract. Do not use
CurrentOwnerAuthorityRepository.require_exact as the adapter: that method opens a
new UoW, breaking the existing route transaction snapshot.

Native boundary confirmation: identity repository `_FacadeFactory.bind:80–86` and
registration `:144` bind the real async SqlProfileRepository directly to the native
UoW. `get:701–710` calls run_sync with `_row_to_items` (detached built-in primitive
tuples), then constructs Profile via `_profile_from_row` AFTER awaiting the worker.
That mapper (`:259–290`) reconstructs the domain ProfileClass outside the worker.
The service can safely return that Profile to its async caller and the adapter can
return its int generation. It must not wrap the entire profile-service method in
run_sync or return Profile/ProfileClass from a new worker callback.
`repository_facade.py:157–170,1361–1410` still restricts worker results to exact
supported primitives/registered values; no allowlist broadening is needed.

Evidence quality matters:

- `tests/unit/identity/test_profiles.py:162–211` names actual service behavior for
  active ADULT and inactive/revoked rejection; `test_profile_fail_closed_tail.py:
  127–179` covers Guest projection versus active ADULT and stale rejection. These
  use synthetic identity repositories; they are contract evidence, not SQL proof.
- `tests/integration/identity/test_profile_consent_migration.py:2130–2180` exercises
  actual native profile reads/scoping and deliberately proves ADULT cannot pass the
  OWNER/guardian method. Its manually inserted owner pointer is repository-test
  setup, not current-turn identity provenance and not a recipe for positive search.
- `tests/integration/providers/test_route_authorization_once.py:103–123` calls its
  fixed-generation test object `_SqlSubjectAuthority`, but it discards the UoW.
  Its generation/fail-closed tests at `:1328–1469` establish port contracts and
  sanitization, not real subject production. Do not borrow that double as a repair.
- `tests/unit/identity/test_consent.py:30–45` rejects one adult consenting for
  another; search self-only and child-denial cases begin at `:527`. These align with
  the anchor and do not authorize reusing consumed authentication grants as identity.

Classification: extending the generic composition adapter to the existing active
profile contract for ADULT/children while preserving OWNER pointer validation is
ordinary existing-contract integration, with real SQL/scoping/
revocation/generation regression coverage required. It is not approval to edit
outside the current source scope. It does not repair the separately missing
identified-turn producer/durable speaker binding. The frozen sixth component test
documents today's earlier owner-only rejection; after an authorized repair the
writer must deliberately update that coverage to the repaired contract, rather than
preserve an accidental owner-only restriction or count the old test as a new pass.

## 3. Exact existing privacy-attempt protocol

`core/services/providers/privacy_route_attempts.py` was read in full. It already
implements the required genuine reservation-bound receipt producer:

- `PrivacyRouteAttemptMetadata:22–63` validates sanitized non-reservation fields.
  Format validity of strings/digests is not provenance.
- `PrivacyRouteAttemptPreparer.prepare:85–97` makes a draft, calls the real
  repository.record_once, requires exact PrivacyRouteReceiptV1 and full
  receipt-versus-draft equality (`:172–214`), then returns its actual receipt ID.
- `draft_for:99–169` requires exact AttemptAuthorizationContext. For cloud reasoning
  and TTS, metadata.redaction_receipt_id MUST equal the incoming template's
  privacy_receipt_id. At this preparation stage that field is the REDACTION seed,
  not the final privacy-route receipt ID and not the native privacy-generation ID.
- Fresh privacy receipt ID cannot be zero or any request/session/turn/seed/attempt/
  reservation/consent/redaction ID. Draft takes request/household/subject/session/
  turn/provider/model/purpose/category/ceilings/consent/sensitivity from the genuine
  template; attempt ID/reservation ID/deadline come from AttemptRunner's actual
  reservation context. correlation_id is request_id. It binds sanitized_input_commitment
  when present, otherwise request_commitment. Search's canonical body commitment
  already uses the latter; do not invent a second unverified commitment.
- The draft always sets store=False. Real `PrivacyRouteReceiptRepository` at
  `core/services/privacy/route_receipts.py:240–321` constructs/signs and commits
  the full canonical receipt plus active legacy index. Its validators at
  `:343–423,534–562` reopen and verify HMAC/active scope/time/full route binding.
  Constructing the repository or a shaped draft alone is not authorization.

AttemptRunner `core/services/providers/attempts.py:217–249,645–744` accepts the
`prepare_authorization` callback. It reserves real budget, tracks the exact pair,
calls that callback with fresh attempt/reservation/deadline, rejects invalid or
reused returned IDs, replaces template.privacy_receipt_id with the genuine newly
issued privacy receipt, then authorizes and verifies the route. Failure/cancellation
uses real terminalization; the callback must run inside this ownership sequence.
Do not pre-mint a receipt with guessed reservation/attempt UUIDs.

Existing production precedent is explicit, not a hypothetical API:

- `core/services/poc/production_live_attempts.py:268–352` verifies the current
  prompt bundle, builds actual sanitized wire/redaction, requires template seed
  == redaction ID, persists redaction, and attaches a real PrivacyRouteAttemptPreparer.
- `core/services/poc/live_voice_turn.py:373–381` supplies `.prepare` to runner.run.
- `core/services/poc/live_attempts.py:49–80,196–204` treats privacy IDs as dynamic
  when a preparer is installed. That binder relies on AttemptRunner's exact
  effective-template validation, plus downstream real SQL receipt validation.
- `tests/unit/providers/test_privacy_route_attempt_preparer.py:148–244` exercises
  reservation/request/redaction binding, full receipt substitution rejection and
  reserved-ID rejection using a labeled repository double. AttemptRunner tests
  `tests/integration/providers/test_attempt_runner.py:1270–1515` exercise ordering,
  invalid/reused IDs and preparation failure/cancellation with RecordingBudget.
  Neither is a replacement for required genuine SQL positive-path proof.

## 4. Search-specific missing wiring and receipt-ID distinction

`SearchReasoningAuthorityContextFactory` in workflow `:632–679` overrides only
redaction_receipt_id after the real redaction producer. It continues passing the
authority's native privacy receipt ID as context.privacy_receipt_id. The material
at `:184–200` contains no PrivacyRouteAttemptMetadata, prompt/model digest or
preparer dependency. AttemptBackedSearchReasoner `:1420–1480` binds the canonical
body, produces real redaction, makes the actual context and execution authority.

`core/services/search/reasoning_execution.py` was read in full. It currently:

1. Copies context.privacy_receipt_id to AttemptTemplate (`:213–235`).
2. Calls runner.run with no preparation callback (`:274–279`).
3. Requires returned route.privacy_receipt_id to equal that original context ID
   (`:130–164`) before gateway.send.

Passing the existing preparer alone is insufficient: its seed check would reject
the current native-privacy ID against the actual redaction ID. Merely changing the
seed would still make the current route binder reject the fresh receipt issued
after reservation. Both transitions must be integrated explicitly.

Feasible ordinary integration seam, once genuine metadata is provided: construct
the attempt template with actual context.redaction_receipt_id as preparation seed;
construct real PrivacyRouteAttemptPreparer with that same redaction ID; pass its
prepare operation through runner.run; validate send against the returned genuine
per-execution privacy receipt ID (or the established dynamic-binding contract with
the runner's exact check retained), while preserving every other context/consumption
field check. A call-local capture of the returned receipt ID can retain strict
equality; no service-held replay map or public retry is needed. Gateway still gets
the ORIGINAL actual redaction ID, not the new privacy-route receipt ID. Native
privacy admission remains separately enforced by the shared operations/authorizer
authority. Do not replace native authority with metadata strings.

## 5. Metadata provenance: available and genuinely missing

| Metadata | Real source / limitation |
| --- | --- |
| identity_mode / identity_confidence_band | Current identified producer must supply truthful admitted-turn identity classification. Search authority currently has only `identity_state`; IdentityDecision has no confidence band. Installed live snapshot is explicitly guest/anonymous. Do not reuse that snapshot for identified search or invent `verified_subject/high`. The missing accepted selection producer is still a prerequisite; how its non-biometric evidence is labeled must reflect that ceremony. |
| language_mode | Actual `SearchReasoningInput.locale` is what the second-pass payload uses. Original ProviderTurnContext.reply_mode feeds search intent's closed locale mapping; preserve actual second-pass language. |
| removed_categories | Actual ExactBodySearchReasoningRedactionReceipts records empty tuple/count zero for its already minimized canonical body. That is the exact truthful metadata for this producer, not a claim it scrubbed arbitrary raw data. |
| redaction_receipt_id | Exact real redaction producer's returned ID, carried through context override and gateway. Never native privacy ID or arbitrary nonzero ID. |
| maximum sensitivity | Actual bound SearchReasoningAuthorityMaterial/AttemptTemplate; record and gateway must agree. |
| prompt_bundle_sha256 | Genuine upstream ProviderTurnContext hash exists via ContextBuilder -> PersonaBuilder.from_directory (`persona_builder.py:218–243`), hashing the loaded conversation base/rules/versions. But search uses `_SEARCH_REASONING_SYSTEM_TEXT` in `adapters/openai/search.py:36–42,204–237`, NOT those conversation messages. The current packaged bundle does not include that search control text. Upstream hash is lineage, not evidence that it attests the actual search prompt. A named genuine search-control provenance mapping/versioned bundle is missing; extend deterministic shipped control metadata as an internal integration choice rather than invent a digest or hash private question/excerpt bytes as prompt metadata. |
| model_manifest_sha256 | Real resource loader `resources/live_cloud_bundle.py:212–238` hashes actual manifest bytes and constructor `:110–146` checks it against the named resource commitment. Installed assembly passes this digest into LiveVoicePolicySnapshot (`installed_live_cloud_production.py:845–855`). Search composition currently receives no such metadata; thread the same verified loaded resource snapshot/currentness, not a guessed constant or hash of the model name. |
| policy_version | Search composition already receives `redaction_policy_version` (`container.py:2929–2940`, default `cw02-search-redaction-v1`) and actual redaction uses it at `:3199`; search route policy separately uses `search-policy-v1`. Bind a named actual snapshot of the applicable privacy/redaction policy consistently, not an unrelated live-voice version. |
| memory_item_count/types | Canonical search second pass includes only question and normalized citation spans; truthful zero/empty follows directly from that real builder. This does not waive source minimization/citation requirements. |
| outcome/retention_actions | Existing production metadata uses `authorized` and `provider_store_false,ram_only_turn_cleanup` (`production_live_attempts.py:390–414`). It is minted before final route authorization; it is policy/preparation metadata, not proof of sent I/O or completed cleanup. Search must carry its actual retention obligations and keep real D cleanup pending/false/error truth separately. |

Existing `PrivacyRouteAttemptMetadata` and LiveVoicePolicySnapshot only validate
shape, so accepting one with `"a" * 64` is not provenance. Genuine loader sources
may be exercised later with approved local synthetic files using their real parsing/
hashing functions; this report executed none. The current one-off component input
and planned-authority fixture cannot establish production identity or prompt/
model-resource provenance merely by filling new fields.

## 6. Scope classification and next verification

Existing-contract integration: generic active-profile generation adapter with its
retained current-OWNER pointer/generation branch; private
metadata transport through material/context/factory; actual per-reservation privacy
preparer; explicit redaction-seed/new-route-ID handling; same native repositories,
runner/coordinator/operations/gateway; deterministic digest production from genuine
loaded shipped control assets. These require expanded writer source scope and
real regressions, not a new grant of user search policy. No implementation is
authorized by this mapping itself.

Still genuinely missing: accepted identified-selection ceremony/current-turn
reader and durable speaker ownership/touch/close/revocation; real capability-probe
admission/execution/settlement before registry admission; a truthful source for
identified metadata and exact search control provenance in the composition. A new
identity evidence/TTL/actor-selection policy is a major decision; choosing field
plumbing, deterministic serialization and existing producers is ordinary design.
No owner-pointer insert, consumed-grant reuse, fabricated VERIFIED, positive SQL
speaker row, no-op verifier, fake prompt digest or signed arbitrary probe UUID can
substitute. Child/Guest search stays prohibited while generic consented cloud
purposes retain their accepted separate policy.

Required follow-up proof includes scoped active OWNER/ADULT/K2/N1 generation reads,
historical OWNER pointer mismatch and current-owner generation drift,
missing/wrong-household/inactive/revoked and exact-generation negatives in the
same original route UoW, genuine consent-purpose gates, actual redaction and privacy
receipt HMAC/binding, preparation failure/cancellation releasing real unsent finance,
no provider I/O before receipt and route consume, real positive forwarded body and
settled gateway accounting, and actual post-send cancellation. Full positive search
tests remain UNFULFILLED until all independent prerequisites are genuinely reachable.

## Observed SHA-256 and freeze

| Source | SHA-256 |
| --- | --- |
| core/services/providers/privacy_route_attempts.py | 5613781ea3be68a270458dff20b0e2585fb1b3d966319aa20d8fa2b92517b96c |
| core/services/providers/attempts.py | 223a1704cdc0994f6dec382ecae17817a36274371a8f3832f788e6c20efedd6c |
| core/services/search/reasoning_execution.py | efd78613cb8e9f65a94589d17cf18a75ec1717fb93b3dc4e88e265be09ea5af8 |
| core/services/search/workflow.py | 0d79345e1ee39f770d35645d8136559e46f8ccb8abf60aeaee665799b21438de |
| core/bootstrap/container.py | 894b8c32a1cfb3f7b9e7c7395f6e4b2ff346297874cb994c0eef55491c8a9787 |
| core/services/identity/profiles.py | 0b26af23b20827b869e14854e1dde78e16735a640bd3e19d6df8ae1042923ff9 |
| core/services/identity/current_owner.py | 32c210b75b918b2470eeb2683f4b5eadc69207531991346cc9729acfc5547292 |
| core/adapters/sqlcipher/identity_repositories.py | e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251 |
| core/adapters/sqlcipher/repository_facade.py | dee0e2a762904c6dde8947ed8708a45a2984cca4749e24f7a8d9aa30d5694c21 |
| core/services/poc/production_live_attempts.py | 0e14a9ffdb2b57c471eb28c007040271e46b47882678bd4902da7a80e3748c11 |
| core/resources/live_cloud_bundle.py | 1fa4b98676b9cacb1a87d3570aad0dc6aa30da4b4b6b39ec2489955704b3c0dd |
| core/services/privacy/route_receipts.py | 5ed57b0f24dcba0ae2c96317b74ce0056c8c43b959f102f782a5140c9dfa4d5e |
| anchor spec named above | 99b76bfce30f82ce32462def71902beabe917f7f9ef4bb5db026d9fcb3672084 |
| identity execution plan named above | b7cda0a2743edb83b7c8dd7e0f73add3ba9232fe4e4ed066480703d9b6c85628 |

This report is frozen after readback/hash, supplied separately in handback. All
previously frozen files remain untouched by this preparer (the writer separately
owns transferred test edits). Stop after source-only handback.
