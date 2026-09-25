# Accepted-action history semantic service — isolated release

Status: implemented and frozen for review; unit GREEN. Strict typing has exactly
the expected pending shared-port declaration error, so this is NOT a complete
Task1 acceptance or a claim that all gates pass.

## Ownership / hashes

- `apps/core/src/tuntun_core/services/actions/approval_history.py`:
  `6af21a53855f5fe5c4cf8a3b14c56c62f57831cf94ac63b6afebfef6ef7dfb91`
- `tests/unit/actions/test_approval_history.py`:
  `30b4d9bc685336d1c15ac2c6fa0c7ba4e3e070837e9cc5fa9cc04cd72d3b8bea`
- This new report only.

Existing evidence port/repository/storage tests, executor, identity provider,
carrier, bootstrap and SQL graph were NOT changed. No SQL, conftest, full suite,
Git, network or installed-system action ran. Root's selector SQL lane was not
interfered with. Hash command terminal `5a12ff` verifies the two frozen files.

## Implemented contract

Mandatory protocol/service preflight, record and original-pair replay; closure
protocol is declared for later adapter injection, without a fake implementation.
No optional history fallback, SQL/current-auth callback, clock, nested UoW or
commit. Exact staged dataclass and nested contracts are reconstructed/revalidated;
origin/status/receipt shape, UUIDs, unrestricted positive actor generation and UTC
created/deadline coherence follow the existing persisted proposal domain.

Preflight authenticates a request through the existing port, validates it against
the staged binding and requires no original decision or write. Canonical legacy
None is the sole skip. Record independently reopens/rechecks, closes AuthContext,
requires exact original grant and consumed time in the signed request interval,
compares actor and full binding using existing constant-time ActionBindingVerifier,
and emits only approved/accepted_action/self-action evidence. Claim/receipt are
exclusive; external enrollment is null; local identity.enroll alone requires an
enrollment ID. Request commitment comes from the mandatory injected signer.

Replay calls the prescribed pair API directly, never getattr/Any/a fake subtype.
It validates exact original models, fixed semantics, actor, original request
commitment with constant-time digest comparison, signed chronology and supplied
workflow IDs/enrollment shape. It accepts no retry auth/grant/time and never writes
or replaces the original accepted decision.

Historical policy/risk are not recomputed using current rules. Scope and assurance
are compared to the exact staged metadata; all ActionBinding fields are matched.
Actual current policy, owner and consumed-grant authority remain the coordinator's
existing responsibility, not newly granted by this service.

## RED provenance and executed verification

Root established the genuine focused RED before release: session13260 → 263b29,
exit1, five failures in0.81s at exact preflight/record/replay NotImplementedError
callables. Earlier root83112 → e8873b was import/collection failure, NOT RED.
The correct isolated command uses Python's module invocation so cwd is on sys.path:

```sh
.venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_history.py -q --tb=short
```

- Initial implementation GREEN: `c735ad`, session91740 → `fcd08b`, exit0,
  **95 passed in3.92s**.
- Added six focused boundary witnesses: before/equal deadline consumption rejection,
  exact creation acceptance, format1 pair missing decision, wrong request
  commitment, and actor generation2**63 acceptance (no introduced JSON/SQLite cap).
  These supplemental tests are coverage, not separately claimed initial REDs.
- FINAL same full command: `ff09f9`, session20877 → `2b93e6`, exit0,
  **101 passed in6.94s, no warnings**.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/actions/approval_history.py tests/unit/actions/test_approval_history.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/approval_history.py tests/unit/actions/test_approval_history.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-owner-approval-action-history-service-mypy apps/core/src/tuntun_core/services/actions/approval_history.py
```

- FINAL Ruff `90a6e6`, exit0: all checks passed.
- FINAL format `e91451`, exit0: two files already formatted. Prior scoped format
  operations `35a85a` and `78e093` both terminal exit0.
- Strict `8774f0`, session93313 → `cbb4a7`, exit1: exactly one expected
  `ApprovalEventEvidencePort has no attribute require_existing_decision_in_uow`
  at source147. No other source diagnostic. Existing unused-config note mentions
  LocalAuthentication. Source has not changed since this diagnostic.

All command handles are terminal. Shared-port typing MUST be rerun after root
releases the paired read declaration and repository work; it was not suppressed.

## Review corrections and remaining gates

Fully read independent Task1 authoring review. Root's M1 additions are retained:
required-assurance mismatch and twelve outer/nested staged forgery cases across
all three methods. Full unit gate includes them. M2 source-row rollback oracle
belongs to the frozen storage module and must be addressed during its later
authorized release; no unauthorized storage edit was made here.

Actual paired-read authentication/one-worker behavior, SQL rollback, initial
coordinator zero-consume/provider ordering, external acceptance before commit,
replay integration and actual enrollment ID remain separate mandatory gates.
The strict unit storage double proves semantics and exact calls, not SQL or
current-authority success. No whole action-event/GET/Phase1 completion is claimed.

## I1 corrective revision — enrollment must be local

Read the complete independent review and adopted root correction. The previous
guard mistakenly permitted identity.enroll with claim/non-receipt/null-enrollment.
The guard now partitions explicitly: identity.enroll requires no claim, a receipt
and enrollment ID; every other action requires exactly one claim/receipt and null
enrollment. Existing exact UUID validation remains unchanged. This aligns record
and replay with the frozen verifier; no authority policy or SQL changed.

Added paired record/replay regressions before changing the source. Exact RED:

```sh
.venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_history.py -q --tb=short -k identity_enrollment_rejects_external_claim_without_enrollment
```

`56f1c3`, session90895 → `b9de82`, exit1: **2 failed,101 deselected in1.22s**;
both failed with DID NOT RAISE at the intended semantic call (not setup errors).
Then corrected only `_require_workflow` and scoped-formatted (`516d58`, exit0).

Final full command remains the exact unit command above: `943e9e`, session49807 →
`0e096a`, exit0: **103 passed in4.83s, no warnings**. Final exact two-file Ruff
command `d21d4b` exit0, format-check `0f7737` exit0 (two already formatted).
No shared-port typing suppression or port/repository/storage mutation occurred;
the previously disclosed missing-port typing gate remains pending its release.

Current frozen hashes, verified `e69985`:

- semantic source `d61adc8ca246516761b33cd782fc1e12587411b0a2a2bfe88f2b98564c41dbaa`
- unit tests `0fa1ad460ef1200aa9d9eb0558f693bb90493fc9f7df4e4a427a38ed6da040ad`

All handles terminal. Prior hashes/results above are historical. Independent I1
rereview and paired repository integration remain required before Task1 acceptance.
