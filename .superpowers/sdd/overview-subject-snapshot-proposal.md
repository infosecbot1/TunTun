# Accepted owner overview subject snapshots Implementation Plan

> **For agentic workers:** ROOT alone applies Python and executes the reviewed change under the existing subagent-driven/executing-plan workflow. This is source-only preparation: no Python/import/runtime/native/Git/network/source edit or cleanup occurred. ROOT's artifact location and execution restrictions override skill defaults.

**Goal:** Migrate exactly five existing subject-only overview snapshot definitions / six cases onto the already accepted identity-base custody while preserving their complete original predicates.

**Architecture:** Add a distinct accepted fixture alias and test-local `lockout_case[identity_base]` marks; leave the legacy `metadata_runtime = support.runtime` binding intact. Reuse `support._accepted_profile` with sequential tracked setup workers, then exercise the actual `select_owner_overview` and `overview_snapshot_from_data` in one tracked worker per test. The existing accepted fixture remains the sole native/factory finalizer.

**Tech Stack:** Existing pytest fixtures, canonical tracked workers/SQL, actual SQLCipher overview snapshot projection and accepted metadata current-owner setup. No production, shared fixture, clock, factory, policy or lifecycle changes.

## Scope, pins and source preflight

Target only `tests/integration/storage/test_owner_overview_snapshots.py`, source SHA **e980a9ab61811d59000d038bcaa8bdab1c13b874fa715fda8915e95de2e6012c**. Read the full five original definitions, module imports and the complete actual `owner_overview_snapshots.py` selector/reconstructor. The reused metadata module was rechecked at **090e2de800bfd33e4abb93ddab0960277e24ff66549316c4458575a0284203f1**, with its accepted helper/fixture alias already present. Subsequent removal of only its unreferenced legacy `_enrollment` does not alter these dependencies.

This proposal adds no helper and changes no old helper. Keep the existing `metadata_runtime` alias, action/preparation/external-dispatch tests, zero-subject/empty-scope singleton and strict reconstruction singleton unchanged. Existing `support._profile` users outside these selected definitions still require the original legacy fixture; do not switch its alias globally or remove it.

The accepted fixture supplies one existing owner subject, actual current read authority and a SQL observer on the same owned engine. These selected tests intentionally call the real low-level selector, as before; they do not become HTTP/current-authority-reader tests or evidence of successful profile creation/family qualification. Repository seeding remains test data. The accepted fixture's owner ID differs from the legacy seed, but every original owner assertion already uses `rt.owner`; there is no fixed old-owner UUID assertion to replace.

`support._accepted_profile` owns only `_canonical_sql` and returns its chosen UUID after its original commits/exits. Call it inside `_canonical_await`, never via another worker-owning helper nested in the exercise. Keep the 15/16 repeated profile seeds as separate sequential transactions/workers rather than a bulk transaction or a longer timeout.

`select_owner_overview` returns the existing detached `OverviewSnapshotData`: nested tuples of UUID/string/bool values plus pending-count and optional UTC datetime. It does not return Rows, cursors, connections, closures or native objects. The SQL callback must return that exact existing detached data, not an ORM/native handle or a new projection. Reconstruct the snapshot after the original has exited where shown. No callback returns the `OverviewSnapshot` dataclass across the SQL-worker boundary.

## 1. Exact import and distinct fixture-alias additions

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_owner_overview_snapshots.py
@@
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
+from tests.fixtures.owner_lockout_custody import owner_original
 from tests.integration.actions import test_external_execution as external_support
@@
 from tests.integration.storage import test_owner_metadata_views as support
+from tests.owner_lockout_support import _canonical_await, _canonical_sql
 
+pytest_plugins = ("tests.owner_lockout_support",)
 metadata_runtime = support.runtime
+persona_metadata_runtime = support.persona_metadata_runtime
 pytestmark = pytest.mark.asyncio
*** End Patch
```

The plugin declaration supplies `lockout_case` when this file alone is selected. Its parameter mark remains **test-local** in only the five replacements below. The existing module-wide asyncio mark is unchanged. The imported accepted fixture object is already proven in the metadata module; there is no new fixture body or native lifetime here.

## 2. Complete replacement: totals and no decryption

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_real_household_totals_do_not_decrypt(
    persona_metadata_runtime: Any, monkeypatch: Any
) -> None:
    rt = persona_metadata_runtime
    await _canonical_await(
        rt.factory,
        support._accepted_profile(rt, active=0, revoked=rt.clock.now()),
    )

    async def exercise() -> None:
        def forbidden(*args, **kwargs):
            raise AssertionError("overview must not decrypt profile labels")

        monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
        rt.statements.clear()
        async with owner_original(rt.factory) as uow:
            data = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            await uow.rollback()
        result = overview_snapshot_from_data(data)
        assert len(result.subjects) == 2
        assert sum(row.active for row in result.subjects) == 1
        assert result.pending_operation_count == 0
        assert result.next_operation_change_at is None
        selected = "\n".join(rt.statements).lower()
        assert "encrypted_display_label" not in selected
        assert "draft_ciphertext" not in selected
        assert "wrapped_dek" not in selected

    await _canonical_await(rt.factory, exercise())
```

The inactive/revoked profile commit precedes installation of the decoder tripwire and the original `statements.clear()` measurement boundary. The real selector still rolls back explicitly. All seven original assertions and the actual forbidden-decoder callback remain verbatim; the existing SQL observer records the real selector and transaction lifecycle.

## 3. Complete replacement: foreign exclusion and canonical zero UUID

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_foreign_subjects_are_excluded_and_zero_uuid_is_canonical(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    zero = UUID(int=0)
    await _canonical_await(rt.factory, support._accepted_profile(rt, subject=zero))
    foreign_household = uuid4()

    def insert_household(connection: Any) -> None:
        connection.exec_driver_sql(
            "INSERT INTO households "
            "(id,display_label_ciphertext,timezone,created_at) VALUES (?,?,?,?)",
            (
                str(foreign_household),
                b"overview-foreign-household",
                "Asia/Singapore",
                utc_storage(rt.clock.now()),
            ),
        )

    await _canonical_await(
        rt.factory, _canonical_sql(rt.factory, insert_household, commit=True)
    )
    await _canonical_await(
        rt.factory, support._accepted_profile(rt, household=foreign_household)
    )

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            data = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            await uow.rollback()
        result = overview_snapshot_from_data(data)
        assert {subject.subject_id for subject in result.subjects} == {rt.owner, zero}

    await _canonical_await(rt.factory, exercise())
```

Keep the exact original zero UUID, foreign household allocation order and complete household SQL/values. The three setup commits remain ordered: zero subject, foreign household, foreign subject. No foreign authority or additional owner is created. The real selector still uses the existing owner's household and preserves the exact two-element subject set assertion.

## 4. Complete replacement: exact detached snapshot

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_selector_returns_exact_detached_snapshot(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime

    async def exercise() -> None:
        data = await _canonical_sql(
            rt.factory,
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now()),
        )
        result = overview_snapshot_from_data(data)
        assert type(result.subjects) is tuple
        assert len(result.subjects) == 1
        assert result.subjects[0].subject_id == rt.owner

    await _canonical_await(rt.factory, exercise())
```

The original directly opened an engine connection and reconstructed before leaving it. The accepted version obtains the same detached selector data through one actual owned original, rolls back/exits, then reconstructs and asserts. This preserves—and makes explicit—the original detached-after-close predicate, without passing a cursor/Row/connection or a live model across the SQL boundary. No synthetic additional subject is inserted.

## 5. Complete replacement: inclusive subject boundary (two cases)

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("extra_subjects", [0, 15])
async def test_subject_boundaries(
    persona_metadata_runtime: Any, extra_subjects: int
) -> None:
    rt = persona_metadata_runtime
    for _ in range(extra_subjects):
        await _canonical_await(rt.factory, support._accepted_profile(rt))

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            data = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            await uow.rollback()
        result = overview_snapshot_from_data(data)
        assert len(result.subjects) == extra_subjects + 1

    await _canonical_await(rt.factory, exercise())
```

The exact original `[0, 15]` parameter matrix and `extra_subjects + 1` assertion remain. The case with 15 extra subjects still performs 15 distinct committed profile seeds, producing 16 total subjects. Setup is outside the bounded read worker; there is no bulk commit or deadline increase.

## 6. Complete replacement: seventeenth subject fails closed

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_seventeen_subjects_fail_closed(persona_metadata_runtime: Any) -> None:
    rt = persona_metadata_runtime
    for _ in range(16):
        await _canonical_await(rt.factory, support._accepted_profile(rt))

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            with pytest.raises(ValueError, match="subject_limit"):
                await uow.run_sync(
                    lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
                )
            await uow.rollback()

    await _canonical_await(rt.factory, exercise())
```

The original 16 separate profile commits, exact `ValueError`/`subject_limit` reason and **explicit rollback after catching the selector's failure inside the same original** survive. Do not replace this with a failed outer canonical SQL callback, a different policy denial or a synthetic count.

## Preservation map and finite ROOT gates

| Exact definition | Cases | Retained oracle |
| --- | ---: | --- |
| `test_real_household_totals_do_not_decrypt` | 1 | Two subjects/one active; zero pending/no boundary; decoder tripwire; all three forbidden SQL-column strings absent. |
| `test_foreign_subjects_are_excluded_and_zero_uuid_is_canonical` | 1 | Exact zero UUID and foreign seed SQL; only existing owner plus zero subject returned. |
| `test_selector_returns_exact_detached_snapshot` | 1 | Exact tuple subjects, one existing owner, assertions after actual original close. |
| `test_subject_boundaries` | 2 | Original `[0, 15]`; one or sixteen subjects with exact count expression. |
| `test_seventeen_subjects_fail_closed` | 1 | Seventeen real persisted subjects; actual selector raises exact original failure; explicit rollback follows caught denial. |

- [ ] ROOT first confirms the named source/helper pins and the unchanged fixture/helper contracts, then applies only the import/alias additions and these five complete replacements. No global fixture alias switch or helper retirement.
- [ ] Compare all untouched helper/test bodies against the frozen target. The 16 other test definitions, including action/external-dispatch, raw empty-scope and pure reconstruction coverage, must be unchanged. Keep the legacy fixture alias because 14 remaining definitions / 37 cases still request it after this slice (source arithmetic, not passing evidence).
- [ ] Run current project static/format checks under ROOT's existing controls. There is no missing production behavior to manufacture as a RED; any actual setup/import/semantic failure must be retained and diagnosed.
- [ ] Run only the five exact accepted selectors below, expected to collect six cases. Verify genuine selector/owned-original cleanup with the existing ROOT runtime supervisor; no unrelated legacy native module execution is proposed.
- [ ] Record fresh source/pin/inventory and preservation evidence. This preparation does not claim execution, collected count, pass or native cleanup.

```text
tests/integration/storage/test_owner_overview_snapshots.py::test_real_household_totals_do_not_decrypt
tests/integration/storage/test_owner_overview_snapshots.py::test_foreign_subjects_are_excluded_and_zero_uuid_is_canonical
tests/integration/storage/test_owner_overview_snapshots.py::test_selector_returns_exact_detached_snapshot
tests/integration/storage/test_owner_overview_snapshots.py::test_subject_boundaries
tests/integration/storage/test_owner_overview_snapshots.py::test_seventeen_subjects_fail_closed
```

The source-selected subject query still reads actual stored metadata with `LIMIT 17` and rejects count `>= 17`; the real reconstruction still validates exact detached tuple/UUID/class/bool/count/time shapes. The operation query remains real and untouched even though these subject-only cases contain no pending action graph. This slice neither claims full overview action coverage nor addresses unresolved capture/GateB, native transfer, installed home, VPN or HTTP ownership work.
