# Authorized enrolled-face templates implementation report

Status: accepted after independent v2 review and root final878-test verification.
See enrolled-face-templates-checkpoint.md for final scope and evidence.

## Outcome and scope

Implemented the encrypted enrolled-face template read/decrypt prerequisite only.
Production face personalization remains `blocked_owner_acceptance`; this work adds no
camera, model, matcher, capture protocol, unknown/candidate storage, observer write
port, public route, activation, plaintext persistence/export/logging/cache, Keychain,
network, dependency, migration, staging, or commit behavior.

Created:

- `apps/core/src/tuntun_core/services/identity/enrolled_face_templates.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/enrolled_face_templates.py`
- `apps/core/src/tuntun_core/bootstrap/enrolled_face_templates.py`
- `tests/integration/storage/test_enrolled_face_templates.py`

Modified within the authorized scope/amendment:

- `apps/core/src/tuntun_core/adapters/identity/face_template_crypto.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py`
- `tests/security/test_face_template_crypto.py`
- `docs/privacy/biometric-model-governance.md`

Root separately owns the focused protocol suite
`tests/unit/identity/test_enrolled_face_template_reader.py` and its report. Existing
dirty files were preserved. Revision head remains `0015_owner_action_sessions`.

## Implementation summary

- Added a frozen encrypted snapshot/entry contract, a read-only reader, exact scope
  checks, 10-second nonrenewing deadlines, and complete-set revalidation.
- Added a bounded SQLCipher projection facade named `enrolled_face_templates`. It
  uses `LIMIT 65`, deterministic template-ID ordering, scalar-tuple worker transport,
  bounded `CASE` projections for envelope blobs/text, byte-length root-key bounds,
  canonical UUID/UTC/scalar reconstruction, and no write/decrypt operation.
- Rechecks each selected subject with the injected real `ConsentService` and existing
  `profiles` facade in the same UoW, including exact receipt linkage/membership and
  current owner guardian generation for children.
- Builder validates required identity facades and callables without I/O, registers on
  the exact supplied factory, and preserves native duplicate/late registration denial.
- Added scoped synchronous codec decryption with the existing record context. It
  reconstructs the envelope before `RecordCipher`, yields only an owned `bytearray`,
  and overwrites that managed buffer on normal or exceptional context exit.
- The narrowly authorized identity read transport amendment changes only
  `profiles.get` and `consent_receipts.latest` to cross `run_sync` as owned scalar
  key/value tuples and reconstruct mappings outside the worker. This preserves SQL,
  parsing, authorization, transaction semantics, and generic retention caps while
  allowing the mandated real 64-subject read.

## TDD evidence

Initial RED, before any production edit:

```text
.venv/bin/pytest -q tests/integration/storage/test_enrolled_face_templates.py -x
ERROR collecting tests/integration/storage/test_enrolled_face_templates.py
ModuleNotFoundError: No module named 'tuntun_core.bootstrap.enrolled_face_templates'
exit 2; 1 existing LangChain warning
```

First minimal GREEN after reader/facade/builder/codec implementation:

```text
.venv/bin/pytest -q tests/integration/storage/test_enrolled_face_templates.py -x
1 passed, 1 warning in 0.94s
```

The real 64-subject case then exposed the existing mutable-dict worker transport
retention bound at `consent_receipts.latest`. After root authorized the narrow scalar
transport amendment, the same real test changed from RED to GREEN:

```text
.venv/bin/python -m pytest tests/integration/storage/test_enrolled_face_templates.py::test_enrolled_face_template_reader_denies_instead_of_truncating_at_65 -q --tb=short
before: 1 failed, 1 warning in 1.62s
after:  1 passed, 1 warning in 0.79s
```

## Eight acceptance groups

1. **Scope/eligibility/no plaintext:** real head-migrated SQLCipher lifecycle test
   encrypts a child template with `SqlCipherFaceTemplateCodec`, approves it through
   the existing enrollment service, reads ciphertext only, decrypts in the managed
   context, observes wiping, and revalidates. Separate focused cases cover other
   household, wrong subject/model, unapproved enrollment, revoked/expired template,
   and approved-adult ceremony expiry without adult template expiry.
2. **Current consent/profile/guardian:** real HMAC consent coverage denies bad HMAC,
   revoked consent, missing current-receipt membership, inactive/revoked child,
   changed child guardian generation, and independently inactive/revoked/current-owner
   authority-generation changes while child receipt/linkage remains unchanged.
3. **Complete-set revalidation/deadlines:** focused cases deny ciphertext, profile
   version/generation, removal/revocation, child guardian, expiry, and whole-set
   addition changes. Snapshot tests prove exact 10 seconds and earlier valid consent
   and hard-template expiry clamps. Protocol tests prove half-open expiry and no
   renewal of original observation/deadline.
4. **Resource/envelope bounds:** real SQLCipher test allows exactly 64 authorized
   templates and denies 65 without truncation. Oversize ciphertext is reduced to
   bounded metadata/`NULL` by SQL and denied; exact Python envelope checks remain.
5. **Builder/registration:** focused test proves construction does not call the
   supplied clock, preserves the exact factory, requires `profiles` and
   `consent_receipts`, and denies duplicate and late registration through the factory.
6. **Clock/UoW/error behavior:** the parallel protocol suite proves trusted
   time is sampled only after lock acquisition, snapshot/revalidate use separate
   nonnested UoWs, and programming/resource/cancellation/control-flow exceptions
   propagate while documented consent denial is translated narrowly.
7. **Codec:** security tests cover exact context binding, unknown root, wrong UUID
   context, bypassed malformed/oversize envelope rejection before cipher invocation,
   empty/oversize plaintext rejection, successful wipe, and exceptional-exit wipe.
8. **Schema/API/no-write:** real integration counts subjects, receipts, enrollments,
   templates, and audit rows around reads/revalidation; counts do not change. The
   reader has no insert/update/delete/decrypt methods, and Alembic head is asserted as
   `0015_owner_action_sessions`.

## Final verification

```text
.venv/bin/pytest -q tests/integration/storage/test_enrolled_face_templates.py
27 passed, 1 warning in 12.75s

.venv/bin/pytest -q tests/security/test_face_template_crypto.py
17 passed, 1 warning in 0.25s

.venv/bin/pytest -q tests/integration/storage/test_enrolled_face_templates.py \
  tests/unit/identity/test_enrolled_face_template_reader.py \
  tests/security/test_face_template_crypto.py \
  tests/integration/identity/test_enrollment_sql.py \
  tests/unit/identity/test_face_enrollment.py \
  tests/security/test_face_retention.py \
  tests/integration/storage/test_durable_face_liveness.py
135 passed, 1 warning in 14.73s
```

Root independently verified the immutable transport amendment against existing
profile/consent/revocation/enrollment/async-transaction coverage:

```text
.venv/bin/python -m pytest tests/unit/identity/test_profiles.py \
  tests/unit/identity/test_consent.py \
  tests/integration/identity/test_consent_revocation.py \
  tests/integration/identity/test_enrollment_sql.py \
  tests/integration/storage/test_async_transactions.py -q --tb=short
301 passed, 1 warning in 21.27s
```

Static checks, all exit 0:

```text
.venv/bin/ruff check <5 changed production modules + 3 focused test files>
All checks passed!

.venv/bin/ruff format --check <same 8 Python files>
8 files already formatted

.venv/bin/mypy --strict <5 changed production modules>
Success: no issues found in 5 source files

.venv/bin/python -m compileall -q <5 changed production modules + 3 tests>
exit 0

git diff --check -- <all scoped production/test/governance paths>
exit 0
```

The single warning in pytest runs is the pre-existing
`LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py`; it was not suppressed.

## Review v1 acceptance-test remediation

Independent review v1 found no production defect and requested four explicit real
SQLCipher acceptance cases. No production file was changed for this remediation.
The integration suite now proves:

- changing the enrollment-linked receipt away from FACE leaves no current FACE
  receipt visible to the real `ConsentService`; the service raises
  `current_consent_required`, and the reader narrowly translates that denial;
- a newer, HMAC-valid FACE receipt is returned by the real `ConsentService`, but the
  reader rejects it because it is not the receipt linked to the enrolled template
  and enrollment session;
- a shorter, valid consent expiry remains usable immediately before its exact
  deadline, then rejects at the half-open deadline without renewing the original
  snapshot observation or expiry; and
- the equivalent before/exact-deadline and nonrenewal behavior holds for a shorter
  hard template expiry.

The first focused run was intentionally honest: all four tests passed immediately
against the existing implementation, as expected for a review-requested coverage
addition with no production defect.

```text
.venv/bin/pytest -q tests/integration/storage/test_enrolled_face_templates.py \
  -k 'no_current_face_consent_visible or hmac_valid_replacement_consent or original_shorter_consent_deadline or original_shorter_template_deadline' -x
....                                                                     [100%]
4 passed, 26 deselected, 1 warning in 1.76s
```

Fresh combined acceptance selection:

```text
.venv/bin/pytest -q tests/integration/storage/test_enrolled_face_templates.py \
  tests/unit/identity/test_enrolled_face_template_reader.py \
  tests/security/test_face_template_crypto.py \
  tests/integration/identity/test_enrollment_sql.py
........................................................................ [ 82%]
...............                                                          [100%]
87 passed, 1 warning in 13.02s
```

Fresh scoped static checks:

```text
.venv/bin/ruff check tests/integration/storage/test_enrolled_face_templates.py \
  tests/unit/identity/test_enrolled_face_template_reader.py \
  tests/security/test_face_template_crypto.py \
  tests/integration/identity/test_enrollment_sql.py
All checks passed!

.venv/bin/ruff format --check tests/integration/storage/test_enrolled_face_templates.py \
  tests/unit/identity/test_enrolled_face_template_reader.py \
  tests/security/test_face_template_crypto.py \
  tests/integration/identity/test_enrollment_sql.py
4 files already formatted

.venv/bin/python -m py_compile tests/integration/storage/test_enrolled_face_templates.py \
  tests/unit/identity/test_enrolled_face_template_reader.py \
  tests/security/test_face_template_crypto.py \
  tests/integration/identity/test_enrollment_sql.py
exit 0 (no output)

git diff --check -- tests/integration/storage/test_enrolled_face_templates.py \
  .superpowers/sdd/enrolled-face-templates-report.md
exit 0 (no output)

git diff --no-index --check /dev/null \
  tests/integration/storage/test_enrolled_face_templates.py
exit 1 because the intentionally untracked created test differs from `/dev/null`;
no whitespace diagnostics
```

The pytest warning remains the same pre-existing
`LangChainPendingDeprecationWarning`; it was not suppressed.

## Honest lifetime/activation boundary

The codec guarantees cleanup of the owned managed `bytearray` only. Cryptographic
code can create immutable/native temporaries, so this is not a universal memory
zeroization claim. A future matcher must keep the context wholly within bounded worker
execution. Active matching, trusted media ingress, liveness association, ephemeral
persona handoff, actual capture/presentation protocol, governed model acceptance, and
production activation remain later work.
