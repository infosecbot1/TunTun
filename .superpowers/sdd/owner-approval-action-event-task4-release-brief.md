# Task4 — actor revocation closes pending signed action requests

ROOT RELEASE 2026-09-22: exact EIGHT source/test paths below are released to the
named implementer in root's dispatch. Task2, shared scope and Task3 are now
ACCEPTED SOURCE/OFFLINE; all their bytes frozen. Root3final36179->946b8c and
independent rereviewcbc0bf close Task3. No root test handles live. The assigned
Task4 implementer owns the sole SQL lane until explicit terminal/freeze handoff.
Existing four beforecopies/current originals verifiedbd5a8e/8d4ddb; authored new
test f60d536a is additionally preserved in task4-authored-before.py (28cfba).
Use apply_patch for source edits and TDD; no Git writes or installs. The original
implementation brief Task4 and constraints, plus root-adjudication-v2 section4,
remain controlling. This narrows ownership and records actual source findings.

## Exact intended ownership

Existing four beforecopies are preserved and hash-verified92332f under
owner-approval-action-event-task4-before/ and its .sha256 manifest:

- apps/core/src/tuntun_core/services/auth/local.py
- apps/core/src/tuntun_core/bootstrap/container.py
- tests/unit/identity/test_subject_revocation.py
- tests/integration/storage/test_production_owner_passkeys.py

New source: apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py.
New authored test: tests/integration/storage/test_action_approval_revocation_history.py.
Report: owner-approval-action-event-task4-report.md.

Narrow seventh-path expansion: tests/integration/storage/test_owner_approval_evidence_producers.py.
ONLY add identity=identity to the existing production fixture's yielded namespace,
so the new composition test can use the already-built real handler. Beforecopy
fb09c3d7fa792d96f3c455a59974d77794017af7e4128aa901017db6ac9753b2 preserved25d89b.
Do not copy the fixture, create a second factory/builder or change its consumers.
Include this file in final static/review/hash gates and rerun its producer module.

Narrow eighth-path expansion after actual diagnostic failure8564:
tests/integration/identity/test_subject_revocation_handlers.py. Root beforecopy
5ec3292c01ea147ee7f77f03b28967cb8354a9bc1b699ae37568be0035c612eb preserved651380.
Only the existing real-container controlled-search revocation test is to use the
existing fully migrated real SQLCipher head fixture. Import head_sqlcipher_engine
from tests.integration.actions.test_external_execution with explicit fixture
re-export, replace that one test's fixture argument and engine assignment. Leave
all assertions, other tests and shared tests.identity_support unchanged.
Run that exact test first, then the full subject-revocation handlers module.
This supersedes the original seven-file static/hash gate with eight files.

Root diagnosis: the prior identity fixture applies only 0002/0003/0004/0014/0015/
0016, so actual production cascade now reaches a closure SELECT against a source
without approval_evidence_format. This is a fixture schema mismatch, not authority
to bypass history in production. Applying 0022 alone would also lack its memory
schema prerequisites; broad fixture migration would alter unrelated stage-specific
tests. Reuse the already-tested head fixture for the single current-production
composition test instead. No schema-absence fallback, selective migration copy,
no-op writer, weaker assertion, or production source change is authorized by this
expansion. If full-head setup exposes a different issue, report evidence first.

Follow-up57964 reproduced a second fixture gap: the old test supplied current/
revoked Profile values but no persisted subject; full-head SQLCipher correctly
enforces subject_revocation_outbox.subject_id -> subjects.id. Root source checked
0002 and the real SqlProfileRepository.insert path. The SAME eighth file/test may
now seed its household with existing schema-legal fixture values and persist the
already-built revoked Profile through actual uow.profiles.insert(revoked) inside
the existing cascade UoW before apply_in_uow. This models the caller's persisted
post-revocation subject and retains all FK constraints and existing assertions.
Assert PRAGMA foreign_keys=1 on this actual head fixture. Do not disable FK checks,
alter cascade/worker assertions or modify shared identity fixtures. Then rerun
the exact test and full module. No new source path is released.

Do not modify accepted evidence/domain/history/selector, Task2 executor/bootstrap,
identity provider/carrier, schema, public DTO/client/HTTP, or other tests without
exact root release. The standalone test's authored/static checkpoint is not RED.

## Source-grounded implementation

Use the accepted ActionApprovalClosurePort in services/actions/approval_history.py.
New SqlActionApprovalClosureWriter has explicit keyword-only evidence and
commitments dependencies. Use exact accepted ApprovalEvidenceRepository and
ApprovalEvidenceCommitments in production composition, with the same
keys.action_parameters root/key identifier as action-memory. No key extraction,
later runtime reference, new factory or new transaction owner.

Select only id, household_id, subject_id, subject_authority_generation from
action_proposals, with exact household/actor, pending status, evidence format1,
and generation at or below the supplied threshold. Request version is1. There
is no proposal-version column. Use a parameterized query, no private bodies or
global task scan. No arbitrary row cap was adopted by this task.

For a threshold above SQLite's maximum signed integer, omit the generation
upper-bound predicate or use an equivalent representable bound. Preserve the
existing exact positive Python-int contract; bool and non-integers are invalid,
but 2**63 and larger positive thresholds are valid. Validate inputs before SQL.

Authenticate each selected request via require_existing_request_in_tx; selected format1
cannot be treated as canonical legacy None. Verify exact selected identity,
household, actor and generation against signed request, derive its commitment,
then put ApprovalClosureEvidence with cause=subject_revoked, actor_subject_id=None
and the supplied closed_at. Preserve the accepted first-slot storage behavior,
including earlier decisions and first closures. Do not change proposal status,
current-generation admission, claim disposal or any private body.

ActionAuthoritySubjectRevocationHandler requires the closure dependency. Validate
the protocol annotation with a TYPE_CHECKING-only import: a runtime import from
auth.local to actions.approval_history would cycle through approval_evidence,
identity.runtime, auth.recovery and back to partially initialized auth.local.
Future annotations are already enabled. Do not move unrelated authorization or
commitment implementations to work around this type-only dependency.

Validate
exact UUID inputs, exact positive integer threshold and UTC datetime before any
mutation/worker call. Preserve the public reason parameter but do not sign it.
One existing uow.run_sync callback first calls _revoke_local_auth_authorities
then closes pending actor requests on that SAME tx. Neither operation commits.
Do not catch a closure failure and retain partial revocation.

Actual helper local.py:2241+ mutates installed WebAuthn credentials/challenges/
proofs, auth_credentials, authentication_challenges, authentication_grants and
admin_sessions. Preserve those operations and their existing scope/order.
container.py build_task1_identity_container constructs the independent stateless
writer before its action_authorities handler mapping. It must not depend on the
later action-memory runtime.

## Required tests and review evidence

Observe genuine callable RED before production implementation, not missing import,
constructor-keyword, invalid-fixture or schema errors. A minimal raising callable
scaffold may be used to reach the intended new adapter behavior first.

Standalone real SQL tests cover exact actor/household/generation selection,
newer/actorless/other-scope/format0 exclusions, huge threshold, malformed selected
request transaction rollback, source status remaining pending, first decision
and first closure preservation. Existing subject-revocation unit tests must prove
one worker call, exact same tx/order, input denial before mutation and propagated
closure failure.

Extend the actual passkey revocation fixture to prove real closure failure rolls
back credentials, challenges, grants, sessions and all existing proof state
together. Capture whole relevant before/after rows; merely asserting a raised
exception is insufficient. Keep factory/transaction cleanup in finally, constraints
enabled and production authorization unchanged. Retain current-generation denial
coverage and explain the exact existing test if it is reused.

Source preflight: existing fixture's authentication challenge is VERIFIED, not
OPEN. Add a schema-legal genuinely OPEN authentication challenge and active local
auth credential so those UPDATE branches have nonempty before/after witnesses.
Existing fixture supplies active WebAuthn credential, unconsumed grant, admin
session, registration/login challenges, session authority link and loopback proof.
Use the real writer, real staged format1 request, actual same factory and key
material. Corrupt selected evidence inside the owned UoW, and observe actual
revocation writes before closure failure and full restoration afterward. A strict
observer may delegate the real writer; it must not replace that failure with a
fabricated exception. Update stale authored-only test header after real execution.

Rerun ActionAuthoritySubjectRevocationHandler constructor inventory (currently
one container mapping and two direct fixtures); no optional/no-op/default closure.
Use real writer in the existing SQL fixture, explicit strict recorder in units.

After freeze: standalone SQL module, subject_revocation unit module,
production_owner_passkeys SQL module, focused production-container composition,
dependency direction, exact seven-file Ruff/format, strict new adapter + local auth
+ container (record inherited baseline diagnostics separately). The final all-four-
task gate remains separate after all source increments are accepted.

Composition evidence must cover more than the existing handler-type assertion.
Within the owned standalone SQL module, use the identity instance already built
by the real production fixture. Take its action_authorities transactional handler,
close a genuinely staged signed request, authenticate the closure with the staging
signer and preserve rollback. Source check found build_task1_identity_container
registers two commit signals, so building it twice over one factory is invalid.
Root verified056fc2/c1cc96 and authorized the seventh-path one-field fixture
exposure above. This checks actual dependency injection and action-parameter key
agreement while preserving the original single factory/builder lifecycle.

All handles must be followed to terminal on the same returned identifier. No
process discovery/kill, Git writes, installation, network, real DB/Keychain,
credential, VPN, Reachy, provider or commissioning operations.
