# Action-event Task1 — paired/initial reads and semantic service

Status: DONE, frozen for independent review/root acceptance. This is Task1 only;
coordinator, actual identity result integration, closure writer and full action-event
increment remain separate mandatory work. Sole author SQL lane has no live handle.

## Final exact five-path manifest

| Path | SHA256 |
| --- | --- |
| `apps/core/src/tuntun_core/services/actions/approval_history.py` | `d35dfa22c6aa267e9106f3a1acc9179acaec369e31f178a980bcd0b752692b7f` |
| `apps/core/src/tuntun_core/services/actions/approval_evidence_port.py` | `559b43055c89ca490847981d5d23da25688f36e5519f766f8aa3127b61f6e911` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py` | `6717ada64e6dd5f66886085158e9a856f2333909cec30b4cc7cbcbff9fb70cd4` |
| `tests/unit/actions/test_approval_history.py` | `7f9a915f3c68234eed8fb5841ba0b1a355a66e083d5166dfc001401dab48abb2` |
| `tests/integration/storage/test_owner_approval_event_storage.py` | `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7` |

Final hash/preservation/self-review chunk `b043d8`. Its exit1 is the expected
ordinary before-relative `diff -u` difference, not a failed hash command. Original
32,324-byte storage-test prefix remains exactly
`50055acc1209faff27c27d30cc3307e03d73f616c42bf6ff1ecdd7bd40e7a32c`.
No original storage test/import/helper changed. The unit fixture follows root's
reviewed assurance enum and forged-model corrections. Existing source beforecopies
remain untouched. Reports/test note are the only additional documentation writes.

## Implementation / adjudication fidelity

- Added exact `ExistingApprovalDecision` alias and mandatory synchronous/asynchronous
  pair methods to the service-owned event port and repository.
- Added only the root-adopted asynchronous `require_initial_request_in_uow` API;
  no unnecessary synchronous initial variant.
- Both async APIs perform exactly one primitive parent/request/all-event snapshot
  in the existing worker. Reconstruction/authentication happens after run_sync on
  the caller thread. Sync pair opens in the caller's synchronous transaction.
- Extracted existing event-slot opening into `_checked_events`; existing puts,
  pair and initial reads share the same request/source matching, owning commitment,
  version/kind/key/purpose/MAC, chronology and opposite-slot checks. No second
  permissive parser; low-level put/retry/first-closure semantics are unchanged.
- Canonical format0 requires no request and no event; schema-enforced detached
  event orphans were NOT fabricated. Format1 pair requires original decision,
  checking any opposite closure. Format1 initial requires both event slots absent.
  Reads do not write, repair, sign or delete stored evidence.
- Existing generic request read methods remain unchanged and tolerate legitimate
  retained events for staging retries. Added real tests explicitly preserve that.
- Semantic preflight AND record call the initial-state API; strict scripted port
  exposes only the adopted initial/pair paths and expects `initial` vs `pair` calls.
  Replay retains the pair API with no retry grant/current-clock argument.
- No new pending-source-status restriction: an executed source before first event
  is accepted, matching record placement after mark_executed. Existing coordinator
  authority/lifecycle rules are not replaced.
- Prior I1 local-only enrollment correction remains intact. M2 source marker/scalar
  rollback oracles remain intact and now run successfully with real SQLCipher.

No executor/auth/bootstrap/schema/domain/C2/provider or installed-system changes.
Private bodies are not selected/decrypted. Read casts type the primitive SQL
values for static analysis; exact frozen constructors/openers still validate them.

## Genuine RED and focused GREEN evidence

Earlier isolated semantic provenance and I1 regression details are preserved in
`owner-approval-action-history-service-task-report.md`; no initial import/fixture
failure was relabeled behavioral RED.

Paired callable RED, after exact port + NotImplemented scaffolds only:

```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_approval_event_storage.py -q --tb=short -k original_pair_read_returns_authenticated_original_without_writes
```

`2f0cde`, session67474 → `39faa0`, exit1: **4 failed,126 deselected in3.64s**.
Every sync/async × action/memory case reached the actual new paired callable's
NotImplementedError. Existing LangGraph warning only.

Initial callable RED after reading controlling initial-state adjudication:

```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_approval_event_storage.py -q --tb=short -k initial_request_clean_format1_requires_no_event_and_never_writes
```

`8dca8b`, session84689 → `a00337`, exit1: **2 failed,130 deselected in2.22s**.
Both namespaces reached the actual new initial callable's NotImplementedError.

After shared implementation and complete new matrices:

```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_approval_event_storage.py -q --tb=short -k 'original_pair or initial_request or initial_event_state'
```

`daaa61`, session15418 → `af4b8a`, exit0: **42 passed,107 deselected in33.19s**.
Intermediate same-handle polls: `faa089`, `d301ab`, `90fa3f` (running output only).
Existing LangGraph warning retained.

## Full required covering gate

```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_approval_event_storage.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/unit/actions/test_approval_history.py tests/unit/actions/test_approval_evidence.py tests/contract/test_dependency_direction.py -q --tb=short
```

`60a416`, session79985 → **`86ac97`, exit0,481 passed,1 existing LangGraph warning
in134.62s**. Intermediate same-handle output polls were `094fff`, `c7b111`,
`d87413`, `3cb74f`, `4e7f71`, `a4149d`, `2a020a`, `8ee71e`, `5a7fb2`, `d99efa`,
`957d58`. No source/test edits occurred while this gate ran. This gate includes
all original storage semantics, request-producer compatibility, 103 semantic units,
complete evidence units and the unchanged dependency-direction detector.

One E501 discovered concurrently in a new test's SQL string was held until gate
terminal, then fixed by splitting into adjacent identical string literals. All
three production and semantic unit bytes remained unchanged. Exact changed test
was rerun on final bytes:

```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_approval_event_storage.py -q --tb=short -k initial_event_state_allows_executed_parent_before_first_decision
```

`0e7acc`, session82312 → `13a6e8`, exit0: **1 passed,148 deselected in1.30s**,
same existing warning. The full481 gate precedes only this test-only equivalent
SQL literal split; do not describe it as a fresh full run on the final test hash.

## Static gates

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py tests/unit/actions/test_approval_history.py tests/integration/storage/test_owner_approval_event_storage.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py tests/unit/actions/test_approval_history.py tests/integration/storage/test_owner_approval_event_storage.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-owner-approval-action-history-task1-mypy apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
```

- Scoped format `810484` exit0 before covering gate.
- Initial Ruff `4bbbab` exit1: one E501; corrected only after full gate terminal.
- Final Ruff `fce10e` exit0: all checks passed.
- Final format-check `97551a` exit0: five files already formatted (earlier904472
  also passed before the equivalent literal split).
- Strict `f93317`, session68937 → `60f009`, exit0: **three source files pass**.
  Existing unused LocalAuthentication config note remains. Exact production bytes
  are unchanged since strict. Previously pending port diagnostic is resolved by
  the real interface, not ignored/suppressed/cast away.

All handles terminal; no concurrent SQL run remains owned by this agent.

## Remaining evidence boundaries

Real storage tests prove authenticated source/event consistency, async worker
boundary, no read repair and actual rollback, not current mutation authority.
Semantic tests prove exact initial/pair use, binding, original grant/time and
fixed semantics, not database authentication via their strict double.
Later coordinator tests MUST prove initial failure before grant consumption and
provider calls, record same-UoW ordering and replay before retry I/O. Real enrollment
generation/association and actor closure integration are still mandatory. No
whole action-event, GET, installed runtime or Phase1 completion is claimed.
