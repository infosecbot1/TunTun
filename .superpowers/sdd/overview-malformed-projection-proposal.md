# Overview malformed projections — three definitions / seventeen cases

Status: SOURCE-ONLY proposal, not applied or executed. Only the three complete replacements below are proposed. No Python/import/static/test/native/Git/network operation or source edit was performed by this author. ROOT owns application and all execution.

## Frozen originals and scope

Current application baseline: `tests/integration/storage/test_owner_overview_snapshots.py`, SHA-256 `9959977bb5d341b9a65127fee5d4568e01ebb77fb5ed4831bc7e6f423feb5354` (50,610 characters), independently read and hashed in 725238 after ROOT's separate operation-corruption migration. Earlier original ancestry was `556277dbf0e7174b3cd4df5631c55839c03b175ea191a415d4b6cb9dda870e0a` (49,324 characters). A read-only JavaScript comparison confirms all three target bodies remain byte-identical across those versions. Apply only these named replacements; preserve the two newly migrated neighboring definitions and every other definition/helper. Do not restore the whole original file.

| Exact definition | Original cases | Preserved oracle |
| --- | ---: | --- |
| `test_corrupt_subject_metadata_fails_closed_and_restores_constraints` | 1 | Actual SQL `active=2`, real selector raises `ValueError` matching `integer_invalid`, rollback and connection-local constraint restoration |
| `test_subject_projection_rejects_malformed_metadata` | 6 | Exact six original field/value pairs, real persisted owner projection, actual `_subject` raises `ValueError` |
| `test_operation_projection_rejects_broken_bindings_and_state` | 10 | Exact ten original field/value pairs, actual persisted proposal/preparation join, actual `_operation_expiry` raises `ValueError` |

Total: three definitions, seventeen cases. Existing plugin, accepted fixture alias, `Any`, action descriptor, `owner_original`, `_canonical_await`, `_canonical_sql`, `_prepared_pair`, and selector imports are reused unchanged. No profile needs adding: all original subject reads/corruption target the existing owner. No additional helper, fixture, production service, native owner, engine, factory, timeout or closer is proposed. The legacy alias remains for unrelated consumers.

## Custody and source-grounded choices

The actual accepted alias is `support.persona_metadata_runtime`, which aliases `test_owner_consent_views.metadata_runtime`. That fixture uses the one `identity_base` factory/clock/keys/custody and seeds a distinct synthetic current admin session tied to its exact real active credential, then checks the actual current-owner authority. It does not issue WebAuthn, acquire family qualification, or replace the genuine recovery session. The selected tests continue to be metadata/projection tests, not authentication-ceremony evidence.

The first test intentionally uses the existing `owner_sync_connection(rt.base.custody)` route. This is a synchronous observed connection on the same accepted engine, **not an async original** or invented transaction outcome. Existing entry/exit observation gates prove earlier originals and native allocations released. Its default mode does not begin an explicit transaction on entry. The entire original connection window remains synchronous with no await: `ignore_check_constraints=ON`, update, real selector rejection, `connection.rollback()`, then `finally` sets `ignore_check_constraints=OFF`. This keeps restoration on that same connection after rollback. An async original becomes finished after its rollback, so moving the final PRAGMA onto that original would use an invalid API; substituting another original would not retain the original connection-local restoration window. This is the same existing observed-connection seam ROOT approved for the neighboring corruption tests, with no new resource owner or cleanup mechanism.

The other two cases need no raw-connection exception. A local synchronous callback materializes exactly the original `dict(...mappings().one())` inside `_canonical_sql`. Only an exact built-in dictionary of strings, integers and `None` crosses `run_sync`; no Row/RowMapping, result/cursor, connection or callback escapes. `_canonical_sql` rolls back and exits that read original before returning. The original `row[field] = value` and pure real projection validator then run after that read window, as before. Each test has one tracked `_canonical_await` exercise; `_canonical_sql` does not spawn a nested worker.

The ten-case operation test first binds only `action_repository_facades()["action_proposals"].bind(uow)` to the exact owned original, then calls unchanged `_prepared_pair` and commits. This is the real existing descriptor/repository used by normal original binding, not a new facade registry, factory, proxy, raw SQL substitute or authorization success mock. Its actual proposal/preparation writers, encrypted/signed synthetic fields, UUID allocation order and original sequence `1` remain unchanged. The later read uses a separate owned original only after the seed original's actual commit and release. This is the same narrow descriptor attachment already reviewed for the neighboring accepted operation tests; closed factory registration is never reopened.

No `foreign_keys` toggles exist in these three original definitions. None are added or removed; the separate neighboring FK corruption tests remain untouched. The first original has no post-restoration `PRAGMA` assertion; preserve its exact existing finally rather than adding or substituting a different oracle. Broad `ValueError` in the two projection tests stays broad; it is not replaced by an easier permission/shape failure.

## Imports

No import changes are required or proposed on the pinned current baseline. ROOT's preceding migration already added `owner_sync_connection` alongside `owner_original`; all other referenced imports and aliases already exist.

## Complete replacements

### Constraint restoration singleton

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_corrupt_subject_metadata_fails_closed_and_restores_constraints(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    with owner_sync_connection(rt.base.custody) as connection:
        connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        try:
            connection.exec_driver_sql("UPDATE subjects SET active=2 WHERE id=?", (str(rt.owner),))
            with pytest.raises(ValueError, match="integer_invalid"):
                select_owner_overview(connection, rt.household, rt.clock.now())
            connection.rollback()
        finally:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
```

### Subject projection six-case matrix

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "00000000-0000-4000-8000-00000000ABCD"),
        ("profile_class", "guest"),
        ("active", "1"),
        ("created_at", "not-a-time"),
        ("updated_at", "9999-01-01T00:00:00.000000Z"),
        ("revoked_at", support.auth._NOW.strftime("%Y-%m-%dT%H:%M:%S.000000Z")),
    ],
)
async def test_subject_projection_rejects_malformed_metadata(
    persona_metadata_runtime: Any, field: str, value: object
) -> None:
    rt = persona_metadata_runtime

    def read_row(connection: Any) -> dict[str, object]:
        return dict(
            connection.exec_driver_sql(
                "SELECT id,household_id,profile_class,active,revoked_at,created_at,updated_at "
                "FROM subjects WHERE id=?",
                (str(rt.owner),),
            )
            .mappings()
            .one()
        )

    async def exercise() -> None:
        row = await _canonical_sql(rt.factory, read_row)
        row[field] = value
        with pytest.raises(ValueError):
            snapshots._subject(row, rt.household, rt.clock.now())

    await _canonical_await(rt.factory, exercise())
```

### Operation projection ten-case matrix

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("p_id", None),
        ("s_id", None),
        ("p_origin", "local"),
        ("p_session_id", str(uuid4())),
        ("p_admin_session_id", str(uuid4())),
        ("p_idempotency_key", str(uuid4())),
        ("p_subject_id", str(uuid4())),
        ("p_household_id", str(uuid4())),
        ("pm_state", "unknown"),
        ("pm_expires_at", "not-a-time"),
    ],
)
async def test_operation_projection_rejects_broken_bindings_and_state(
    persona_metadata_runtime: Any, field: str, value: object
) -> None:
    rt = persona_metadata_runtime

    def read_row(connection: Any) -> dict[str, object]:
        return dict(
            connection.exec_driver_sql(
                snapshots._OPERATION_QUERY, (str(rt.household), str(rt.household))
            )
            .mappings()
            .one()
        )

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            await _prepared_pair(rt, uow, 1)
            await uow.commit()
        assert uow.transaction_outcome.state == "committed"
        assert uow.transaction_outcome.exit_complete and uow.terminal_release_complete
        row = await _canonical_sql(rt.factory, read_row)
        row[field] = value
        with pytest.raises(ValueError):
            snapshots._operation_expiry(row, rt.household, rt.clock.now())

    await _canonical_await(rt.factory, exercise())
```

## Preservation map and finite ROOT validation

Keep the complete original matrix decorators unchanged, adding only the per-test one-value indirect phase. The uppercase noncanonical UUID, forbidden `guest`, string `"1"`, invalid/future times, revoked timestamp expression, both missing joined IDs, local origin, five independently generated mismatching UUID values, unknown state and invalid expiry remain byte-for-byte expressions. Do not replace malformed row values with invalid `OverviewSnapshot` reconstruction inputs; actual `_subject` / `_operation_expiry` remain the target.

The singleton's complete ON/update/raises/rollback/finally/OFF block is unchanged beneath the outer connection helper. Its actual selector still observes stored `active=2`; it does not fail at an earlier authorization or INSERT/UPDATE constraint check. The projection callbacks retain the exact SELECT/parameters/`.mappings().one()` and original materialization; operation seeding remains one genuine commit before a distinct read/rollback, then row-only mutation. The only new assertions confirm that actual seed commit and release completed; they do not substitute for any original rejection.

Exact finite selectors (17 cases total):

```text
tests/integration/storage/test_owner_overview_snapshots.py::test_corrupt_subject_metadata_fails_closed_and_restores_constraints
tests/integration/storage/test_owner_overview_snapshots.py::test_subject_projection_rejects_malformed_metadata
tests/integration/storage/test_owner_overview_snapshots.py::test_operation_projection_rejects_broken_bindings_and_state
```

ROOT should retain its actual current successor before applying, independently review this proposal, reconstruct the whole result with only these three definitions changed, and preserve the neighboring approved migration. Use the existing supervised accepted runtime and actual saved terminal evidence; no legacy native selection, new lifetime, intentional missing-helper/API RED, or artificial product failure is proposed. Real setup/selector/runtime failures must remain evidence, not be converted into earlier denials or cleanup workarounds. A later containing compatibility selection may overlap the focused 17; do not add overlap to totals. No runtime acceptance or full-snapshot-module migration is claimed here.

Read-only comparison of the final code blocks also confirms the complete original constraint-corruption window is byte-identical beneath the outer helper, both original matrix decorators are byte-identical after excluding the one-value phase mark, and the original broad projection rejection calls remain unchanged. This source comparison is not Python/static/native execution.

## Dependencies read

Source reads included the complete `_prepared_pair` body; original three definitions; `owner_sync_connection` / `owner_original` / `require_owner_observation`; `_canonical_await` / `_canonical_sql`; the actual accepted metadata fixture; the real `_FacadeFactory.bind` and `action_repository_facades`; built-in result snapshotting; and complete `_subject`, `_operation_expiry`, `select_owner_overview` and reconstruction code.

| Relevant source | SHA-256 |
| --- | --- |
| current snapshot test application baseline | `9959977bb5d341b9a65127fee5d4568e01ebb77fb5ed4831bc7e6f423feb5354` |
| metadata helpers/alias | `279000366f39aea141c50f7c8c97b6d3337d24fa7b2f6634ea61a24d89af5f1d` |
| custody helpers | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| lockout support | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| actual overview selector/projections | `639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f` |
| real action descriptor/repositories | `e4bdf2231736d36be9f5a4372d19add93cf14d97caad121624ec651a8ee373a5` |

No constructor, shared seed helper, factory registration policy, source/record validity rule, authentication authority, accepted fixture finalizer or installed state is changed by this proposal.
