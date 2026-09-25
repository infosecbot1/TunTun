# Task3C2 report — authenticated history verifier

Status: DONE. The five owned source/test paths are frozen at the hashes below.
No event producer, SQL selector, reader, HTTP route or public contract was added.

## Delivered boundary

- Extended the frozen signed decision grammar with exact nullable
  `enrollment_id`, `direct_memory_decision`, and cause-specific action/claim/
  receipt/result invariants. The evidence codec retains one canonical wire form,
  mandatory fields and real purpose-separated MAC verification.
- Added exact frozen verification keys, verified request/decision output, and the
  adopted nine-element authenticated support-selection tuple.
- Revalidates frozen dataclasses and primitive rows at every call boundary,
  authenticates every request/event envelope before using its references, and
  compares signed immutable request facts to exact retained action/memory source.
- Reconciles retained prepared, claim, receipt, grant and enrollment support;
  permits independently absent support but rejects reached contradictions,
  unrelated injection, detached enrollment associations and cross-scope rows.
- Preserves signed approval across later external failure/revocation and retained
  null open/expired workflow rows. Prepared local/external identities, provider,
  receipt, idempotency and chronology remain exact.
- Carries original signed and memory-source decision grant IDs into stage-two
  selection. An elapsed memory expiry can retain a scoped grant without creating
  a human decision or inventing an original consumed timestamp.
- Added 82 self-contained verifier cases plus focused decision-vocabulary and
  prepared-normalization coverage. Real signer/types are used throughout; there
  are no test-module imports or mocks.

## TDD evidence

Initial callable RED, after adding only the declared callable skeleton:

```text
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py::test_empty_verified_history_is_exact_and_has_no_facts -q --tb=short
1 failed in 1.68s
Failure: verify_approval_history -> NotImplementedError
Exit 1; immediate command, no session_id returned.
```

This was a behavioral RED at the real callable, not an import/constructor error.

Root spot-check corrections were also tests-first:

```text
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short -k 'null_workflow_prepared_state or local_executed_prepared or external_executed_prepared or bypassed_snapshot_requires'
5 failed, 73 deselected in 2.45s
Exit 1; immediate command, no session_id returned.
```

The failures proved that null open/expired workflow state incorrectly erased a
signed approval, local/external prepared identities were underchecked, and a
forged snapshot row container was accepted. After the narrow production fix:

```text
same command
5 passed, 73 deselected in 1.22s
Exit 0; immediate command, no session_id returned.
```

Source decision-grant selection RED/GREEN:

```text
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py::test_elapsed_memory_expiry_retains_source_grant_without_inventing_decision_time -q --tb=short
2 failed in 2.32s (grant vector was empty), exit 1.

same command after implementation
2 passed in 2.39s, exit 0.
```

## Final verification

Current-byte focused verifier:

```text
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
82 passed in 7.09s
Exit 0; immediate command, no session_id returned.
```

Current-byte final scoped gate:

```text
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
469 passed in 32.61s
Initial yielded session_id 33771; same handle polled to terminal exit 0.
```

Current-byte statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py
All checks passed; exit 0; immediate command, no session_id returned.

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py
5 files already formatted; exit 0; immediate command, no session_id returned.

.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-history-verifier-mypy apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
Success: no issues found in 2 source files; exit 0; immediate command, no session_id returned.
```

Mypy emitted only the repository's existing informational note:
`pyproject.toml: unused section(s): module = ['LocalAuthentication']`.

## Command-handle provenance correction

One intermediate combined run was initially mishandled by the author: its nested
`exec_command` yielded after 30 seconds, but the wrapper printed only
`exit=undefined` and did not save/print the nested session ID. A 30-second quiet
mailbox wait was incorrectly described as terminal evidence. It is not, and that
intermediate run is not counted as final verification.

Root recovered the exact task execution journal entry without process discovery:
CommandExecution `exec-880df7a5-4c83-414c-9de2-9c90a69fb583`, process/session
`63281`, had `item_completed` at `2026-09-21T15:20:03.232Z`, status completed,
exit code 0, `424 passed in 27.35s`. A fresh poll of that exact ID returned
`Unknown process id 63281`, confirming no live handle. Root also confirmed earlier
`92824` and later `82159`/`17837` terminal. Every later yielded command explicitly
printed and polled its session ID. At report freeze there are no live handles.

## Hashes

Preserved beforecopies:

```text
edd3add5321d08b032ba042fb040f99e9f1342b578cb1ffc15250d7b39886120  apps/core/src/tuntun_core/services/actions/approval_evidence.py
e8784726be3af45c5ae0cbd3d2b0faaf7b168334713dae96eb5087765391e01c  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
92d9fbe77720b14bad7c695a65ca4f9f6cdc7522e3e2d56ebfa32da7ee832b64  tests/unit/actions/test_approval_evidence.py
634c086bc7741b338872c1c151e31a592084af6e6fd15c8f2ee2d13ddb476877  tests/unit/api/test_owner_approval_history_snapshot.py
```

Final frozen files:

```text
7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa  apps/core/src/tuntun_core/services/actions/approval_evidence.py
3e45b2adabfc1bbe14467b31a75c591836c6b8d972909229064fafece67908b5  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
3ad6f1cbbbac718812a01bd4670dc2afa33d6c38bfe1cca44947f22f82626409  tests/unit/actions/test_approval_evidence.py
3d5cf0143532bd490099633d7a4b0d52ff746dd848d9f076ab167e0caad8757b  tests/unit/api/test_owner_approval_history_snapshot.py
d29e55f80b438963c077aa690a1f49d9319c02e082cce1a5564f9f1529ede2d9  tests/unit/api/test_owner_approval_history_verifier.py
```

The new verifier test path was absent at baseline. The domain file was separately
frozen and handed off at the same final hash `7e37c810...`; it was not edited after
that handshake.

## Self-review and concerns

- Authentication uses only the exact installed `Task1IdentityKeyMaterial` and
  actual commitment service; MAC/purpose/key/canonical payload corruption fails
  before references are used.
- Source, event and reached-support contradictions fail the entire snapshot; no
  partial verified page or healthy/empty fabrication is returned.
- Direct memory grant time may predate request creation, while all signed review,
  closure, claim, receipt and prepared chronology retains the adopted limits.
- Enrollment creation verifies signed result ID plus every retained create-grant
  association; cancellation uses the exact `identity.enrollment.cancel` target
  without equating its old creation grant to the cancellation grant.
- This pure component intentionally cannot verify actual event writers, two-stage
  SQL completeness, current owner/consent admission, pagination, DTO projection,
  endpoint installation or private-body exclusion in SQL. Those remain explicit
  later components and are not claimed here.
- No Git write, install, network, browser, listener, credential, provider, robot,
  VPN, process discovery or real database action was performed.

## Review-v1 corrective pass

The bounded correction addressed I1–I4 and M1, and added M2's missing actual
`memory.propose` intended-stage fixture pair. The pre-existing display-kind
parameterization remains described only as signed display-kind passthrough; it
does not claim to exercise the five action families' producer semantics.

Behavioral RED was established against the unchanged verifier one finding at a
time (all commands were immediate and returned no nested session ID):

```text
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short -k 'accepted_action_rejects_signed_actor or action_backed_memory_rejects'
3 failed, 82 deselected in 2.46s; exit 1 (I1; chunk 445e67).

.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short -k 'undecided_memory_rejects_invalid_transition_shape'
4 failed, 85 deselected in 3.79s; exit 1 (I2; chunk 08167a).

.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short -k 'all_signed_cancellations or every_signed_cancellation'
1 failed, 2 passed, 89 deselected in 1.69s; exit 1 (I3; chunk 7b01df). The
reversed ordering already rejected, proving the first-row-only order dependence.

.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short -k 'executed_external_source_rejects or executed_external_source_accepts'
5 failed, 1 passed, 92 deselected in 2.04s; exit 1 (I4; chunk b72f31).

.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py::test_prepared_creation_after_observation_is_rejected -q --tb=short
1 failed in 1.38s; exit 1 (M1; chunk d0f8d4).
```

Focused GREEN results were respectively `3 passed`, `6 passed`, `3 passed`,
`12 passed`, and `2 passed` (chunks 6299ca, 57a0f5, b4635d, ab1cc9,
af93dc). The completed verifier module, including the genuine elapsed-expiry,
signed early-closure, missing transition-time and exact full-draft commitment
pairs, passed `102 passed in 17.78s` (chunk f28a26).

The corrections enforce: accepted-action actor equality before selection;
pending/expired memory scalar shape and transition chronology without inventing
a human decision or grant freshness; every retained cancellation association;
executed-source/succeeded-claim bidirectional consistency while allowing absent
optional claim support and genuine revoked states on pending/expired sources;
and prepared creation no later than observation.

The first post-correction strict run found one local narrowing issue after the
behavioral suite was green. The first cleanup removed a redundant cast but left
the subsequent comparison insufficiently narrowed; mypy reported six operator
variants (chunk 1f532f). Adding an exact-type assertion resolved typing without
changing verifier behavior. Intermediate 489-test gates (sessions 3013 and
6947, both polled on the same handles to terminal exit 0) are not counted as the
final-byte gate because the typing-only cleanup followed them.

Final frozen-byte verification:

```text
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
489 passed in 10.81s; exit 0; immediate, no session ID (chunk 6834a5).

.venv/bin/ruff check [the same five owned source/test paths]
All checks passed; exit 0 (chunk 09f569).

.venv/bin/ruff format --check [the same five owned source/test paths]
5 files already formatted; exit 0 (chunk 74e088).

.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-history-verifier-mypy apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
Success: no issues found in 2 source files; exit 0 (chunk 77c89f).
```

The strict run retained only the repository informational note about the unused
`LocalAuthentication` configuration section. No live command handle remains.

Final corrective hashes:

```text
7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa  apps/core/src/tuntun_core/services/actions/approval_evidence.py
781ddfaa83642b485972b77facfde64c3ce9b8465798ac8776652223bdd875c4  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
3ad6f1cbbbac718812a01bd4670dc2afa33d6c38bfe1cca44947f22f82626409  tests/unit/actions/test_approval_evidence.py
3d5cf0143532bd490099633d7a4b0d52ff746dd848d9f076ab167e0caad8757b  tests/unit/api/test_owner_approval_history_snapshot.py
71d3302758e10e185dad9e039f7a2bc6d72ad9e8f68ee0cae398419c814cbc35  tests/unit/api/test_owner_approval_history_verifier.py
```

The shared evidence domain and both pre-existing evidence/snapshot test files
remain byte-identical to their prior accepted freeze. Only the verifier source,
new verifier test, this report and its note changed in the corrective pass.

## V2 test-witness precision correction

After v2 approval, root authorized a test-only precision correction. The expired
source-grant scope/actor test now uses a genuine elapsed transition at `EXPIRES`
and first proves the unmodified source plus grant succeeds, so each negative
reaches only the mutated grant association. The I1 parameterized selection check
now passes only stage-one action source/request/event rows to
`approval_history_support_selection`, before optional grant support is added.
The action-backed actor mismatch now has the same direct selection assertion.
No production bytes changed.

```text
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short -k 'reached_expiry_scalar_grant or accepted_action_rejects_signed_actor or action_backed_memory_rejects'
5 passed, 97 deselected in 1.41s; exit 0; immediate, no session ID (chunk 3040f0).

.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
489 passed in 12.12s; exit 0; immediate, no session ID (chunk 8a2460).

.venv/bin/ruff check tests/unit/api/test_owner_approval_history_verifier.py
All checks passed; exit 0 (chunk 6420d1).

.venv/bin/ruff format --check tests/unit/api/test_owner_approval_history_verifier.py
1 file already formatted; exit 0 (chunk a2e01b).
```

Final precision-correction hashes:

```text
7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa  apps/core/src/tuntun_core/services/actions/approval_evidence.py
781ddfaa83642b485972b77facfde64c3ce9b8465798ac8776652223bdd875c4  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
55c2741686e829de8347402d15d112de01db9d98948d8b0069cab90739f061cd  tests/unit/api/test_owner_approval_history_verifier.py
```

All commands were immediate; no live terminal handle remains. The production
history verifier and shared evidence domain retain their accepted frozen hashes.
