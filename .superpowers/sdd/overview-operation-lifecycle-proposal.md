# Overview operation lifecycle migration proposal

Source-only; no Python source edits, imports, static checks, native execution, or test results are claimed. ROOT applies only after review. This artifact does not authorize legacy fixture execution.

## Scope and readiness

Eight original definitions contain exactly thirteen cases: open preparation 1, terminal preparation 1, revoked-session visibility 1, public bound 2, elapsed-open validation 1, internal inspection bound 1, external-pending terminal graphs 5, and actual-writer chronology 1.

The six complete replacements below cover the first seven cases using existing accepted composition. The other two definitions / six cases remain explicit composition decisions in the last section; they are not silently omitted or declared ready. No whole-thirteen migration claim is made.

Initial requested source pin: `556277dbf0e7174b3cd4df5631c55839c03b175ea191a415d4b6cb9dda870e0a`. During this read ROOT applied the separately reviewed operation-corruption changes; refreshed target pin: `9959977bb5d341b9a65127fee5d4568e01ebb77fb5ed4831bc7e6f423feb5354`. These eight target definitions remain unchanged. Replace only the six named decorated definitions below; never replace the whole module or overwrite concurrent corruption changes.

Dependency pins:

- `tests/owner_lockout_support.py`: `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`.
- `tests/integration/storage/test_owner_consent_views.py`: `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`.
- `tests/integration/actions/test_action_repository.py`: `9748322de0ddfdf49574c33f11e962fc98482adea39ceb85e23ac4d695dacb52`.
- `apps/core/src/tuntun_core/services/transactions/mutation_scope.py`: `48384cb2ceda21f626edd479bb97353b1a66eef024c5eecd37f82acc04a3b838`.

## Existing dependencies; no import/helper changes for these six

Use the already imported `owner_original`, `_canonical_await`, `_canonical_sql`, `Any`, `action_repository_facades`, and existing `persona_metadata_runtime` alias. Existing module plugin registration supplies indirect `lockout_case[identity_base]`. Keep the legacy `metadata_runtime` alias and all remaining imports/helpers intact.

Every seed original receives the actual proposal descriptor's `bind(uow)` result before unchanged `_prepared_pair`. No factory registry is reopened; the original actual proposal/preparation writer objects, encryption/provenance, IDs, and timestamps are retained. Read-only originals need no additional facade. No household/owner/session replacement, family qualification, new factory, clock, or cleanup route is introduced.

The revoked-session UPDATE retains one separate committed transaction. Both clone batches retain their full original SQL, generated-column filtering, three UUID calls per cloned pair, executemany values, and separate commits. Canonical callbacks return only None; fetched mappings/rows stay callback-local. The actual synchronous UOW forwards executemany list parameters unchanged to SQLAlchemy (unit_of_work.py::exec_driver_sql); this does not use a raw connection escape.

Each test has one tracked outer exercise; canonical SQL does not create a nested tracked worker. Existing ten-second worker/settlement deadlines are unchanged. The original single 128/129-row seed transaction and 4095-row clone batch are not subdivided, downsampled, or given extra time. Their full-cost runtime remains a ROOT verification risk, not a source assertion of success.

## Six complete decorated replacements

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_open_preparation_counts_until_exact_expiry(persona_metadata_runtime) -> None:
    rt = persona_metadata_runtime

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            _, prepared = await _prepared_pair(rt, uow, 1)
            await uow.commit()
        async with owner_original(rt.factory) as uow:
            before = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            exact = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, prepared.expires_at)
            )
            await uow.rollback()
        before_snapshot = overview_snapshot_from_data(before)
        exact_snapshot = overview_snapshot_from_data(exact)
        assert before_snapshot.pending_operation_count == 1
        assert before_snapshot.next_operation_change_at == prepared.expires_at
        assert exact_snapshot.pending_operation_count == 0
        assert exact_snapshot.next_operation_change_at is None

    await _canonical_await(rt.factory, exercise())
```

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_terminal_preparation_is_excluded(persona_metadata_runtime) -> None:
    rt = persona_metadata_runtime

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            _, prepared = await _prepared_pair(rt, uow, 1)
            await uow.commit()
        async with owner_original(rt.factory) as uow:
            assert (
                await uow.prepared_mutations.expire_stale_in_uow(
                    now=prepared.expires_at, limit=10
                )
                == 1
            )
            await uow.commit()
        async with owner_original(rt.factory) as uow:
            data = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, prepared.expires_at)
            )
            await uow.rollback()
        assert overview_snapshot_from_data(data).pending_operation_count == 0

    await _canonical_await(rt.factory, exercise())
```

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_old_revoked_session_operation_remains_visible(persona_metadata_runtime) -> None:
    rt = persona_metadata_runtime

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            await _prepared_pair(rt, uow, 1)
            await uow.commit()

        def revoke_session(connection: Any) -> None:
            connection.exec_driver_sql(
                "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
                (
                    utc_storage(rt.clock.now()),
                    str(rt.context.principal.admin_session_id),
                ),
            )

        await _canonical_sql(rt.factory, revoke_session, commit=True)
        async with owner_original(rt.factory) as uow:
            data = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            await uow.rollback()
        assert overview_snapshot_from_data(data).pending_operation_count == 1

    await _canonical_await(rt.factory, exercise())
```

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("count", [128, 129])
async def test_pending_operation_public_bound(persona_metadata_runtime, count: int) -> None:
    rt = persona_metadata_runtime

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            for sequence in range(count):
                await _prepared_pair(rt, uow, sequence)
            await uow.commit()
        async with owner_original(rt.factory) as uow:
            if count == 129:
                with pytest.raises(ValueError, match="pending_limit"):
                    await uow.run_sync(
                        lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
                    )
            else:
                data = await uow.run_sync(
                    lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
                )
                assert overview_snapshot_from_data(data).pending_operation_count == 128
            await uow.rollback()

    await _canonical_await(rt.factory, exercise())
```

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_elapsed_open_rows_are_validated_but_not_counted(persona_metadata_runtime) -> None:
    rt = persona_metadata_runtime

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            for sequence in range(129):
                await _prepared_pair(rt, uow, sequence)
            await uow.commit()
        observed = rt.clock.now() + timedelta(minutes=5)
        async with owner_original(rt.factory) as uow:
            data = await uow.run_sync(lambda tx: select_owner_overview(tx, rt.household, observed))
            await uow.rollback()
        result = overview_snapshot_from_data(data)
        assert result.pending_operation_count == 0
        assert result.next_operation_change_at is None

    await _canonical_await(rt.factory, exercise())
```

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_internal_inspection_boundary_is_4096_not_public_pending_bound(
    persona_metadata_runtime,
) -> None:
    rt = persona_metadata_runtime

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            uow.action_proposals = action_repository_facades()["action_proposals"].bind(uow)
            proposal, prepared = await _prepared_pair(rt, uow, 1)
            await uow.commit()

        async def clone_rows(count: int) -> None:
            def insert_clones(connection: Any) -> None:
                proposal_row = dict(
                    connection.exec_driver_sql(
                        "SELECT * FROM action_proposals WHERE id=?",
                        (str(proposal.proposal_id),),
                    )
                    .mappings()
                    .one()
                )
                prepared_row = dict(
                    connection.exec_driver_sql(
                        "SELECT * FROM prepared_mutations WHERE id=?", (str(prepared.id),)
                    )
                    .mappings()
                    .one()
                )
                proposal_writable = {
                    row[1]
                    for row in connection.exec_driver_sql("PRAGMA table_xinfo(action_proposals)")
                    if row[6] == 0
                }
                prepared_writable = {
                    row[1]
                    for row in connection.exec_driver_sql("PRAGMA table_xinfo(prepared_mutations)")
                    if row[6] == 0
                }
                proposal_columns = tuple(
                    column for column in proposal_row if column in proposal_writable
                )
                prepared_columns = tuple(
                    column for column in prepared_row if column in prepared_writable
                )
                proposal_values: list[tuple[object, ...]] = []
                prepared_values: list[tuple[object, ...]] = []
                for _ in range(count):
                    proposal_id, prepared_id, idempotency_key = uuid4(), uuid4(), uuid4()
                    proposal_copy = proposal_row | {
                        "id": str(proposal_id),
                        "idempotency_key": str(idempotency_key),
                    }
                    prepared_copy = prepared_row | {
                        "id": str(prepared_id),
                        "proposal_id": str(proposal_id),
                        "idempotency_key": str(idempotency_key),
                    }
                    proposal_values.append(
                        tuple(proposal_copy[column] for column in proposal_columns)
                    )
                    prepared_values.append(
                        tuple(prepared_copy[column] for column in prepared_columns)
                    )
                connection.exec_driver_sql(
                    f"INSERT INTO action_proposals ({','.join(proposal_columns)}) "
                    f"VALUES ({','.join('?' for _ in proposal_columns)})",
                    proposal_values,
                )
                connection.exec_driver_sql(
                    f"INSERT INTO prepared_mutations ({','.join(prepared_columns)}) "
                    f"VALUES ({','.join('?' for _ in prepared_columns)})",
                    prepared_values,
                )

            await _canonical_sql(rt.factory, insert_clones, commit=True)

        await clone_rows(4095)
        async with owner_original(rt.factory) as uow:
            bounded = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, prepared.expires_at)
            )
            await uow.rollback()
        assert overview_snapshot_from_data(bounded).pending_operation_count == 0
        await clone_rows(1)
        async with owner_original(rt.factory) as uow:
            with pytest.raises(ValueError, match="inspection_limit"):
                await uow.run_sync(
                    lambda tx: select_owner_overview(tx, rt.household, prepared.expires_at)
                )
            await uow.rollback()

    await _canonical_await(rt.factory, exercise())
```

## Remaining two definitions / six cases: explicit seams

### External pending, all five original terminal graphs

The old body calls `_claim_factory(rt.engine)`, which allocates a second accounting factory, a separate test clock, real LocalAuthenticationService, and proposal/receipt/claim repository registrations; its finally closes that second factory. Merely replacing its fixture argument cannot retain this ownership. Accepted metadata runtime exposes no engine attribute and its sole existing factory registration is already closed.

The real dependency chain must stay: canonical format-0 `_prepared_pair` → actual confirmation challenge/verification/consume → actual claim authority (proposal decryption, current subject/generation, exact binding, stored consumed grant, temporal boundary) → actual claim repository → prepared external-pending transition. All five branches retain the real mark-sent/dispose paths, exact expected terminal states, real profile deletion closure, empty legacy-event history, and actual receipt/claim completion checks. The executed branch additionally keeps the second preparation, stale-expiry count exactly one, second real receipt, two mismatched-receipt UPDATEs in one commit, and `external_completion_invalid` denial. None may be replaced with a fabricated grant, AuthContext, claim row, receipt, or recovery denial.

Candidate requiring ROOT decision:

1. Use `rt.base.services.authentication` (the real existing same-factory, same-clock authentication service).
2. Build the actual existing `_proposal_authority_service(rt.factory, rt.clock, authentication)`; build actual proposal, receipt, and claim facade descriptors using the original test authenticator constructors, not guessed accepted-key substitutes. The existing `test_action_repository._claim_authenticator` and `_receipt_authenticator` use the same original receipt-root bytes/key ID.
3. Bind these real descriptors directly onto each explicit `owner_original(rt.factory)` needed by the original body. In particular, claim authority reads proposal/profile/grant state from that same original. No registry mutation or new native owner is needed for these explicit originals.
4. Replace the legacy `_confirmed_consumed_grant` composition with the same actual start → verify(CONFIRM) → consume/commit sequence over existing authentication. Use its exact candidate binding and requested CONFIRMED assurance. The old helper hardcodes response `occurred_at` to September 4 and its new private clock also starts September 4; accepted metadata clock starts September 5. A same-clock adaptation must be explicit: sample `rt.clock.now()` for response and actual issuance/consumption. This preserves sequence, binding, HMAC/current-authority checks, and all relative subsequent times, but not the old two-clock absolute grant timestamps. It must not be called byte-identical timing.
5. Real start/verify open observed factory originals themselves inside the tracked exercise; consume uses an explicit owned original and original commit. Keep every later transaction boundary and SQL argument; materialize the legacy-evidence query as tuple-of-tuples inside its canonical callback.
6. Remove only the local second-factory close once the route is approved; accepted fixture remains sole lifetime owner.

This candidate has no new production API need, but requires a reviewed complete test-local composition and the explicit same-clock timing decision before those five cases can be called ready. No such code is included/applied here yet. `require_consumed_context_in_uow` checks real persisted subject/grant/binding; claim temporal validation compares stored consumption against stored expiry and verifies consumption no later than claim time. Do not describe a manufactured assurance as genuine WebAuthn or family qualification.

### Actual-writer chronology singleton

The original `MutationCoordinator.prepare` invokes `self._uow_factory.open()` internally (mutations.py::_prepare_locked), and `ActionProposalService.stage_in_uow` requires that internally opened original's `action_proposals`. Attaching the descriptor to a preceding setup original cannot supply this different original. `AtomicMutationScope(rt.factory)` internally calls the factory and activates real task/factory-bound MutationScopeAuthority; late registration is forbidden and monkeypatching the factory is not a reviewed equivalent.

Candidate requiring ROOT decision: a narrow test-local scope-port adapter owning **the existing real** `AtomicMutationScope(rt.factory)`. Its async `open` delegates `async with real_scope.open() as uow`, binds the real proposal descriptor to that exact returned original, then yields it. Its `require_active_uow` delegates unchanged to the real scope. It allocates no factory/native owner; original activation, exact task/factory identity, context clearing, commit/rollback, and terminal ownership remain the real scope's behavior. This is nevertheless a new explicit test-only composition adapter, not the already-approved seed-original attachment. ROOT must approve its exact implementation and current coordinator port contract before a complete replacement is application-ready.

Any eventual replacement must keep: original crypto/provenance keys; real source-receipt issue/commit and original source evidence object; exact commitment/mapped mutation; actual delegated current reader authority; real coordinator; `_AdvancingProposals` advancing the same clock exactly one second at stage; prepared/actual proposal chronology readback materialized to tuple within a canonical callback; both strict timestamp inequalities; pending count 1 before the exact prepared-expiry clock advance and 0 after; explicit read rollbacks. No pre-staged proposal or direct prepared-row substitute proves this real-writer oracle.

## Verification boundary

ROOT may run the seven supported cases only under the existing accepted fixture/native custody process, with coherent source application (no artificial missing-helper RED). Before application, ROOT should independently compare original decorators, assertions, raises, SQL/parameters, and commit/rollback sequence. All surrounding definitions remain byte-identical, including the two separately implemented corruption tests and all six still-unresolved cases above. The complete requested obligation remains 8 definitions / 13 cases, not a claimed seven-case replacement for thirteen.

