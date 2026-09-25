# Task 1 evidence

Beforecopy inventory: all four assigned source/test paths were absent (confirmed by explicit ls before creation); no preexisting contents to copy. Only these new files and this report are owned by this task. Formal design and brief read in full. Existing producer remains untouched.

## Result and frozen interface

Task 1 implemented. Four assigned files frozen for root integration/review. No commits, dependency changes, public DTO/schema changes or edits to existing producer files.

- `project_owner_privacy(snapshot: PrivacyRuntimeObservation) -> PrivacyView` is a pure strict projector with no clock or I/O. It uses the ten codes from the formal design unchanged.
- `OwnerPrivacyReadSources.from_production(production, boundary)` issues a frozen identity seal. `boundary` and `privacy_authority` are read-only retained-reference properties. `require_binding(*, factory, clock, boundary)`, `snapshot()` and `revalidate(snapshot)` are implemented with the exact specified interfaces.
- Source checks retain production/Core/runtime/factory/clock/boundary/native word/store plus operation tracker, route authorizer, worker/supervisor/reconciler/reconciliation identities. They also validate worker/supervisor component links and supervisor worker identity. Reconciliation invokes its existing `_require_graph()`.
- Disabled runtime and consistently absent optional telemetry bind successfully but cannot snapshot. Partial mismatches reject. No observer is created by these source APIs.

## Behavioral RED evidence

All commands ran from `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition` using its existing `.venv`.

1. `.venv/bin/pytest tests/unit/privacy/test_owner_privacy_projection.py -q`

   Exit 1; chunk `adb8a0`. Callable seam was importable and raised `RuntimeError("owner_privacy_projection_unimplemented")` when the actual native authority's healthy initial snapshot reached it. Failing test: `test_real_initial_closed_is_degraded_with_seven_truthful_rows`. Exact terminal result: `1 failed, 1 warning in 0.34s`. This was a behavioral failure, not an import/collection failure.

   Relevant full failure:

   ```text
   authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=Clock())
   > view = project_owner_privacy(authority.observations.snapshot())
   tests/unit/privacy/test_owner_privacy_projection.py:19
   def project_owner_privacy(snapshot: PrivacyRuntimeObservation) -> PrivacyView:
   > raise RuntimeError("owner_privacy_projection_unimplemented")
   E RuntimeError: owner_privacy_projection_unimplemented
   apps/core/src/tuntun_core/api/owner_privacy_projection.py:8
   FAILED tests/unit/privacy/test_owner_privacy_projection.py::test_real_initial_closed_is_degraded_with_seven_truthful_rows
   1 failed, 1 warning in 0.34s
   ```

2. Same command after adding the acknowledgement/chronology matrix, before implementation: exit 1; chunk `52e23e`; `13 failed, 33 passed, 1 warning in 0.65s`. The 13 positive-behavior failures all reached the same unimplemented callable. They covered initial snapshot, 8 parameterized startup/activation ACK cases, reopen/missing request, and 3 incomplete optional evidence cases. The negative tests passed only because the seam raised; the later GREEN run is the meaningful validation of their final behavior.

3. `.venv/bin/pytest tests/unit/api/test_owner_privacy_sources.py -q -x`

   Exit 1; chunk `82169f`; `1 failed, 3 warnings in 1.82s`. Actual `ProductionContainer.build` completed using private synthetic SQL and ports; the importable `from_production` seam raised `RuntimeError("owner_privacy_sources_unimplemented")`. Full relevant failure:

   ```text
   test_actual_production_graph_sealed_and_exact_snapshot
   config = boundary()
   > source = OwnerPrivacyReadSources.from_production(installed, config)
   tests/unit/api/test_owner_privacy_sources.py:51
   @classmethod
   def from_production(cls, production, boundary):
   > raise RuntimeError("owner_privacy_sources_unimplemented")
   E RuntimeError: owner_privacy_sources_unimplemented
   apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py:7
   FAILED tests/unit/api/test_owner_privacy_sources.py::test_actual_production_graph_sealed_and_exact_snapshot
   1 failed, 3 warnings in 1.82s
   ```

4. `.venv/bin/pytest tests/unit/api/test_owner_privacy_sources.py -q -k 'graph_replacement and (_components or _post_response)'`

   Exit 1; session `9323`, terminal chunk `59b09a`; `3 failed, 1 passed, 23 deselected, 2 warnings in 5.46s`. Exact failures were `test_graph_replacement_invalidates_source[worker-_components]`, `[supervisor-_components]`, and `[supervisor-_post_response]`. In each case the actual graph link was replaced with an equal shallow copy and `require_binding` failed to raise: `Failed: DID NOT RAISE any of (<class 'RuntimeError'>, <class 'ValueError'>, <class 'TypeError'>)`. Added the three missing identity comparisons after observing these failures.

## GREEN and quality evidence

- `.venv/bin/pytest tests/unit/privacy/test_owner_privacy_projection.py -q`: exit 0; session `79707`, terminal chunk `298c95`; `46 passed, 1 warning in 0.68s` after first implementation.
- `.venv/bin/pytest tests/unit/api/test_owner_privacy_sources.py -q -x`: exit 0; session `98705`, terminal chunk `069b57`; `21 passed, 3 warnings in 20.07s` before the additional link and exact-type cases.
- Final covering command: `.venv/bin/pytest tests/unit/privacy/test_owner_privacy_projection.py tests/unit/api/test_owner_privacy_sources.py tests/unit/privacy/test_runtime_observations.py -q`. Session `16495`; final result chunk `22d91f`: `100 passed, 1 warning in 39.89s`. Final process exit confirmed separately. The only remaining warning is the preexisting LangChain pending-deprecation warning about `allowed_objects`. Fixture plugin order was corrected to eliminate the temporary assertion-rewrite warnings.
- `.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_privacy_projection.py apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py tests/unit/privacy/test_owner_privacy_projection.py tests/unit/api/test_owner_privacy_sources.py`: exit 0; chunk `e4a49f`; `All checks passed!`
- `.venv/bin/ruff format --check apps/core/src/tuntun_core/api/owner_privacy_projection.py apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py tests/unit/privacy/test_owner_privacy_projection.py tests/unit/api/test_owner_privacy_sources.py`: exit 0; chunk `00a693`; `4 files already formatted`.
- `.venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/api/owner_privacy_projection.py apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py`: exit 0; session `10985`, terminal chunk `874578`; `Success: no issues found in 2 source files`. Existing config note: unused `LocalAuthentication` override. Earlier identical check session `64931` also exited 0.
- No broad suite repetition. No tool-created processes remain intentionally running; all issued pytest/mypy session handles were polled to terminal completion. Test cleanup stops only each fixture's retained runtime lifecycle, releases its process lease, and relies on existing private SQL fixture cleanup. No `all_tasks` scans.

## Self-review / review handoff

Specification self-review: all seven CLOSED rows are canonical and controller core; P1 is acknowledged only with all nine valid current-token records. Missing receipt/stamp means incomplete; contradictory present evidence raises. S and K use the maxima of all nine retained stamps, with S absent for missing requests and K absent for any missing ACK. Mixed recovery jobs within one token are accepted. Startup origin survives recovery. OPEN emits the valid empty registry. No physical or deadline evidence is invented. Public DTO generation-zero acceptance remains untouched; actual native observation generation must be positive and in the existing public upper bound. Actual `edge_keyword` supervisor activation is tested and yields the actor-neutral activation code. Repeated projection preserves observed time and source identity.

Code-quality self-review: source factory has local container imports to avoid bootstrap cycles; frozen seal rejects copied identity, invalid issuer, and direct construction; graph accesses are centralized. Real `ProductionContainer.build`, native word, observation publication and real receipt validation are used for positive proof. Enabled `observations=None` is accepted consistently without creating another store. Distinct native word identity is rejected even with the same epoch/generation/value. Same-token revision changes, reopen/reclose and epoch changes invalidate captured snapshots. Exact subclasses and malformed types are rejected by projection.

Independent specification/compliance and code-quality review gates: submitted to root; not claimed independently passed by the implementing agent. Task 3 remains responsible for the ProductionContainer accessor. Task 2 remains responsible for final current-clock/future-observation rejection, terminal owner checks and one-shot HTTP reconstruction. This task performs no GET-time clock sampling and does not claim HTTP atomicity or overall Phase 1 completion.

Concerns: no unresolved contract change identified. Only the existing dependency deprecation warning remains. Root may proceed with integration and independent reviews against these frozen files.

## Final SHA-256

```text
3f80e1357e1e385a7d387f2c2a8f4624d22cc5d67e650e36ce5dd40d2a3d41a3  apps/core/src/tuntun_core/api/owner_privacy_projection.py
76a9e1dec40c740d1620fb110eaa89cea4a27f9489c8ddb17b47795c3bc92e0e  apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py
affbeaa8879b058d5afa8a0cf8a465dec586b136224d82a446beae2b68fe1fbc  tests/unit/privacy/test_owner_privacy_projection.py
45d4c3700cec57db7d053dcb5e11f30136e3b40ad45729722d32f8314e2c0cb9  tests/unit/api/test_owner_privacy_sources.py
```
