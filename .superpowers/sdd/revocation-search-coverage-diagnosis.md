# Transactional revocation — missing real search-coverage installation

## Verdict

Accept ROOT's proposed **transactional-test-only** setup correction: invoke the real `SqlSearchStatusRepository.install_legacy_index_in_uow` under the existing accepted factory's canonical committed original, with the exact existing budget evidence/clock and a concrete, unbound status bridge facet. Do not write the coverage marker manually or change production guards.

This is a small explicit amendment to the earlier source plan. That plan and the source-only two-test review missed this prerequisite; their “compatible unchanged setup” conclusion does not survive the saved RED. The amendment adds a real installation collaborator, **not** an authenticated search operation, process binding, permit, household owner, factory or native lifetime. It does not solve or authorize the separate controlled-search issuance migration.

## Evidence and root cause

- ROOT's saved `revocation-five-biometric-transaction-red.json`, terminal `1b43c9`, records exit 1: one transactional failure and one biometric pass. The transactional test raises `search_route_cleanup_integrity` during the first actual `provider_routes` handler, before it can establish the original implicit-rollback readback oracle. The biometric pass is independent; these overlapping runs are not additive case counts.
- ROOT's saved `revocation-five-coverage-diagnostic.json`, terminal `5a1b13`, reproduces that failure and reads the exact pre-mutation row: `((1, 1, 1, 'incomplete', 0, None, None),)`. This reviewer inspected the artifact but executed no runtime.
- Migration `apps/core/migrations/versions/0023_search_status_lifecycle.py:54` deliberately inserts incomplete coverage; its comment says schema creation does not authenticate/copy/annotate sources.
- `bootstrap/container.py:4642` always supplies the real `SqlSearchRouteAuthorizations` to the provider-route transactional handler. `services/identity/subject_revocation.py:361` invalidates the three ordinary cloud purposes and then invokes the search invalidator too. Thus the test's ordinary cloud-reasoning row does not avoid the search completeness check.
- `services/search/route_authorization.py:1140` requires exactly one complete version-1 coverage row and nonnegative installed counts **before** selecting any search route. The current incomplete row fails at line 1153 even when no search route exists. The old test never established this installation prerequisite.
- The test's `_route_envelope` at `test_subject_revocation_handlers.py:507` remains `cloud_reasoning`, persisted as `route.authorization.<id>`. It must not be rewritten into a search route or a denial test. The search installer scans only `search.route.authorization.*` and `search.receipt.*`; these are different namespaces.

## Why the real installer is the narrow correction

`adapters/sqlcipher/search_status_repository.py:1490` documents a caller-owned quiesced single-transaction barrier. For incomplete coverage it requires all four projection/binding tables empty; scans and validates every real search route/accounting source; scans receipts and authenticates their relationships; reverse-checks the index; and only then writes complete coverage with the actual counts (`:1595`). For this test the two source sets are empty, so the genuine result is `(1, 1, 1, 'complete', 0, 0, 0)`. Empty completeness is proved by the real routine, not asserted into existence by test SQL.

The entire installer does not use `self._status`, issue/claim a permit, configure a process binding, open an original or commit. Repository construction at `:359` only stores collaborators and constructs `SqlSearchSubjectBindings`. `_SearchStatusBridge.__init__` at `services/search/status_writes.py:1103` creates in-memory state with `_slot is None` and `_process_binding is None`; `_worker_facet` at `:1343` returns its real facet. Keep those states unchanged. Its fresh UUID is merely this otherwise-unused bridge's constructor identity, **not** a claim to the installed process epoch.

Existing real source pattern: `tests/integration/search/test_search_status_persistence.py:498` constructs exactly this repository with an unbound concrete bridge facet, and `_install` at `:506` invokes the same installer in the caller's committed original. This is source support, not a claim that those legacy tests were run or approved for native execution here. The accepted `identity_base` supplies no status repository or live search bridge, so do not describe this new installation-only object as borrowed from that container.

Borrow `case.budget_guard._evidence` rather than synthesizing keys or rebuilding a guard. `tests/identity_support.py:204` constructs the fixture's real accounting guard before registration; `services/budget/guard.py:485` retains the exact evidence instance. All SQL still runs through `lockout_support._canonical_sql(case.factory, ..., commit=True)` and the sole fixture closer. No new facade registration, engine, factory, lease, worker or fixture phase is needed.

## Minimal test-only implementation shape for ROOT

Add these two real imports, preserving all existing imports still used elsewhere:

```python
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.services.search.status_writes import _SearchStatusBridge
```

In **only** `test_transactional_revocation_handlers_mutate_real_authority_rows_and_rollback`, after the existing canonical committed seed and before its first `owner_original`, replace the temporary diagnostic print/read with:

```python
        status_bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=clock)
        status_repository = SqlSearchStatusRepository(
            budget_evidence=budget_guard._evidence,
            clock=clock,
            status=status_bridge._worker_facet(),
        )
        assert status_bridge._slot is None
        assert status_bridge._process_binding is None

        def install_search_coverage(connection):
            def coverage():
                return tuple(
                    tuple(row)
                    for row in connection.exec_driver_sql(
                        "SELECT singleton,projection_version,writer_protocol_version,state,"
                        "admission_baseline,installed_route_count,installed_receipt_count "
                        "FROM search_status_coverage"
                    ).all()
                )

            before = coverage()
            assert before == ((1, 1, 1, "incomplete", 0, None, None),)
            status_repository.install_legacy_index_in_uow(connection)
            after = coverage()
            assert after == ((1, 1, 1, "complete", 0, 0, 0),)
            return before, after

        before_coverage, installed_coverage = await lockout_support._canonical_sql(
            uow_factory, install_search_coverage, commit=True
        )
        assert before_coverage == ((1, 1, 1, "incomplete", 0, None, None),)
        assert installed_coverage == ((1, 1, 1, "complete", 0, 0, 0),)
        assert status_bridge._slot is None
        assert status_bridge._process_binding is None
```

The nested reader never escapes the SQL callback; only exact builtin tuples/integers/strings/None return. The real installer owns validation and coverage writes. Its original commits before either revocation mutation, so the first mutation still tests **implicit rollback** and the second still tests **explicit commit**. Preserve all three handler calls in both blocks, every original ID/seed value/route byte, and every original enrollment/template/route assertion. Keep the one existing tracked exercise and shared fixture finalization. Removing the diagnostic print is not removal of the retained RED evidence.

## Separate unresolved controlled-search boundary

`SqlSearchRouteAuthorizations.persist_issued_in_uow` at `services/search/route_authorization.py:1807` now requires real `key`, `expected_revision`, `ownership`, `status`, and `status_repository`. It calls `status.claim` and binds the route to the real status operation. An unbound empty-install bridge cannot satisfy that contract and must not be promoted into an operation owner. The production composition (`bootstrap/container.py:2844`) explicitly configures a process binding from a real existing lease/factory/database/epoch before live search operation use. Working owned-search fixtures likewise use real capture/handoff/process binding, unlike the installation-only pattern above. That distinct migration needs its own approved same-custody design; no fabricated permit, `_slot`, process lease or subject chain is authorized by this diagnosis.

## Verification boundary

ROOT should rerun the exact transactional selector after the narrow correction, then the same transactional/biometric pair, retaining the saved RED and diagnostic. A green result must reach the original rollback and commit oracles, not merely the complete-coverage assertion. No runtime, Python edit/import, production change, fixture change or native cleanup was performed by this reviewer. The five-test slice and full family goal remain incomplete until ROOT's applicable verification succeeds.
