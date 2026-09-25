# Bounded dependency-direction repair report

Implementation/five-path bytes frozen; independent review/root acceptance still required. Final seven-module pytest handle85361 is pending at this initial report write; no pass is claimed until terminal evidence is appended.

Update:85361 terminated with175passed/1failure (details below). Root authorized a no-code-change isolated rerun after the exact failing case passed. That rerun is32492, pending until its terminal append. Historical pending statements below describe initial report time, not current status.

## Implementation / preservation

Changed exactly the three source files and two tests authorized by the brief. Existing exact beforecopies remain unchanged. No detector relaxation, allowlist, dynamic import, injected checker, adapter relocation, new authority or private-key handling. No Git/install/network/live/actual installed database actions. All edits apply_patch; normal Ruff formatting only.

- Owner passkeys: removed its TYPE_CHECKING adapter import and changed only `require_uow_factory` input annotation to object. The actual identical-object check and `owner_privacy_factory_mismatch` error remain unchanged.
- CoreContainer: added its own exact-self/exact AsyncUnitOfWorkFactory/current retained identity check, raising the existing composition-invalid error.
- Privacy boundary: every `_require_graph` calls that actual CoreContainer class method **unbound**. Removed only its direct adapter import/exact-factory clause; opaque retained factory annotations now object. All native authority/tracker/session/coordinator/guard/provider/reconciler type and identity conditions remain; redundant core-factory identity remains too. Proof/scoping seals and `require_native_current` unchanged.

Read-only exact-before diffs a04eb4/0ea0fe/fb352e confirm only these source changes. Production freeze notified to root before final gate; no production edits since. Tests subsequently received only import-order/slots-witness lint cleanup before final gate.

## Behavioral witnesses

1. New post-issuance duck/subclass Core replacements copy all actual graph attributes and supply a no-op virtual method. Both existing scopes and already-issued budget proofs must reject them. Restore the actual Core in finally, then prove scope/proof still works.
2. Callable factory lookalike consistently replaces **all** retained references, including boundary and proof; exact concrete-factory admission still rejects it. Distinct real factory substituted separately at core, guard, provider repository or reconciler also rejects scope/proof. All successful mutations restored in finally and the privately constructed foreign factory closed.
3. Exact CoreContainer slots reject assigning an instance checker; no impossible exact-instance override was fabricated. Subclass/duck no-op methods are covered by witness1 and cannot bypass the unbound implementation.
4. Actual `_owner_service` with private real factory accepts the identical factory and rejects distinct real factory, callable lookalike and arbitrary object with unchanged error. Both test factories closed.
5. Existing actual healthy graph/proof, native scope and passkey/storage tests retained. No fake-success checker or test-module replacement.

## RED / focused GREEN

Actual unchanged detector RED:
```sh
.venv/bin/pytest --noconftest tests/contract/test_dependency_direction.py -q --tb=short
```
Session26104, initialcd6268 → terminale01f45, exit1: **1 failed,1 passed in1.85s**, four AST entries/two original service imports. Detector untouched.

Tests-first behavioral command:
```sh
.venv/bin/pytest tests/unit/privacy/test_reconciliation_boundary.py tests/integration/storage/test_production_owner_passkeys.py -q --tb=short -k 'current_graph or exact_core_slots or factory_identity_binding'
```
First session23139/cd37e2→728fc0 exit1:6failed/5passed/77deselected/1warning in5.28s. Four failures were genuine missing Core rejection (`DID NOT RAISE RuntimeError`); two were a test-fixture mistake trying to replace the provider repository's read-only public property. Corrected to its actual `_uow_factory` field and registered restoration only after a successful mutation. No production fix yet; those two failures are not counted as behavioral RED.

Repeated corrected RED session84400/829070→c6a65f exit1: **4 failed,7 passed,77 deselected,1 warning in4.13s**. Exactly scope/proof × duck/subclass replacement failed to raise. Existing exact-factory/owner identities, slots and auth witnesses already passed, honestly proving retained behavior rather than new failures.

After production fix, exact focused command:
```sh
.venv/bin/pytest tests/contract/test_dependency_direction.py tests/unit/privacy/test_reconciliation_boundary.py tests/integration/storage/test_production_owner_passkeys.py -q --tb=short -k 'dependency or current_graph or exact_core_slots or factory_identity_binding'
```
Session62379/df2359→7400a2 exit0: **13 passed,77 deselected,1 warning in7.10s**.

## Final covering gate / statics

```sh
.venv/bin/pytest tests/contract/test_dependency_direction.py tests/unit/privacy/test_reconciliation_boundary.py tests/unit/api/test_owner_privacy_read.py tests/integration/storage/test_owner_privacy_views.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/privacy/test_global_reconciliation_runtime.py tests/integration/privacy/test_global_reconciliation_sql_lifetime.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py apps/core/src/tuntun_core/bootstrap/container.py tests/unit/privacy/test_reconciliation_boundary.py tests/integration/storage/test_production_owner_passkeys.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py apps/core/src/tuntun_core/bootstrap/container.py tests/unit/privacy/test_reconciliation_boundary.py tests/integration/storage/test_production_owner_passkeys.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-dependency-mypy apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py apps/core/src/tuntun_core/bootstrap/container.py
```

Final pytest session85361/c29be3 pending at initial write. Ruff92cfe6 exit0: `All checks passed!`; format eb839e exit0: `5 files already formatted`; strict mypy1197/c125a2→f489cd exit0: `Success: no issues found in 3 source files`, existing unused LocalAuthentication config note. Initial Ruff06f2e1 found only test import ordering/B010 constant-setattr; corrected without ignores. Formatter300b03 reformatted1test/left4unchanged. Pytest warning is the inherited LangChainPendingDeprecationWarning for allowed_objects, not a new repair warning.

## Before/final SHA256

Exact shasum on the five paths and corresponding preserved beforecopy paths, chunk3e96d9 exit0:

| Path | Before | Final |
| --- | --- | --- |
| apps/core/src/tuntun_core/services/auth/owner_passkeys.py | d18166f05b35218d9ace6d2c3e2b09893fb1ea488a9bde142c73458bd21e206a | d0daa6a195113263e0821f3d091086d9f769c3eedc7646d32be42ea52cd18563 |
| apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py | b218af529a56a1f0efc52a7fa48d5fadc505b0c5c259e40b6cf865d4ae3c8b98 | 18e10256d8ca585864354c7c47f791a2cd6deb7e8badba06a96df6aac3645243 |
| apps/core/src/tuntun_core/bootstrap/container.py | 3f53a8b4112d592ea972b02a7485fa1df843985c077e900a2c74390e5321b0c2 | d38f48e4b38f1fe022f0b458fb1e27dabe38c70fcb2e66df67472b8aea567057 |
| tests/unit/privacy/test_reconciliation_boundary.py | 4c7a1c011a486f631040cd5a3ae1f30b7b78cd483c290fe457346c4730ffcfb9 | a11f1523521d2a1e0e1fbaf7a317854934990d56d0c6927fa699c903ae2ce38e |
| tests/integration/storage/test_production_owner_passkeys.py | 57cd2e3423b416b7bf21365d448bd3751f551dbea9345186d9bd2b7b49aa9fe3 | 56e1a6a5ae6e5bc1a1e932387bb7df1806eb1bd99678d42be5b12a8bcd42bb36 |

## Self-review / concerns

Factory runtime authority remains nominal/exact at the composition owner, not structural. Calling unbound prevents virtual override; new exact-Core revalidation closes the demonstrated drift gap while preserving every existing factory identity. Auth accepts no additional object at runtime. Scope/proof current checks still execute at every original point; the distinct native-current method was not changed. Beforecopy diffs show no incidental production rewrites. No unresolved design issue; final gate and independent/root acceptance remain required. No completion or installed acceptance claim from focused tests alone.

## Independent review packet

At root request, created `.superpowers/sdd/approval-dependency-review-v1.diff` via apply_patch from the exact five `diff -u <preserved-beforecopy> <current-path>` outputs, not a Git range. SHA256 **6e0c4b6c7a3bcfcbabaf8086b5824ca9f3da79215cabb81689fd72ba22537aa3**, terminal hash chunk784e2c exit0. No source/test change. Review may proceed while final gate85361 completes; it must not infer terminal pass from this packet.

## First covering terminal / bounded diagnosis

Seven-module gate **85361** terminated at **79590d**, exit1: **1 failed,175 passed,1 warning in1009.86s**. Failure was the preexisting `test_owner_prepared_issuance_revalidates_after_final_uow_lock[proposal-prepared_mutation_scope_conflict-pin]`, line3119: `TimeoutError` from `await asyncio.wait_for(final_lock_held.wait(), timeout=5)`. It occurred before the test's deliberate SQL mutation. Read the exact unchanged beforecopy/body and actual `_verification_outside_transaction` path (local.py785–800 calls the bounded PIN KDF before setting the test barrier). No source-change causal link is established: repair changes only owner auth annotation, not this flow; the Core reconciliation method is not this step-up path.

Did not assume timing, relax timeout, change source/test, cancel a suite or discover/kill processes. Root reported its other CPU-heavy suites terminal and authorized isolated diagnosis. Exact command:
```sh
.venv/bin/pytest 'tests/integration/storage/test_production_owner_passkeys.py::test_owner_prepared_issuance_revalidates_after_final_uow_lock[proposal-prepared_mutation_scope_conflict-pin]' -q --tb=short
```
Session **17944**, initiala692c9, result2a08b8 → terminal **8507d8**, exit0: **1 passed,1 warning in12.82s**, no code change. This alone does not establish a clean covering gate or prove contention cause.

Root then explicitly authorized one full seven-module rerun with other heavy suites stopped to distinguish inter-test state from the earlier concurrent environment. Started the same exact covering command above, session **32492**, initial **524269**. All five file hashes/review packet remain unchanged. Terminal evidence to follow.

## Final isolated covering terminal / freeze

Session **32492** → terminal **1be82b**, exit0: **176 passed, 1 warning in 426.46s (0:07:06)**. The warning is the same inherited LangChainPendingDeprecationWarning described above. This is the complete seven-module command recorded under Final covering gate / statics, without changed test selectors, timeout changes, source changes, or retries within that run. The isolated exact case and full covering gate now pass; the prior concurrent-run timeout remains recorded and its causal attribution is not proven.

All author test/static handles are terminal. Five source/test files and the exact before-relative review packet remain frozen at the hashes above. Bounded implementation verification is complete; independent review/root acceptance remains separate. No installed/live or broader increment acceptance is claimed.
