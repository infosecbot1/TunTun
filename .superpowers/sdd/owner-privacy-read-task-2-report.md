# Task 2 evidence

Root confirmed all three existing Python beforecopies unchanged before dispatch; four new paths absent. Task 1 sources frozen and accepted. Ownership limited to seven assigned files and this report. Read Task 2 brief again in full; formal design, final-auth design and fixture preflight read. Production will install actual facades on the single initially bare factory: pre-registering the same named facades would collide with its mandatory registration, so the fixture preserves exact shared identity and registers once through actual construction.

## Result / frozen interfaces

All seven Task 2 source/test files are frozen for independent review and Task 3 integration. Task 3 agent was notified directly and may now run its tests. No Task 1 file changed.

- `api.owner_privacy_read.OwnerPrivacyReadResult` is frozen/slotted/redacted with exactly the requested `revalidate` and `finalize` callbacks. Callback validation rejects noncallables.
- `adapters.sqlcipher.owner_privacy_views.OwnerPrivacyReader` constructor uses the requested household/factory/clock/exact production service/exact sealed source keywords. `privacy(context)` returns the envelope. It reuses actual production authorization and immutable source observations.
- `ProductionOwnerPasskeyAuthService.require_uow_factory` checks exact factory identity. `require_sole_current_owner_in_uow` invokes existing in-UoW authorization and existing private `_single_current_owner` in the same UoW, then compares all four authority fields. The existing helper and ordinary route auth were not changed.
- `OwnerReadPorts` Privacy alias/method now return the envelope. Only the Privacy route uses the new specialized helper. Offline and generic read behavior remain unchanged.
- Strict Privacy reconstruction is centralized privately in `owner_reads.py`; the reader and route both use it. Exact outer/nested classes and field sets, tuple effects, strict scalar revalidation and extra metadata are checked. Accidental coroutine results are closed and rejected.

## Real fixture corrections

The supplied preflight was a useful starting point but had two constructor assumptions that actual execution rejected. Neither run was counted as behavioral RED:

1. `PriceCatalog(prices=(), fx=None)` failed actual production composition at `UsageService._closed_registry`: `ValueError: usage providers registry invalid` (session 5906, terminal chunk 623b36; 2 failed, 1 warning in 2.60s).
2. `localhost:8787` failed `OwnerApiBoundaryConfig`: `ValueError: loopback owner host must be exact IPv4 loopback` (session 80631, terminal chunk 4bf48a; 2 failed, 1 warning in 5.49s).

The owned fixture now supplies a local synthetic nonempty PriceRecord catalog and exact `127.0.0.1:8787` boundary. Production installs identity/auth repository facades on its one bare factory. Actual passkey seed/service helpers remain independent of Task 3-owned modules. Production lifecycle is never started for reader tests; fixture releases its lease and closes the retained factory. An initial cleanup attempt to stop the never-started worker invoked unrelated recovery commits under the reader no-commit probe; removed that unnecessary lifecycle operation rather than weakening the read-only check.

## Behavioral RED

All commands use the existing `.venv` from `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Storage RED command:

```text
.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py -q -k 'preparation'
```

Session 68004; terminal chunk c9a9ae; exit 1. Actual production graph, private migrated SQLCipher, owner/passkey/session rows and real ProductionOwnerPasskeyAuthService were constructed. The importable reader seam was reached; no import/fixture failure remained:

```text
test_real_auth_preparation_is_not_publication
    async with runtime(migrated_database, tmp_path) as rt:
>       pending = await rt.reader.privacy(rt.context)
tests/integration/storage/test_owner_privacy_views.py:122
    async def privacy(self, context: OwnerRequestContext) -> OwnerPrivacyReadResult:
>       raise RuntimeError("owner_privacy_reader_unimplemented")
E       RuntimeError: owner_privacy_reader_unimplemented
apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py:24

test_second_eligible_owner_after_preparation_denies_publication
    async with runtime(migrated_database, tmp_path) as rt:
>       pending = await rt.reader.privacy(rt.context)
tests/integration/storage/test_owner_privacy_views.py:131
    async def privacy(self, context: OwnerRequestContext) -> OwnerPrivacyReadResult:
>       raise RuntimeError("owner_privacy_reader_unimplemented")
E       RuntimeError: owner_privacy_reader_unimplemented
apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py:24

FAILED tests/integration/storage/test_owner_privacy_views.py::test_real_auth_preparation_is_not_publication
FAILED tests/integration/storage/test_owner_privacy_views.py::test_second_eligible_owner_after_preparation_denies_publication
2 failed, 35 deselected, 1 warning in 1.94s
```

The first two full-file runs above were corrected fixture failures. Once the fixture was real, the focused command isolated the two required behavioral witnesses; the already-added matrix cases were deselected in this recorded RED.

Route RED command:

```text
.venv/bin/pytest tests/unit/api/test_owner_privacy_read.py -q -k preserves_order
```

Session 31299; terminal chunk 9e0d3e; exit 1. Importable helper seam received the real projected DTO from an actual native authority and the expected callback envelope:

```text
test_route_preserves_order_and_reconstructs_exact_fields
> returned = await owner_reads.require_exact_owner_privacy_read(object(), reader, object())
tests/unit/api/test_owner_privacy_read.py:39
    async def require_exact_owner_privacy_read(
        request: Request, reader: PrivacyReader, context: OwnerRequestContext
    ) -> PrivacyView:
>       raise RuntimeError("owner_privacy_route_unimplemented")
E       RuntimeError: owner_privacy_route_unimplemented
apps/core/src/tuntun_core/api/owner_reads.py:304
FAILED tests/unit/api/test_owner_privacy_read.py::test_route_preserves_order_and_reconstructs_exact_fields
1 failed, 18 deselected, 1 warning in 0.74s
```

## GREEN / terminal evidence

1. `.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py tests/unit/api/test_owner_privacy_read.py -q`: session 74337, terminal chunk 54a73f, exit 0; `56 passed, 1 warning in 29.86s`.
2. `.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py -q -k 'full_exit or ordinary_auth or synchronous_projection or malformed_context or factory_swap'`: session 2268, terminal chunk 7c2b24, exit 0; `13 passed, 37 deselected, 1 warning in 9.32s`.
3. Required covering command:

   ```text
   .venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py tests/unit/api/test_owner_privacy_read.py tests/integration/storage/test_owner_offline_views.py -q
   ........................................................................ [ 59%]
   .................................................                        [100%]
   121 passed, 1 warning in 44.17s
   ```

   Session 97595, terminal chunk 054acf, exit 0. Task 3 explicitly confirmed container/shared imports stable throughout this run.
4. One additional explicit authorized-state misuse test was added after the covering run; no production source changed. `.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py -q -k duplicate_validation_after_authorization`: session 88820, terminal chunk f6ac98, exit 0; `1 passed, 51 deselected, 1 warning in 1.87s`. Root fresh covering run will therefore collect 122 tests. Only this targeted addition was rerun.

All successful pytest runs had only the existing LangChain pending-deprecation warning about the future `allowed_objects` default. During development, an ineligible-extra-owner seed initially violated the real subject revoked/active CHECK constraint; corrected the fixture to set inactive for a revoked subject. No schema or auth rule was changed. A route unit expectation was corrected to the existing error body `{code: owner_read_unavailable}` rather than a string. The earlier `-x` runs ended normally (23022 exit 1: cleanup probe; 40243 exit 1: revoked fixture constraint) and were not counted as acceptance.

All pytest/mypy session handles issued for this task reached terminal completion. No all-tasks scans, process discovery or sleeps were used for new race tests. Event waits have explicit release/finally/task joins. Worker gate signals the loop thread-safely and uses a bounded threading event.

## Static checks

```text
.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_privacy_read.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py tests/integration/storage/test_owner_privacy_views.py tests/unit/api/test_owner_privacy_read.py
All checks passed!
```

Exit 0, chunk 1b8f73. Seven-path `ruff format --check` exited 0, chunk a5d063: `7 files already formatted`. After the last test-only addition, Ruff check and format check for that file both passed (chunk 9a4d9c: `All checks passed!`, `1 file already formatted`).

```text
.venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/api/owner_privacy_read.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 5 source files
```

Session 48358, terminal chunk 25eefc, exit 0. Earlier session 33728 exited 1 for the missing TYPE_CHECKING import of AsyncUnitOfWorkFactory in the new service annotation; the import was added, preserving runtime layering.

## Self-review and independent review handoff

Specification self-review: preparation and last authorization use the exact same production service/factory and combined sole-owner assertion, rollback only. No copied owner SQL, additional credential validator, profile decryption or durable privacy reconstruction. Exact installed household/context is checked. Clock is sampled after acquiring the factory lock, again after complete exit, and around final projection. Future producer observations are rejected even when clock rollback predates GET. Producer updated_at is retained.

One-shot self-review: validation claims before the first await; all BaseException paths poison and preserve cancellation. Early finalize consumes before checking authorization; replay cannot succeed. In-flight duplicate validation/early finalize poisons the original attempt because the authorized transition requires state still validating under lock. Duplicate validation after successful authorization is explicitly tested. Finalize consumes before source/time/model checks.

Ordering self-review: ordinary route revalidation remains outside reader error mapping. Last reader auth, explicit rollback and async exit all finish before finalizer. The event-gated witness records `exit_done -> finalized -> contender_acquired`; native drift during gated cleanup yields no finalized event. Another test mutates native state during actual SQL worker `UnitOfWork.__exit__`; publication fails after cleanup and ownership is released. No SQL/await occurs after successful last exit before synchronous projection/model return. These are same-loop observation guarantees, not native/DB/HTTP atomic delivery claims.

Coverage includes real zero/foreign-only/second-owner/generation/profile/session/credential changes; future/inactive/revoked extra owner eligibility; source/native/revision/graph drift in auth/rollback/exit; real ordinary committing auth before last reader checks; lock-wait/rollback/exit expiry/backward/non-UTC clocks; cancellation and rollback/exit errors; exact source/factory composition; malformed principal values; strict nested/outer model poison/subclasses/extra/missing fields/list effects; accidental async finalizer closure; final projection drift checks. Reader SQL interval is audited for absence of INSERT/UPDATE/DELETE/COMMIT and profile decrypt methods are forbidden. Fixture seed and normal route auth writes are excluded from that interval.

Code-quality self-review: narrow existing service extension; sealed graph details remain in Task 1 source module. Reader state and validation are internal closures with one Lock and no retained operation history. Strict reconstruction has one implementation. API behavior changes only the Privacy route/alias. Existing offline regression passes.

Independent specification/compliance and code-quality reviews are submitted to root, not claimed passed by the implementer. Task 3 owns builder/container/shared fixture/connected HTTP work; installed app assembly and full Phase 1 completion remain outside this increment. No unresolved implementation concern identified. Existing dependency/config warnings are retained.

## Final SHA-256

```text
ea9b49de3815ba6b7473a82f52d3d878d60abaec9780497db45b45b5ea9e7dd7  apps/core/src/tuntun_core/api/owner_privacy_read.py
968736dc103c1692a37eba93c4863e8d6ea12f4ca1eb36b0b6fd5c699479939f  apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py
d18166f05b35218d9ace6d2c3e2b09893fb1ea488a9bde142c73458bd21e206a  apps/core/src/tuntun_core/services/auth/owner_passkeys.py
3fe88c25af20b728dcd8f06188097837fdb6f1da5258e72b67b93ecfb0d35eeb  apps/core/src/tuntun_core/api/owner_reads.py
3aaeca743524d1cbc971de1b74278f9e5cce94425a46c9d387c01af8ac904206  apps/core/src/tuntun_core/api/routes/owner_reads.py
ed612bf822403d4b42aeafbd7dad79f3ff49f1469d8d4848ca19eee47ef427c4  tests/integration/storage/test_owner_privacy_views.py
5aedc5fe4cdebb57020bbfcd9c39669eb4820f40f9470a1d628a2ae527739849  tests/unit/api/test_owner_privacy_read.py
```

## Review M1 correction (final test hash supersedes above)

Read the full Task 2 review v1. Root accepted its Spec Compliant / Quality Approved conclusions and authorized the minor race-test cleanup correction. Only `tests/integration/storage/test_owner_privacy_views.py` changed: initialize holder and validation task to None, start the ownership-protecting try before creating either task or awaiting either event, and in finally release the gate then cancel/join every actually created task. The original timeout/assertion/validation exception still propagates; gather is only cleanup. Five production files and the unit test remain frozen. Existing warning qualifications (review M2) are retained.

`.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py -q -k clock_fault_after_await`: session 68578, terminal chunk 87de06, exit 0: `9 passed, 43 deselected, 1 warning in 5.45s`. Warning is existing LangChain pending deprecation. Ruff check and Ruff format --check on this file both exit 0 (chunk e7d55d): `All checks passed!`, `1 file already formatted`.

Final corrected SHA-256: `a3e92f1a2a8a564a7b12b6b61eca493eb9b8ca65abab78f08fc0379764c66c72  tests/integration/storage/test_owner_privacy_views.py`. Test refrozen; no ongoing terminal handles for Task 2.
