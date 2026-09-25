# Identity local provider — pure slice report

Status: DONE for the released pure slice; frozen for independent review. This is
not actual enrollment authority, repository-generated ID, transactional rollback,
coordinator wiring or whole Task3 acceptance.

## Exact new files

- `apps/core/src/tuntun_core/services/actions/providers/identity.py`
  SHA256 `930e95a024345fe6ae6ed9e631ce78e853aa1944e6c8f877e66d4d481d50be51`
- `tests/unit/actions/test_identity_provider.py`
  SHA256 `c7a6aac431417463a50d8d97a73b15e801c9122eb52d9ab51599824287711722`
- This new report only. No existing source/test/fixture or accepted dependency
  changed; no SQL, conftest, Git, network, installed-system or real enrollment calls.

## Implementation and boundaries

`EnrollmentActionServicePort` exposes actual `request_in_uow` and `cancel_in_uow`
signatures using `IdentityUnitOfWork`, actual domain commands and `AuthContext`.
Constructor: `IdentityLocalActionProvider(enrollments, receipts)`; both mandatory.
Only `identity.enroll` and `identity.enrollment.cancel` are registered names.

Before the service call, exact proposal/draft/binding/commitment/auth types are
checked, models reconstructed strictly, exact binding verified with the existing
constant-time `ActionBindingVerifier`, and scope verified by the actual
`ActionResourceScopeBuilder`. Actor is not confused with target. Original auth
and UoW objects are passed through unchanged. No current-authority policy is
reimplemented: actual EnrollmentService retains its passkey, freshness, consent,
parameter commitment and active-UoW checks.

Create maps all actual request fields including Modality, profile version, consent
receipt and reenrollment days. Cancel maps exact target/enrollment/binding without
inventing modality. Both validate exact returned EnrollmentSession and strictly
revalidate all declared fields (including model-copy bypasses). Household, target,
and state must match; create additionally matches modality, consent and days;
cancel additionally matches exact ID. Only after valid result is the receipt
factory called, then its output is validated with ActionReceiptValidator.
Create returns the service's real returned ID; cancel returns null enrollment ID.
Production generates no UUID, opens no scope, owns no commit, and calls no
committing convenience method.

## TDD and full terminal command evidence

All commands ran from the authoritative worktree. Let:

```sh
# P = apps/core/src/tuntun_core/services/actions/providers/identity.py
# T = tests/unit/actions/test_identity_provider.py
```

Actual repeated pytest command (no abbreviation when executed):

```sh
.venv/bin/pytest --noconftest tests/unit/actions/test_identity_provider.py -q --tb=short
```

- First fixture attempt: `982129`, session94639 → `cd8764`, exit1: four fixture
  errors because synthetic Commitment was shorter than the real 44-char minimum.
  Not behavioral RED. Corrected to a base64-encoded 32-byte synthetic commitment.
- Genuine callable RED: `92cb3c`, session20933 → `06107c`, exit1: all four
  face/voice × create/cancel positives reached `execute_in_uow` and failed exactly
  its temporary `NotImplementedError` seam before implementation.
- Initial GREEN: `8337c3`, session3658 → `e9c11d`, exit0, 4 passed in1.23s.
- Supplemental matrix: `aba3c7`, session68038 → `511f17`, exit0, 51 passed in1.03s,
  eight expected malformed-model serializer warnings. These supplemental negatives
  are coverage, not separately demonstrated preimplementation REDs.
- Expanded matrix: `a9a31f`, session76755 → `d00673`, exit0, 66 passed in1.56s,
  one malformed-action serializer warning. Result reconstruction now uses actual
  declared field values; early exact action-name rejection removes the remaining
  malformed-discriminator warning without relaxing validation.
- FINAL: `d9835d`, session45392 → `c31910`, exit0, **66 passed in0.81s, no warnings**.

Initial combined static diagnostic command invoked Ruff check, format --check and
mypy sequentially (no claim the aggregate status proved each passed): `cd9ccc`,
session37163 → `2e4b0c`, exit1. Ruff found one E501; both files needed formatting;
mypy found nullable draft.modality at result matching. Added an invariant assert
after the create discriminator. Scoped format `0683d1` and later `a9e8f2` exit0.
Intermediate independent statics passed (`cb7a63`, `8c9d3b`, `561d85`).

FINAL commands, each separately executed and terminal exit0:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/actions/providers/identity.py tests/unit/actions/test_identity_provider.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/providers/identity.py tests/unit/actions/test_identity_provider.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-owner-approval-identity-provider-mypy apps/core/src/tuntun_core/services/actions/providers/identity.py
```

- Ruff `1703e7`: all checks passed.
- Format `b0bf60`: two files already formatted.
- Strict `52d123`: success, one source. Existing unused-config note lists
  LocalAuthentication/Quartz/Security; not pristine diagnostic output.
- Final hashes and complete source self-read `eded5c`, exit0.

Every yielded handle listed above was polled to terminal; none remains live.

## Coverage / self-review / remaining integration

66 cases cover both actions/modalities, distinct actor/target, exact command and
original context mapping; wrong shape/type/scope/action/binding and all ordinary
auth binding fields plus parameter commitment; bypassed result fields, subclass
and nonmodel result; create consent/modality/days, cancel exact ID/state; service
and receipt failures; receipt shape/bindings; and zero premature receipt calls.
Opaque UoW plus a strict two-method enrollment double disallows nested scopes,
commits and alternate convenience APIs. The double models call/result behavior
only; it does not pretend to prove SQL authority or generated-ID provenance.

No blocking source dependency gap discovered. The provider uses actual identity
UoW signatures; future registry/executor carrier integration is explicitly outside
this three-new-file release. Real coordinator/enrollment same-transaction proof,
actual repository-generated enrollment ID, consent/owner authority and insertion
failure rollback remain mandatory parts of the full adopted action-event task.
