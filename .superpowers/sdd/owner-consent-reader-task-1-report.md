# Task 1: canonical latest consent assessment

Status: DONE; owned production/test files frozen for independent review. No commits.

## Scope and interfaces

Changed only `apps/core/src/tuntun_core/services/identity/consent.py` and created
`tests/unit/identity/test_consent_latest_assessment.py`, plus this task report.
Existing current-assessment and consent tests were not edited. Existing service
methods, signing fields, current pointers, grants and revocations were preserved.

Public interfaces match the brief exactly:

```python
type ConsentLatestState = Literal[
    "granted", "revoked", "expired", "missing", "not_yet_valid", "authority_changed"
]

@dataclass(frozen=True, slots=True)
class ConsentLatestAssessment:
    state: ConsentLatestState
    latest_receipt: ConsentReceipt | None
    observed_at: datetime
    next_change_at: datetime | None

def applicable_consent_purposes(profile_class: ProfileClass) -> tuple[ConsentPurpose, ...]: ...

# ConsentService method
async def assess_latest_in_uow(
    self, uow: IdentityUnitOfWork, subject_id: UUID,
    purpose: ConsentPurpose, now: datetime,
) -> ConsentLatestAssessment: ...
```

The method authenticates the latest receipt using the existing signer/authority
path regardless of decision or time state. Only the exact existing guardian
mismatch denial becomes `authority_changed`. It retains the caller's exact
observation object and same UoW, uses no older-receipt fallback, and opens no UoW
itself. Applicability returns the exact ordered seven adult/eight child purposes.
New validation is isolated from legacy admission behavior; it checks exact
profile/receipt/UUID/enum types, reconstructed strict fields, UTC metadata, safe
guardian generations, active subject, applicability and granted intervals.
The result constructor checks state/receipt/time/boundary coherence without
claiming independently to authenticate HMAC or current guardian authority.

## TDD evidence

Read the scoped brief first, full normative design, plan Global Constraints,
TDD skill and its testing anti-patterns reference. Used real existing in-memory
identity fixtures and real fixture signer. Repository method substitution is
limited to malformed trusted values that normal fixture installation cannot
produce; no production signer or assessment behavior is mocked.

Original RED command:

```sh
.venv/bin/pytest tests/unit/identity/test_consent_latest_assessment.py -q --tb=short
```

Exit 1, `1 failed, 1 warning in 0.76s`. Intended failure:
`AttributeError: 'ConsentService' object has no attribute 'assess_latest_in_uow'`.
The identity fixture and actual UoW had initialized successfully.

Expanded RED used the same command after adding the state/type/constructor matrix
and before any production implementation. Exit 1,
`93 failed, 1 warning in 4.70s`, missing service method, purpose function or result
type. Long captured failure output was tool-truncated, but failure summary and
representative absent-interface failures were read.

GREEN, same focused command after implementation: exit 0,
`93 passed, 1 warning in 4.05s`.

Coverage includes all six states; exact creation/expiry boundaries; unbounded
grant; latest future/revoked decisions after older grant; signed guardian ID and
generation changes; guardian precedence over revocation/expiry/future; invalid
HMAC for each noncurrent state; receipt scope; adult self-authority; exact UUID,
enum, receipt/profile and datetime types; bypass-constructed/extra/missing fields;
unsafe guardian generation/UTC values; inactive/revoked subjects; invalid granted
intervals; immutable coherent result and unchanged observation instant.

## Covering and static evidence

Covering command (run once after focused GREEN and final formatting):

```sh
.venv/bin/pytest tests/unit/identity/test_consent_latest_assessment.py tests/unit/identity/test_consent_current_assessment.py tests/unit/identity/test_consent.py -q --tb=short
```

Exit 0: `202 passed, 1 warning in 1.49s`.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/identity/consent.py tests/unit/identity/test_consent_latest_assessment.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/identity/consent.py tests/unit/identity/test_consent_latest_assessment.py
```

Final exit 0: `All checks passed!`; `2 files already formatted`.
Initial lint identified two `UP017` datetime UTC aliases; corrected using
`datetime.UTC`. A subsequent format-only check identified the shortened alias
line needed collapsing; existing Ruff formatter applied it, then final checks
passed. No lint suppressions added.

```sh
.venv/bin/mypy --strict --config-file pyproject.toml apps/core/src/tuntun_core/services/identity/consent.py
```

Exit 0: `Success: no issues found in 1 source file`.
Retained note: unused configured sections for `LocalAuthentication`, `Quartz`,
`Security` in this scoped invocation.

All pytest runs retained the pre-existing `LangChainPendingDeprecationWarning`
from `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
about a future default change for `allowed_objects`; it was not suppressed.

## Frozen owned SHA-256

Command: `shasum -a 256 apps/core/src/tuntun_core/services/identity/consent.py tests/unit/identity/test_consent_latest_assessment.py`.

- `consent.py`: `253910309db7b3caf22471219865b04dc5bf3efc671671d3d6eedab121dcfc17`
- `test_consent_latest_assessment.py`: `5b8ce7f6d92211ffa95c787759ad39e4d05bffebec6e3870014ba6160ded2453`

## Limits and handles

Evidence is scoped offline unit/static evidence. SQL reader, route, runtime,
generated contracts and frontend integration belong to other tasks; no full
Phase 1 or real environment acceptance is claimed. Root retains the 290-path
dirty baseline and packages baseline-aware preservation evidence. No Git writes,
installs/downloads, network, real DB, Keychain, provider, hardware, VPN, listener
or browser operations were used.

All temporary execution sessions completed: 86837 (original RED), 82857
(expanded RED), 72313 (focused GREEN). No live terminal, browser, listener or
other process handle remains from this task.
