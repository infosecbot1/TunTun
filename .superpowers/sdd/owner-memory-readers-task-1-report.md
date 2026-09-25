# Owner memory readers Task 1 report

Status: v2 fixes complete and source frozen; independent re-review pending.

## Implementation

The existing ConsentService now owns `ConsentCurrentAssessment` and
`assess_current_in_uow`. Current assessment contains the exact authentic receipt
and expiry (or null for unbounded). Missing, revoked, expired, or fixed guardian
mismatch gives the documented denial without a speculative time transition.
Otherwise-eligible future latest receipts supply their creation boundary; no
older receipt fallback occurs. Assessment authenticates even negative temporal
facts. Shared subject/purpose and receipt/guardian helpers preserve the legacy
require-current ordering: temporal denial precedes receipt authentication there.

The existing canonical projector now supports `owner_browser`, tri-state
visibility, typed consent summaries, current owner generation, and next-change
bounds. The existing Boolean and receipt-ID attributes are derived properties.
Owner-browser requires actual current owner authority plus current active target.
Adult private-self/shared/policy and eligible child ordinary/policy bodies follow
the specified matrix. Missing legacy child proof and known fixed/consent denials
are opaque; child working and inactive/cross-household/hidden rows are none.
Historical child evidence cannot become adult authorization. Signed metadata,
child-safe evidence, receipt, and final-claim failures still raise.

Only owner-browser ignores retained record expiry. Recall/profile-export/single-
export metadata and body SQL retain expiry exclusion. Exact body reads still
reload metadata, reauthorize, select the full exact row, parse complete content,
and verify the signed final claim. Constructed invalid metadata, context,
assessment and authorization snapshots fail before body SQL. No body authorization
is treated as a bearer capability.

Temporal bounds include future metadata creation/update even on NONE decisions
and authenticated consent transitions on currently blocked records. Fixed missing
or stale authority does not call consent just to speculate about time. The owner
path requires the typed assessment interface and has no catch/fallback for a
legacy denial or source error.

## Files

Changed:

- `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py`
- `apps/core/src/tuntun_core/services/identity/consent.py`
- `tests/integration/memory/test_child_memory_projection.py`
- New `tests/unit/identity/test_consent_current_assessment.py`
- New `tests/integration/memory/test_owner_memory_projection.py`
- This report.

`tests/unit/identity/test_consent.py` was read and verified but not edited. Its
pre-existing dirty changes were preserved. No other paths were edited; no Git
writes, installations, network calls, listeners, credentials, or live systems.
All integration execution uses the existing private synthetic SQLCipher harness.

## TDD evidence

1. `.venv/bin/pytest tests/unit/identity/test_consent_current_assessment.py -q`
   before consent implementation: **8 failed, 1 warning in 0.57s**. Each failure
   was `AttributeError: 'ConsentService' object has no attribute
   'assess_current_in_uow'`, with working fixtures and real signed receipt values.
   After implementation, the same new tests plus existing `test_consent.py`:
   **99 passed, 1 warning in 0.70s**.
2. `.venv/bin/pytest tests/integration/memory/test_owner_memory_projection.py -q`
   before projector implementation: **30 failed, 1 warning in 17.92s**. Each
   failed on `ValueError: memory projection purpose invalid`, confirming missing
   owner-browser behavior while real six-kind writer fixtures worked.
   First projector GREEN with existing `test_child_memory_projection.py`:
   **134 passed, 1 warning in 102.84s**.
3. New structural invariant assertions under
   `.venv/bin/pytest tests/integration/memory/test_owner_memory_projection.py -q
   -k structurally --maxfail=1`: **1 failed, 42 deselected** (missing exact current
   receipt time-bound guard). Added future/exact-scope/generation constraints.
   Expanded consent+owner run afterwards: **62 passed, 1 warning in 31.79s**.
4. `.venv/bin/pytest tests/unit/identity/test_consent_current_assessment.py -q
   -k exclusive`: **1 failed, 17 deselected** on a purported current receipt with
   expiry equal to creation. The result validator now rejects that impossible
   current interval; the full covering gate includes this regression.

Additional focused synthetic tests cover authentic future-consent transition,
corrupt future HMAC, exact consent expiry equality, fixed authority denials,
non-guardian current summary versus body audience, retained expired child body,
adult seven-kind/audience behavior, actual no-content-SELECT assertions, typed
assessment absence/invalidity/errors, and constructed invalid public values.
The broad existing projection tests continue to cover receipt replacement,
guardian/subject generation changes, policy bypass denial, signed integrity and
final claim corruption, and all six durable writer-produced kinds.

## Final covering verification

Command (worktree root, existing `.venv/bin`):

```text
.venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py -q
```

Result: **314 passed, 1 warning in 119.06s (0:01:59)**, exit code 0.
The warning is the pre-existing LangChain pending deprecation described below.

Quality commands:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py
.venv/bin/mypy apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py
```

Results: **All checks passed!**; **6 files already formatted**; **Success: no
issues found in 2 source files**. Mypy retains the existing unused
`LocalAuthentication` configuration note. The only retained pytest warning in
final focused runs is the existing LangChain `allowed_objects` pending
deprecation; deliberate malformed-object tests produce no new serializer warnings.

## Frozen SHA-256

```text
ab1d07db605a163001435634d235e96d899d4354529e10405b49c42d551bdcdd  apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
eddb712bb5bc826d15e6704494762fedd10aee88761ce4ed54678875098b98fe  apps/core/src/tuntun_core/services/identity/consent.py
04a60d5258eaed68b1ea3865240e10fa4f45e41222cb01cbd83799deabfd4628  tests/unit/identity/test_consent.py
50e432e60a371960a3376faaa40c22f251028b3d3bba9044db90557bd8ace2d8  tests/unit/identity/test_consent_current_assessment.py
52da54ed83ca8515325c6feaf5947eb4873c282aea6b9fa184d263d4eb0bd074  tests/integration/memory/test_child_memory_projection.py
3649f2711749fede3f7412478529292b25bc6a14f270b582c790cca5b5cd1f23  tests/integration/memory/test_owner_memory_projection.py
```

## Self-review and limitations

- Checked the owner/adult/child matrix against the normative design, including
  actual-owner child policy after all child checks and current opaque summary for
  an owner outside the guardian-child ordinary audience.
- Confirmed metadata and exact-body expiry are purpose-specific; all existing
  candidate query expiry predicates remain intact.
- Confirmed no body SQL for opaque/none/known denial/HMAC failure and no secondary
  consent authority or private query-field consumer was introduced.
- Confirmed result invariants, UTC/exact immutable values, Boolean-as-integer
  rejection, safe version/generation bounds, full signed binding and post-await
  assessment validation.
- Production source is necessarily substantial (projector 923 lines, consent
  1072 lines); kept within the assigned existing modules rather than introducing
  an unplanned authority service or unrelated refactor.
- This task supplies canonical decisions only. It does not claim owner route
  wiring, browser/UI, historical administration, or installed/physical acceptance.

No commits created (explicit no-Git-write boundary).

## Review corrections, v2

Independent review found two Important gaps in v1. The earlier completion
statement and hashes describe that historical implementation only; v2 below
supersedes the source freeze and awaits independent re-review.

1. Active persisted profile scalars are now validated in `_profile_json` before
   either actor/target can enter owner visibility. Class must be an exact closed
   persisted owner/adult/K2/N1 value; guest is projection-only and invalid in this
   source. Active and authority generation fields are exact. Child guardian UUID
   is canonical and guardian generation is positive/safe; adults must have null
   guardian and exact zero guardian generation. This mirrors the domain profile
   invariant using already-selected scalar columns, without label/persona
   decryption or a second authority service. Legitimate adults still use the adult
   matrix; a historically child-bound record whose target has valid adult shape
   still reaches `stale_child_binding` rather than adult BODY.
2. `_validate_receipt` now requires each non-null guardian generation to be an
   exact integer in 1..2**53-1. Both direct result construction and the existing
   post-await assessment revalidation reject overflow before stale-binding
   classification. The maximum valid generation remains accepted structurally.

Added real SQL regressions for guest, unknown class, adult-with-guardian, and
adult-with-nonzero-generation targets through both ordinary shared and policy
records. They attempt authorization/body reading and require source failure with
zero content_json selections. Added receipt result overflow and a deliberately
constructed overflowing typed-verifier result, so public post-await validation is
tested rather than trusting dataclass construction alone.

RED command:

```text
.venv/bin/pytest tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_owner_memory_projection.py -q -k 'exclusive or malformed_active_target or typed_assessment'
```

Result before fixes: **11 failed, 63 deselected, 1 warning in 4.20s**. All failures
were expected `DID NOT RAISE`: direct receipt overflow, K2/N1 overflow verifier
results, and four malformed SQL shapes in each K2/N1 fixture. No fixture/import
failure occurred.

Focused GREEN command:

```text
.venv/bin/pytest tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_owner_memory_projection.py -q -k 'exclusive or malformed_active_target or typed_assessment or denial_matrix or adult_matrix'
```

Result: **15 passed, 59 deselected, 1 warning in 8.87s**. Compatibility checks
include legitimate adult visibility and historically child-bound adult blocking.

Final v2 covering command (same full seven-suite scope as v1):

```text
.venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py -q
```

Result: **322 passed, 1 warning in 283.62s (0:04:43)**, exit code 0.
Source remains frozen for independent re-review; the warning is the existing
LangChain pending deprecation. No Task 1 acceptance is claimed before root's gate.

The exact Ruff check-six, Ruff format-check-six and strict mypy-two commands in
the quality section above were rerun against v2. Results: **All checks passed!**;
**6 files already formatted**; **Success: no issues found in 2 source files**.
The existing LangChain warning and mypy unused-configuration note remain recorded.

v2 frozen SHA-256:

```text
1e4d5942828190e019a365b75e7c5c5a1506da51b16ca9382a01c3a1215218cc  apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
81e9bcd22ab1bba0b0046f9de38190d1c2794aa9a7b99e418160c7b714d9fde7  apps/core/src/tuntun_core/services/identity/consent.py
04a60d5258eaed68b1ea3865240e10fa4f45e41222cb01cbd83799deabfd4628  tests/unit/identity/test_consent.py
facc00ae92a90f12dfdd34cc7915279cc4c3f241433fc25c957984be1c6c05ea  tests/unit/identity/test_consent_current_assessment.py
52da54ed83ca8515325c6feaf5947eb4873c282aea6b9fa184d263d4eb0bd074  tests/integration/memory/test_child_memory_projection.py
0d55d637614864debc8ad1dc2a30aa729dff2a70af76c649dbc6005b313ee7b6  tests/integration/memory/test_owner_memory_projection.py
```

Fix self-review: verified the scalar shape gate occurs before `visible=True`, is
shared by target/actor/guardian scalar loads, and does not require encrypted
profile fields. Verified overflow is rejected before receipt equality can yield
an opaque stale-binding result. No changes to wire contracts, writer authority,
body fallback, consent error ordering, or another task's files. Task 4's two early
test files/report remained frozen throughout this fix work. No Git writes.
