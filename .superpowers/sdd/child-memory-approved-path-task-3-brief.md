# Task3 implementation brief — exact prepared guardian decision and real WebAuthn

Read approved-path-spec.md Task3 plus accepted-policy/global boundaries; use
child-memory-prepared-path-implementation-design.md only where it agrees with the
new spec. Read the full corrected child-memory-real-passkey-fixture-recipe.md for
the actual ceremony fixture. This is implementation, not another design audit.

Task1 supplies real SqlChildMemoryDecisionService, registry provider, canonical
child_memory_decision_parameters and exact evidence/authority types. Do not fork
them or use stale evidence field names from older design notes. Root has already
implemented and independently reviewed owner factor-floor issuance: read
child-memory-owner-assurance-report.md/task-review.md. Preserve _authority_for_prepared
and its69passing tests; your full actual child preparation must prove it receives
the genuine passkey floor, not reimplement that isolated component.

Own new api/memory_action_mapper.py; mapper dispatch/review seams in api/mutations.py,
profile_action_mapper.py as needed; bootstrap/owner_mutations.py; new locator service
and SQL adapter; used0021 locator migration plus packaging/current-head assertions;
new integration/storage/test_owner_memory_mutations.py and focused mapper/coordinator
tests. Coordinate if any Task2 composition file would overlap; do not edit its query
or export sources. All generators remain one-owner coordinated. No Git writes,
installs/downloads/listeners/browser/real hardware/provider/installed credentials.

Coordinated shared interface: Task2 owns the minimal ActionMemoryRuntime field
child_memory_consents, populated with the exact identity_services.consents in
the sole constructor. Consume it in the owner builder rather than creating a
second verifier or reaching through private proposal-service attributes. Assert
shared authority identity in the actual composition fixture. Root separately
owns tests/integration/memory/test_child_memory_end_to_end.py for the eventual
actual ceremony-to-query/revocation handoff; your fixture may be reused there.

New closed intents map opaque ApprovalHandle only, not raw proposal or child UUID
authority. Use random32byte handles with stored purpose-separated keyed digest and
real authenticated internal issuer returning the handle. Token is only a scoped
locator. Resolve exact household/proposal/version/current guardian in the consuming
UoW; current owner who is also current guardian is supported by existing owner auth.
Do not claim non-owner guardian browser login or approval-list reachability.
Locator storage must actually be used by issuer and mapper, with no raw token/body
in audit or storage; preserve existing lifecycle behavior without inventing permanent
retention for ephemeral mapping data.

Mapper creates a distinct action ID with guardian actor/context, references original
memory proposal ID and child target, prepares result ID and exact target deadline,
and commits the complete final canonical decision via Task1 helper. Source receipt
and action provenance must be real existing admin issuance. No assistant-claim
commitment shortcut or second action/grant-consumption engine.

Structured internal review contains full finally approved typed MemoryContent for
all six durable kinds, opaque handle, target child ID, operation/version/audience/
sensitivity/expiry, no internal authority IDs. display_text remains256character
heading. Wire replacement_value remains512 and preference-only. Retry regenerates
exact review from frozen action/proposal with fresh authority; no second unchecked
claim or plaintext prepared claim column. Exact-type dispatcher preserves all
profile operations and their None review. No fake route or empty reader.

Use one real owner/action/identity runtime with exact same LocalAuthenticationService,
keys, consent verifier, UoW and registry. Install existing required lifecycle provider
for the owner composition; do not relax its readiness check to make tests pass.
Use clock consistent with actual ephemeral owner passkey helpers. Seed only owner/
credential/session fixtures and explicitly isolated prerequisite consent authority;
real ConsentService must sign/persist/check the consent. Do not seed memory approval
grant, action/prepared success, or record authority in the full success path.

Actual sequence: production staged claim → authenticated issued handle → real owner
prepare/full review/passkey floor → real challenge → ephemeral P256 assertion → real
verified grant row → actual execute/consume/provider/writer → record/history/action/
audit → exact replay without duplicate effects. SQL-observed post-consumption fault
must roll back consumption and every new decision effect; earlier verified WebAuthn
challenge is an independently committed ceremony and remains verified.

Add exact-scope/factor/expiry/consent/generation/edit/retry/rollback negatives and
profile compatibility. TDD requires a runtime behavior RED, not only missing-import
failure. Run focused tests, one covering affected suite, Ruff/format/strict production
typing and local generator drift when applicable. Report task-3-report.md with exact
commands/RED/GREEN, files, concerns, and source/test freeze. Root handles independent
review and final integration. No browser/home readiness or full project completion
claim from this internal actual ceremony.
