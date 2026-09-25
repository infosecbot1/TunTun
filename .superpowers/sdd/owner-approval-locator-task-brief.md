# Approval read-token resolver compatibility — Task4B

FULL SOURCE IMPLEMENTATION now authorized to owner_privacy_ui_implementation
for exactly the three paths below. Actual valid-token behavioral RED15331 is
terminal and root-main-read: approve/reject both fail at old legacy resolver.
Task2C is accepted; dependency repair full isolated32492 passed176 and all graph
gate handles are terminal. Task4A is accepted. This is the actual resolver half
of formal approval Task4; ordinary full Task4 gate is required afterward.

## Exact ownership

NEW tests/integration/storage/test_owner_approval_locator_compatibility.py
MODIFY apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
MODIFY apps/core/src/tuntun_core/bootstrap/owner_mutations.py ONLY the mandatory
token-cipher import/construction/injection at its existing locator construction.
No read binding/history keys or other composition changes yet; those stay Task6.

Both existing files have exact beforecopies under
.superpowers/sdd/owner-approval-read-before/; verified root9ad3a0 hashes:
6e9ae61551b2e217dd55b56e18f56560d03c79727cf249b1f6b319d9d6412a3b locator
a4ac2b8c2ae8f3334993bf2a0cf42b06673d51dd51e15d47618fd9f98b4a2ca8 owner_mutations
Do not overwrite copies. Any extra path needs exact site reported to root first.

Workdir /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
apply_patch, existingvenv/private synthetic SQLCipher only. No Git writes/install/
network/listeners/credentials/realDB/native/Keychain/VPN/Reachy/provider operations.
No private body GET, new decision authority, legacy backfill or retention change.
Accepted token/pure/schema/display files stay frozen.

## Root sequencing clarification

The original Task4 deferred all owner_mutations wiring to Task6, but a mandatory
new constructor argument would break its existing real sole caller and the
specified owner-memory integration gate in between. Move ONLY the already-planned
locator cipher injection forward to this slice. This is an internal sequencing
change, not a new runtime path or optional compatibility fallback. Root inspected
the actual sole constructor at owner_mutations.py:156 and key bundle already
available to that same function. Task6 will later add its own reader history keys.

## Actual implementation

SqlMemoryApprovalLocatorService gets mandatory keyword
approval_tokens: OwnerApprovalTokenCipher; no optional successful/no-op default.
Actual builder constructs this exact codec directly from
keys.action_parameters.root_key, source_key_id=keys.action_parameters.key_id,
household_id=household_id, and injects it. Do not access private commitment fields,
alter factory ownership, create a second auth service or bypass existing guards.

resolve_in_uow retains initial real _require_owner with captured now. Before
legacy _digest/DB lookup, exact str prefix appr_r1_ selects ONLY new path. Call
open_request(context,handle,now=now); require memory namespace, version1,
pending_at_issuance true and nonnull target. Call existing _load_current with
authenticated proposal key and expected_subject_id=target.target_id. Recheck
token/session expiry against fresh clock after its awaits before returning;
returned CurrentMemoryApproval.locator_expires_at is the authenticated token's
expiry, not proposal expiry. Preserve current proposal deadline/current admission.
Malformed new-prefix token never falls back to legacy digest/lookup.

Add keyword-only expected_subject_id: UUID | None = None to private _load_current.
If nonnull require exact UUID and compare metadata subject_id with its canonical
string in the existing initial pending/version/household/deadline metadata gate.
This occurs BEFORE _load_exact_scoped_profile, guardian lookup, consent or private
proposal body load. Wrong target cannot merely reject after body decryption/load.
Legacy issue/resolve leave None and preserve existing behavior.

Keep _load_current's exact current owner/child class/active guardian/CHILD_DURABLE_MEMORY
consent check, captured subject/guardian generations+receipt agreement, row vs
metadata agreement, child draft shape/full commitment and replacement-target
deadline logic. Stateless prefix authenticates location, never authorization.
History-at-issuance cannot become admissible if source is reopened. Current
terminal/expired/replaced/revoked rows cannot resolve a pending-at-issuance token.

Keep original appr_ issued DB handles, source HMAC/digest, currentscope and expiry
checks. Existing issue still owns its explicit insert/expired-cleanup path; new
resolve performs no locator/evidence write and never calls issue. Do not rewrite
legacy locator schema, add migration or remove supported old issued handles.

## Actual integration evidence

Use frozen tests/integration/storage/test_owner_memory_mutations.py's
_owner_memory_runtime only after Task2C freeze. It constructs real identity,
consent, staging, production owner builder, locator and mutations services with
private SQLCipher and synthetic keys/passkeys; never import it during Task2C edits.
New tests may reuse that frozen harness; do not copy the whole harness or stub
actual authority/storage/crypto/body admission. Ensure factories close on failure.

1. Behavioral RED before resolver extension: real stage + valid new cipher handle
   fed to actual owner.mutations.prepare rejects because legacy-only resolver
   cannot resolve it. Keep importable codec dependency accepted before RED.
2. Real new pending child token resolves and prepares both approve and reject
   through actual builder/mapper path. Keep exact proposal/review/passkey floor.
   Exercise real owner-memory positive old issued handle as regression.
3. Correctly sealed wrong target must fail before profile/guardian/body loads;
   observe actual SQL and targeted loader sentinels with positive control proving
   successful admitted path does reach those stages. Wrong household/owner/
   session/generations/key, action namespace, None target/history flag reject.
4. Current approved/rejected/expired source, replaced version, revoked consent,
   guardian change and session revocation deny despite old valid issuance.
   Current non-guardian owner/other adult never gains decision authority.
   Use real existing mutations/authority paths where available, not false
   fabricated consent/grant success. Report exact fixture mutations used.
   Root source clarification: current SQL and accepted ApprovalRequestKey both
   admit only exact version1. There is no valid version2 replacement transition
   to construct here. Cover current captured-authority loss/replacement and retain
   the separately authenticated malformed-version rejection in the codec suite;
   do not bypass schema or claim those are a real version2 source transition.
5. Trace exact locator/evidence SQL on real new-token resolution and preparation:
   no child_memory_approval_locators INSERT/UPDATE/DELETE and no issue call; legacy
   positive issuance proves observer sees a real insertion. Preparation may stage
   actual action/evidence/auth data; do not claim all preparation is read-only.
   Whole approval GET zero-write evidence remains Task6 because no reader exists.
6. Malformed appr_r1_ cannot touch legacy lookup. Actual async admission delay
   crossing token expiry fails at post-load fresh-clock check; preserve no await
   after last required token check before return. Existing owner/preparation final
   authority checks remain; do not claim global atomicity after return.
7. Constructor wiring witness uses actual keys.action_parameters material and
   household in real builder, not an injected fake resolver/cipher. Existing
   owner/Privacy/Reachy/offline source guards remain unchanged.

Focused RED/GREEN first; final ordinary gate (only on frozen shared graph):
```sh
.venv/bin/pytest tests/unit/api/test_owner_approval_tokens.py tests/integration/storage/test_owner_approval_locator_compatibility.py tests/integration/storage/test_child_memory_approval_locator_migration.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/memory/test_child_memory_end_to_end.py -q --tb=short
```
Ruff/format on exact3 owned files; strictmypy modified2 production modules with
honest baseline diagnostics. No unapproved broad suite. Report
.superpowers/sdd/owner-approval-locator-task-report.md with exact RED/GREEN/final
commands/results/warnings, real stage witnesses, before-relative manifest/hashes,
all terminal handles and self-review. Full Task4 acceptance awaits independent
review of both token and actual unchanged admission, plus root verification.
