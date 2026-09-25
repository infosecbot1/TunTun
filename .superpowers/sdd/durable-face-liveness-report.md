# Durable face-liveness prerequisite implementation report

Status: DONE

This completes only the receipt-backed durable face-liveness prerequisite described
in the accepted Task 3 brief. It does not activate production face identity or mark
Task 3, Task 18, or Phase 1 complete.

## Scope and implementation

- Added `face_liveness_crypto.py` with exact root/key-ID validation,
  purpose-separated binding/step/snapshot/row commitments, unbiased deterministic
  selection of one of the six ordered distinct step pairs, canonical UUID/base64/UTC
  row validation, complete row-envelope authentication, constant-time comparisons,
  and current-key-only restart behavior.
- Added `face_liveness.py` SQLCipher adapter with owned scalar row transfer, exact
  primary-ID plus operation reads, insert and complete-old-row CAS transitions,
  metadata-only failure consumption, binding-aware reads/success, controlled reason
  allowlisting, and start/success/failure audit append on the same async UoW.
- Added the internal bootstrap factory. It validates dependencies, builds receipt,
  audit-payload, and audit-chain dependencies from the supplied key bundle, registers
  exactly `identity_challenges` on the supplied factory before first use, and performs
  no clock/model/storage I/O during construction.
- Adapted `FaceLivenessService` to the required three-argument constructor and
  repository-owned UUID/step creation. Trusted time is sampled only after each UoW
  lock is acquired; classification remains outside SQL. Authenticated binding mismatch
  closes the read UoW before metadata-only failure consumption. Final binding/snapshot,
  sequence, and half-open expiry checks consume and audit in the final UoW.
- Preserved the accepted exclusive-UoW early-denial regression while adapting the unit
  fake to the binding-aware repository interface.
- Added real temporary SQLCipher acceptance for restart/single use, every-field binding
  commitment, authenticated mismatch consumption, initial/final expiry boundaries,
  concurrent single success, reordered sequence failure, stable restart snapshot/steps,
  fresh post-lock time, start/terminal audit rollback, malformed/wrong-key/foreign-row
  denial, rotated-key denial, builder registration closure/no-I/O, schema invariants,
  no reopening, and retention exclusions.
- Updated biometric governance to describe this durable prerequisite without claiming
  activation or completion of later model, physical, template-read, handoff, or active
  context-admission work.

## TDD evidence

Baseline before production edits:

```text
.venv/bin/python -m pytest tests/unit/identity/test_face_liveness.py -q --tb=short
14 passed, 1 pre-existing LangChainPendingDeprecationWarning
```

Required real-storage RED was written first and observed before implementation:

```text
.venv/bin/python -m pytest tests/integration/storage/test_face_liveness.py -q --tb=short
ERROR during collection: ModuleNotFoundError: No module named
'tuntun_core.bootstrap.face_liveness'
```

The original brief reused the unit-test basename and therefore collided under pytest's
default import mode when combined. Root corrected the required integration filename to
`test_durable_face_liveness.py`; the file was renamed with `apply_patch`. No package
markers, pytest configuration, or import mode were changed.

First restart GREEN after the missing factory/repository stack was implemented:

```text
.venv/bin/python -m pytest tests/integration/storage/test_durable_face_liveness.py -q --tb=short
1 passed, 1 pre-existing warning
```

Final durable storage acceptance:

```text
.venv/bin/python -m pytest tests/integration/storage/test_durable_face_liveness.py -q --tb=short
17 passed, 1 pre-existing warning
```

Final exact focused/adjacent validation:

```text
.venv/bin/python -m pytest tests/unit/identity/test_face_liveness.py \
  tests/integration/storage/test_durable_face_liveness.py \
  tests/unit/identity/test_face_consensus.py \
  tests/unit/identity/test_face_enrollment.py \
  tests/security/test_face_retention.py \
  tests/security/test_face_template_crypto.py \
  tests/security/test_face_model_governance.py \
  tests/security/test_face_presentation_attacks.py \
  tests/acceptance/test_face_calibration.py -q --tb=short
93 passed, 1 pre-existing LangChainPendingDeprecationWarning
```

## Static and artifact verification

```text
.venv/bin/python -m ruff format --check <six changed Python files>
6 files already formatted

.venv/bin/python -m ruff check <six changed Python files>
All checks passed

.venv/bin/python -m mypy --strict \
  apps/core/src/tuntun_core/services/identity/face_liveness.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/face_liveness_crypto.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/face_liveness.py \
  apps/core/src/tuntun_core/bootstrap/face_liveness.py
Success: no issues found in 4 source files

.venv/bin/python -m compileall -q <six changed Python files>
exit 0

git diff --check -- <three tracked scoped files>
exit 0
```

The mypy run emitted only the repository's existing note about unused override sections.
The pytest warning is the known pre-existing LangChain pending-deprecation warning and
was neither silenced nor modified. Integration assertions confirm revision
`0015_owner_action_sessions`, no `identity_challenges` table, and use of the existing
`idempotency_receipts` table.

## Changed files

- `apps/core/src/tuntun_core/services/identity/face_liveness.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/face_liveness_crypto.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/face_liveness.py`
- `apps/core/src/tuntun_core/bootstrap/face_liveness.py`
- `tests/unit/identity/test_face_liveness.py`
- `tests/integration/storage/test_durable_face_liveness.py`
- `docs/privacy/biometric-model-governance.md`
- `.superpowers/sdd/durable-face-liveness-report.md`

No migration, container/runtime wiring, dependency, service activation, staging, or
commit was added. Unrelated dirty files were not edited.

## Self-review

- Binding scope commits canonical bytes for every `ActionBinding` field, including the
  original action idempotency key and parameter commitment; the persisted 81-character
  scope contains only the prefix and keyed digest.
- Step derivation, immutable snapshot, binding scope, row envelope, and audit payload
  use distinct versioned purposes. Row MAC covers all persisted row identifiers,
  operation, scope, key ID, state, timestamps, and derived steps.
- Reads authenticate the complete row before binding comparison; corrupt, unknown-key,
  missing, and foreign-operation rows deny without inference, transition, or audit.
- Success and failure use a CAS over the complete authenticated open row. Success also
  checks the binding, expected immutable snapshot, and `issued_at <= now < expires_at`.
- Start and terminal audit writes occur after the row mutation but before service commit
  on the same UoW; synthetic audit failure tests prove both mutations roll back.
- Public audit/store retention tests exclude observations, steps, raw binding IDs, and
  binding JSON. Audit fields contain controlled codes and the opaque challenge UUID;
  private details are represented only by the audit-payload commitment.
- The accepted early-denial sequencing test still asserts `[start commit, read no commit,
  failure commit]`, no nested UoW, binding-before-expiry priority, and no inference.

## Remaining boundaries

Production face activation remains `blocked_owner_acceptance`. Active-grant/context
admission, enrolled-template reads, current-turn handoff, real model/provider/camera
integration, and physical acceptance remain subsequent work owned outside this task.
