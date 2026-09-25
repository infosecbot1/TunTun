# Persistent Receipt Capture Implementation Plan

> ROOT integration correction (2026-09-24): receipt prerequisite allocation and
> forwarding must also follow `search-capture-series-custody-correction.md`
> (SHA-256 `3486d4b1c2b02bbbdc1b79a48b060cb8289654eb8de5111d9c30dba3973bc825`).
> Its explicit retained-before-entry factory plumbing supersedes the unqualified
> prerequisite calls in section 2 below; it does not narrow the custody contract.
> The independent series helper still requires its own red/green qualification
> before receipt callers or that prerequisite plumbing are activated.

> **For agentic workers:** Implementation remains with ROOT. This is source-only
> proposal material; no runtime, Python edits, migration activation, or Git action
> was performed by its author. Review and execute in the enclosing durable task.

**Goal:** Convert the six real-receipt bridge transaction tests to genuine subject
capture using one source/provider/manager/tracker across at most five turns.

**Architecture:** Add an independent synchronous `SearchCaptureSeries` alongside
the qualified standalone helper. Fresh per-turn custody owns each admission,
profile, context, originals and finish task. Receipt operations continue using
their original real SQL repositories; isolated probe completion advances only
the bridge cursor and never establishes durable cleanup.

**Tech Stack:** Existing Python asyncio, SQLCipher unit of work, pytest fixtures,
production session manager/coordinator/context provider, existing synthetic
upstream identity/persona and unrelated safety/budget ports.

## Global constraints

- Preserve every existing byte of the standalone capture API and its 26 support
  cases; append the following separate implementation, without factoring it.
- No manual tracker admission/retirement, source reset, copied context, repaired
  SQL, acknowledged-permit reset, successful-cleanup fabrication or error clearing.
- The database factory, engine, pool, process lease and process epoch remain the
  existing retained originals. One series retains at most five turns.
- Setup and cleanup errors are sticky database holds. Completed actual finish
  tasks remain in `additional_cleanup_tasks`; no caller task is stored.
- Receipt originals are retained before entry. Setup originals stay separate
  from receipt operation counts. Mechanics-only `_owner`, `_deciding_cursor`,
  `_apply_candidate`, `_admit_replacement`, and `_ScriptedCleanup` stay unchanged.
- These bodies are not runtime evidence. Production and shared-owner integration
  dependencies and focused gates are listed at the end.

## 1. Append to `tests/fixtures/search_subject_capture.py`

The existing imports supply everything used below. The original helper and its
custody collection are not modified. Synchronous construction performs no
admission or context capture and retains the new roots before any asynchronous
entry. The two adapter objects remain stable; only their selection of the actual
manager's current turn changes. Prior immutable snapshots are never mutated.

```python
@dataclass(eq=False)
class SearchCaptureTurn:
    admission: SessionAdmission
    setup_originals: list = field(default_factory=list)
    adult: Profile | None = None
    context: ProviderTurnContext | None = None
    subject: SearchSubjectSnapshot | None = None
    record: _Record | None = None
    opened: bool = False
    body_released: bool = False
    session_finished: bool = False
    finish_task: asyncio.Task[None] | None = None
    setup_error: BaseException | None = None
    cleanup_errors: list[BaseException] = field(default_factory=list)
    identity_calls: int = 0
    projection_calls: int = 0


_CAPTURE_SERIES_CUSTODY: list[SearchCaptureSeries] = []


class _SeriesIdentity:
    def __init__(self, series):
        self.series = series

    async def require_current_for_turn(self, turn_id):
        turn = self.series._selected_turn()
        assert turn.admission.turn_id == turn_id and turn.adult is not None
        turn.identity_calls += 1
        return IdentityDecision(
            status=IdentityStatus.VERIFIED,
            subject_id=turn.adult.id,
            reason_code="synthetic-upstream-identity-for-sql-capture-fixture",
            expires_at=self.series.clock.now() + timedelta(minutes=5),
        )


class _SeriesProfiles:
    def __init__(self, series):
        self.series = series

    async def get_persona_projection(self, household_id, subject_id, observed_at):
        turn = self.series._selected_turn()
        assert turn.adult is not None
        reader = _NeutralProfiles(
            self.series.database.factory,
            self.series.keys,
            turn.setup_originals,
            turn.adult,
        )
        result = await reader.get_persona_projection(household_id, subject_id, observed_at)
        assert reader.calls == 1
        turn.projection_calls += 1
        return result


async def _finish_series_turn(series, turn):
    assert await series.sessions.finish(turn.admission.turn_id)
    if not turn.admission.one_turn_context:
        assert await series.sessions.end_context_session(turn.admission.context_session_id)
    assert series.sessions.active is None
    assert series.sessions.inflight_operation_count == 0


class SearchCaptureSeries:
    def __init__(self, *, database, clock, bridge, tracker, originals):
        assert type(database.factory) is AsyncUnitOfWorkFactory
        assert type(bridge) is _SearchStatusBridge and bridge.clock is clock
        assert type(tracker) is PrivacyOperationTracker
        assert bridge._slot is None and bridge._subject_preparation is None
        assert bridge._subject_source is None
        self.database, self.clock, self.bridge = database, clock, bridge
        self.tracker, self.originals = tracker, originals
        self.turns: list[SearchCaptureTurn] = []
        self.current: SearchCaptureTurn | None = None
        self.closed = False
        self.keys = task1_test_identity_keys()
        privacy = tracker.authority
        if privacy is None:
            privacy = PrivacyAuthorityStore(bridge.process_epoch)
            privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
        else:
            assert type(privacy) is PrivacyAuthorityStore
            assert privacy.state_snapshot().process_epoch == bridge.process_epoch
            privacy.require_open()
        self.source_privacy = privacy
        self.sessions = SessionManager(
            TurnCoordinator(
                _Budget(), _Reachy(), clock,
                privacy_authority=tracker.authority, operations=tracker,
            )
        )
        self.identity, self.profiles = _SeriesIdentity(self), _SeriesProfiles(self)
        _CAPTURE_SERIES_CUSTODY.append(self)
        try:
            self.source = _ProductionSearchTurnAuthorityProvider(
                sessions=self.sessions,
                identity=self.identity,
                profiles=self.profiles,
                uow_factory=database.factory,
                privacy_authority=privacy,
                consent_evidence=_UnusedSourceConsent(),
                clock=clock,
                status=bridge,
            )
            bridge._configure_subject_source(self.source)
            self.provider = PersonalizedTurnContextProvider(
                self.sessions, self.identity, self.profiles,
                SessionLanguageRegistry(),
                ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
                clock, search_subjects=self.source,
            )
            self.sessions.register_session_ended_handler(self.provider.on_session_ended)
        except BaseException as error:
            database.additional_cleanup_errors.append(error)
            raise

    def _require_turn(self, turn):
        if (
            self.closed or type(turn) is not SearchCaptureTurn
            or not any(item is turn for item in self.turns)
            or self.current is not turn or turn.session_finished
        ):
            raise RuntimeError("search_capture_series_wrong_or_closed_turn")

    def _selected_turn(self):
        turn = self.current
        self._require_turn(turn)
        assert turn is not None and turn.opened
        assert self.sessions.active is turn.admission
        return turn

    def _require_originals_drained(self):
        factory = self.database.factory
        if (
            factory.terminal_cleanup_quarantined
            or factory._active_owner is not None
            or factory._transaction_lock.locked()
            or any(not original.terminal_release_complete for original in self.originals)
            or any(
                not original.terminal_release_complete
                for turn in self.turns for original in turn.setup_originals
            )
        ):
            raise RuntimeError("search_capture_fixture_original_pending")

    async def open_turn(self, admission):
        if self.closed:
            raise RuntimeError("search_capture_series_closed")
        if len(self.turns) >= 5:
            raise RuntimeError("search_capture_series_turn_limit")
        if self.database.additional_cleanup_errors:
            raise RuntimeError("search_capture_series_cleanup_held")
        assert type(admission) is SessionAdmission
        assert not admission.one_turn_context or admission.context_session_id == admission.turn_id
        if self.current is not None and not self.current.session_finished:
            raise RuntimeError("search_capture_series_turn_open")
        assert self.sessions.active is None
        assert all(
            old.admission.turn_id != admission.turn_id
            and old.admission.context_session_id != admission.context_session_id
            for old in self.turns
        )
        self._require_originals_drained()
        turn = SearchCaptureTurn(admission)
        self.turns.append(turn)
        self.current = turn
        try:
            async with asyncio.timeout(10):
                now, subject_id = self.clock.now(), uuid4()
                crypto = ProfileCrypto(
                    self.keys.profile.root_key, key_id=self.keys.profile.key_id
                )
                turn.adult = Profile(
                    id=subject_id, household_id=admission.household_id,
                    guardian_id=None, guardian_generation=0,
                    profile_class=ProfileClass.ADULT,
                    encrypted_display_label=crypto.seal_display_label(
                        admission.household_id, subject_id, 1, "Synthetic search adult"
                    ),
                    encrypted_persona_traits=None, current_consent_receipt_ids=(),
                    active=True, authority_generation=1, version=1,
                    next_reenrollment_reminder_at=None,
                    created_at=now, updated_at=now, revoked_at=None,
                )
                original = self.database.factory()
                turn.setup_originals.append(original)
                async with original:
                    def ensure_household(tx):
                        present = tx.exec_driver_sql(
                            "SELECT id FROM households WHERE id=?",
                            (str(admission.household_id),),
                        ).scalar_one_or_none()
                        if present is None:
                            assert tx.exec_driver_sql(
                                "INSERT INTO households("
                                "id,display_label_ciphertext,timezone,created_at) VALUES(?,?,?,?)",
                                (str(admission.household_id), b"synthetic-household-label",
                                 "Asia/Singapore", utc_storage(now)),
                            ).rowcount == 1
                        else:
                            assert present == str(admission.household_id)

                    await original.run_sync(ensure_household)
                    repository = SqlProfileRepository(
                        original, PrivateCommitmentService(self.keys.audit_payload)
                    )
                    await repository.insert(turn.adult)
                    assert await repository.get_scoped(
                        turn.adult.household_id, turn.adult.id
                    ) == turn.adult
                    await original.commit()
                assert original.terminal_release_complete
                assert original.transaction_outcome.state == "committed"
                opened = await self.sessions.open(
                    admission.household_id, admission.turn_id,
                    context_session_id=None if admission.one_turn_context
                    else admission.context_session_id,
                )
                assert opened == admission
                turn.admission = opened
                turn.opened = True
                return turn
        except BaseException as error:
            turn.setup_error = error
            self.database.additional_cleanup_errors.append(error)
            raise

    async def prepare_context(self, turn):
        self._require_turn(turn)
        assert turn.opened and self.sessions.active is turn.admission
        if turn.setup_error is not None or turn.context is not None or turn.record is not None:
            raise RuntimeError("search_capture_series_context_unavailable")
        self._require_originals_drained()
        # Expected predecessor refusal occurs before SQL or context preparation.
        # No fixture error is recorded for this intentional ordering denial.
        slot = self.bridge._slot
        if slot is not None and (
            not slot.retired or slot.route_removal is not None
            or (slot.attempt is not None and slot.attempt.original is not None)
        ):
            raise PermissionError("search_capture_series_predecessor_pending")
        assert self.bridge._subject_source is self.source
        try:
            async with asyncio.timeout(10):
                context = await self.provider.prepare(
                    turn.admission.turn_id, TranscribedTurn("Synthetic fixture query", "en")
                )
                subject = self.bridge._subject_for_context(turn.admission.turn_id, context)
                assert turn.adult is not None and subject is not None
                assert subject.subject_id == turn.adult.id
                assert subject.subject_authority_generation == turn.adult.authority_generation
                assert subject.profile_class is ProfileClass.ADULT
                assert subject.household_id == turn.admission.household_id
                assert subject.context_session_id == turn.admission.context_session_id
                assert turn.identity_calls == turn.projection_calls == 1
                assert all(old.context is not context for old in self.turns if old is not turn)
                turn.context, turn.subject = context, subject
                return context
        except BaseException as error:
            turn.setup_error = error
            self.database.additional_cleanup_errors.append(error)
            raise

    async def finish_turn(self, turn, *, record, primary=None):
        # Caller misuse is rejected without modifying another turn's custody.
        self._require_turn(turn)
        try:
            if not turn.opened or turn.setup_error is not None:
                raise RuntimeError("search_capture_fixture_setup_unproven")
            assert record is turn.record
            self._require_originals_drained()
            if record is not None:
                assert record.admission == turn.admission
                slot = record.status
                if slot is not None and (
                    slot.route_removal is not None
                    or (slot.attempt is not None and slot.attempt.original is not None)
                ):
                    raise RuntimeError("search_capture_fixture_status_original_pending")
            if not turn.body_released:
                self.provider.on_turn_ended(turn.admission.turn_id)
                if record is not None and record.lease is not None:
                    record.lease.finish_body()
                turn.body_released = True
            if turn.finish_task is None:
                coroutine = _finish_series_turn(self, turn)
                try:
                    turn.finish_task = asyncio.create_task(coroutine)
                except BaseException:
                    with suppress(BaseException):
                        coroutine.close()
                    raise
                self.database.additional_cleanup_tasks.append(turn.finish_task)
            done, _ = await asyncio.wait({turn.finish_task}, timeout=10)
            if turn.finish_task not in done:
                raise RuntimeError("search_capture_fixture_finish_pending")
            turn.finish_task.result()
            turn.session_finished = True
        except BaseException as error:
            turn.cleanup_errors.append(error)
            self.database.additional_cleanup_errors.append(error)
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(
                    primary, f"Search capture series custody retained: {type(error).__name__}"
                )

    async def close(self, primary=None):
        if self.closed:
            return
        turn = self.current
        if turn is not None and not turn.session_finished:
            await self.finish_turn(turn, record=turn.record, primary=primary)
        if self.database.additional_cleanup_errors:
            if primary is None:
                raise RuntimeError("search_capture_series_cleanup_held")
            with suppress(BaseException):
                BaseException.add_note(primary, "Search capture series roots remain held.")
            return
        assert all(
            item.session_finished and item.finish_task is not None
            and item.finish_task.done() and not item.finish_task.cancelled()
            and item.finish_task.exception() is None
            for item in self.turns
        )
        assert self.sessions.active is None and self.sessions.inflight_operation_count == 0
        self.closed = True
        _CAPTURE_SERIES_CUSTODY.remove(self)
```

## 2. Receipt infrastructure in `tests/integration/search/test_search_status_bridge_transactions.py`

Add `asynccontextmanager` to the existing contextlib import, and add
`from tests.fixtures.search_subject_capture import SearchCaptureSeries, SearchCaptureTurn`.
Replace `_ReceiptDependencies` and `_receipt_owner` with these bodies. The latter
is entered inline by each test, never by an async fixture task. The weak-owner
test deliberately constructs it without admitting or preparing a turn.

```python
@dataclass(eq=False)
class _ReceiptDependencies:
    original_factory: Any
    repository: Any
    evidence: Any
    originals: list[Any]
    series: SearchCaptureSeries
    turn: SearchCaptureTurn | None = None


@asynccontextmanager
async def _receipt_owner(database, *, open_first=True):
    from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
    from tuntun_core.services.budget.evidence import BudgetEvidenceService

    clock = FakeClock(NOW)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease, factory=database.factory,
            database=database.path, epoch=database.process_epoch,
        )
    )
    status = bridge._worker_facet()
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    repository = SqlSearchStatusRepository(budget_evidence=evidence, clock=clock, status=status)
    originals = []

    def original_factory():
        original = database.factory()
        originals.append(original)
        return original

    tracker = PrivacyOperationTracker(None, max_turns=2)
    series = SearchCaptureSeries(
        database=database, clock=clock, bridge=bridge, tracker=tracker, originals=originals
    )
    dependencies = _ReceiptDependencies(original_factory, repository, evidence, originals, series)
    admission = SessionAdmission(
        uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False
    )

    def resolve(turn_id):
        active = series.sessions.active
        if active is None or active.turn_id != turn_id:
            raise PermissionError("search_admission_mismatch")
        return active

    handoff = _OperationHandoff(
        tracker, resolve, _Resources(), _Resources(), status=bridge,
        uow_factory=original_factory, status_repository=repository,
    )
    primary = None
    try:
        if open_first:
            dependencies.turn = await series.open_turn(admission)
            await series.prepare_context(dependencies.turn)
            admission = dependencies.turn.admission
        yield handoff, bridge, admission, dependencies
    except BaseException as error:
        primary = error
        raise
    finally:
        await series.close(primary=primary)


async def _open_replacement(dependencies, record):
    previous = dependencies.turn
    assert previous is not None and previous.record is record
    await dependencies.series.finish_turn(previous, record=record)
    with pytest.raises(RuntimeError, match="^operation_unknown_turn$"):
        dependencies.series.tracker.require_active_turn(
            household_id=previous.admission.household_id,
            turn_id=previous.admission.turn_id,
        )
    admission = SessionAdmission(
        uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False
    )
    dependencies.turn = await dependencies.series.open_turn(admission)
    assert dependencies.turn.context is None and dependencies.turn.subject is None
    return dependencies.turn.admission


async def _receipt_apply_candidate(
    database, handoff, bridge, record, permit, candidate, *, dependencies, commit=True
):
    assert dependencies.series.database is database
    original = dependencies.original_factory()
    try:
        async with original:
            handoff.status_bind_transaction(record, permit, original)
            await original.run_sync(
                lambda tx: _write(bridge._worker_facet(), permit, candidate, tx)
            )
            if commit:
                await original.commit()
    finally:
        acknowledgment = handoff.status_acknowledge(record, permit)
    return acknowledgment


async def _receipt_sources(database, record, *, dependencies):
    household, turn_id = record.admission.household_id, record.admission.turn_id
    captured = next(
        item for item in dependencies.series.turns if item.admission == record.admission
    )
    assert captured.subject is not None

    def read(tx):
        selected = dependencies.repository.select_in_uow(tx, household_id=household)
        assert selected is not None and selected.operation_key is not None
        assert selected.turn_id == turn_id
        binding = dependencies.repository._subject_bindings.require(
            tx, key=selected.operation_key, turn_id=turn_id, admitted_at=selected.admitted_at
        )
        assert binding.subject_id == captured.subject.subject_id
        assert binding.generation == captured.subject.subject_authority_generation
        assert binding.profile_class is captured.subject.profile_class
        assert binding.process_epoch == dependencies.series.bridge.process_epoch
        receipt = tx.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (f"search.receipt.{turn_id}",),
        ).scalar_one()
        current = tx.exec_driver_sql(
            "SELECT * FROM search_status_current WHERE household_id=?", (household.bytes,)
        ).one()
        index = tx.exec_driver_sql(
            "SELECT * FROM search_status_route_index WHERE household_id=? AND turn_id=?",
            (household.bytes, turn_id.bytes),
        ).one()
        sidecar = tx.exec_driver_sql(
            "SELECT operation_id,household_id,admission_sequence,turn_id,binding_kind,"
            "subject_id,subject_authority_generation,profile_class,process_epoch,"
            "admitted_at,integrity_key_id,integrity_hmac "
            "FROM search_operation_subject_bindings WHERE operation_id=?",
            (selected.operation_key.operation_id.bytes,),
        ).one()
        # Only immutable plain values cross the native worker boundary.
        authenticated = (
            str(binding.key.household_id), str(binding.key.operation_id),
            binding.key.admission_sequence, str(binding.turn_id), binding.kind,
            str(binding.subject_id), binding.generation, binding.profile_class.value,
            str(binding.process_epoch), binding.admitted_at.isoformat(),
        )
        return receipt, tuple(current), tuple(index), tuple(sidecar), authenticated

    original = dependencies.original_factory()
    async with original:
        result = await original.run_sync(read)
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    return result


async def _assert_pending_receipt_replacement(
    database, handoff, bridge, record, replacement, durable, *, dependencies
):
    slot = record.status
    assert slot is not None and bridge._slot is slot and not slot.retired
    permit, cursor, source = slot.finish_permit, slot.cursor, bridge._subject_source
    preparation = bridge._subject_preparation
    assert dependencies.turn is not None and dependencies.turn.context is None
    with pytest.raises(PermissionError, match="^search_operation_already_used$"):
        handoff.begin(replacement.turn_id)
    assert bridge._slot is slot and slot.finish_permit is permit and slot.cursor is cursor
    assert bridge._subject_source is source is dependencies.series.source
    assert bridge._subject_preparation is preparation
    assert await _receipt_sources(database, record, dependencies=dependencies) == durable
```

Replace `_receipt_cursor` completely as follows. Its observation hook remains
passive; none of its candidates or receipts are fabricated.

```python
async def _receipt_cursor(
    database: _Database,
    handoff: _OperationHandoff,
    bridge: _SearchStatusBridge,
    record: Any,
    catalog: Any,
    reservation_permits: list[Any] | None = None,
    *,
    dependencies: _ReceiptDependencies,
) -> _Candidate:
    from tuntun_core.services.budget.guard import BudgetGuard
    from tuntun_core.services.providers.review import SqlcipherCurrentProviderReviews
    from tuntun_core.services.search.consent_budget import SearchBudgetService

    from tests.fixtures.search_status_owned import _Owner, _RuntimeIdentities
    from tests.integration.search import test_search_status_receipt_signing as signing

    handoff.check(record)
    turn = dependencies.turn
    assert turn is not None and turn.record is record and turn.subject is not None
    clock, status = bridge.clock, bridge._worker_facet()
    repository, evidence = dependencies.repository, dependencies.evidence
    originals = dependencies.originals
    original_offset = len(originals)
    assert handoff._uow_factory is dependencies.original_factory
    assert handoff._status_repository is repository and repository._status is status
    guard = BudgetGuard(
        dependencies.original_factory, clock, catalog,
        SqlcipherCurrentProviderReviews(_RuntimeIdentities()), evidence,
        hard_limit=150_000_000, soft_limit=100_000_000,
    )
    service = SearchBudgetService(guard, status=status, status_repository=repository)
    owner = _Owner(
        handoff, record, status, repository, guard, service, clock, evidence,
        originals, turn.subject,
    )
    observed: dict[str, Any] = {}
    record_candidate = _WorkerFacet._record_candidate

    def observe(facet, permit, tx, *, candidate):
        result = record_candidate(facet, permit, tx, candidate=candidate)
        if facet is status and type(permit) is SearchStatusMutationPermit:
            if permit._event == "bind_reservation":
                observed["reservation"] = permit
            elif permit._event == "bind_receipt":
                observed["receipt"] = candidate
        return result

    primary = None
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(_WorkerFacet, "_record_candidate", observe)
            route, sources = await signing._validated(database, owner)
            store, _, _, receipt_originals = signing._stores(database, owner)
            draft = signing._draft(route, clock.now(), "answered_with_citations")
            permit, prepared = await signing._prepare(
                owner, store, draft, sources, receipt_originals
            )
            result = await signing._record(store, owner, draft, permit)
            signing._outcome(owner, receipt_originals, permit, "committed")
            await signing._assert_bound(database, owner, permit, prepared, result)
        candidate = observed["receipt"]
        assert type(candidate) is _Candidate
        assert candidate.key == permit._key and candidate.revision == 6
        assert candidate.phase == "answered" and candidate.validation_entered
        assert candidate.sources == permit._sources
        assert candidate.terminal_source_kind == "receipt"
        assert candidate.terminal_source_id == result.receipt_id
        if reservation_permits is not None:
            reservation_permits.append(observed["reservation"])
        return candidate
    except BaseException as error:
        primary = error
        raise
    finally:
        faults = []
        for original in originals[original_offset:]:
            try:
                await original.aclose()
            except BaseException as error:
                faults.append(error)
                database.additional_cleanup_errors.append(error)
        if faults:
            if primary is None:
                raise faults[0]
            with suppress(BaseException):
                BaseException.add_note(primary, "Receipt fixture original drainage also failed.")
```

## 3. All six actual receipt caller replacements

```python
@pytest.mark.asyncio
async def test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement(
    receipt_database: _Database, catalog: Any,
) -> None:
    database = receipt_database
    async with _receipt_owner(database) as (handoff, bridge, admission, dependencies):
        turn = dependencies.turn
        assert turn is not None
        record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = record
        stale_start = handoff.status_start(record)
        terminal = await _receipt_cursor(
            database, handoff, bridge, record, catalog, dependencies=dependencies
        )
        durable = await _receipt_sources(database, record, dependencies=dependencies)
        completion = handoff.finish(record, "SUCCEEDED")
        assert completion is not None
        assert completion._owner_kind == "finish"
        assert completion._event == "mark_cleanup_complete"
        assert completion._expected_revision == terminal.revision
        assert record.lease is None and handoff.operations._entries == {}
        assert handoff.finish(record, "SUCCEEDED") is None
        replacement = await _open_replacement(dependencies, record)
        await _assert_pending_receipt_replacement(
            database, handoff, bridge, record, replacement, durable, dependencies=dependencies
        )
        with pytest.raises(PermissionError):
            handoff.check(record)

        async def wrong_task():
            original = dependencies.original_factory()
            with pytest.raises(PermissionError):
                handoff.status_bind_transaction(record, completion, original)
            await original.aclose()
            with pytest.raises(PermissionError):
                handoff.status_acknowledge(record, completion)
            with pytest.raises(PermissionError):
                handoff.status_retry(record, completion)

        await asyncio.create_task(wrong_task())
        complete = replace(
            terminal, revision=completion._expected_revision + 1, cleanup_complete=True
        )
        assert await _receipt_apply_candidate(
            database, handoff, bridge, record, completion, complete,
            dependencies=dependencies, commit=False,
        ) == "rolled_back"
        handoff.status_retry(record, completion)
        assert handoff.finish(record, "SUCCEEDED") is None
        assert await _receipt_apply_candidate(
            database, handoff, bridge, record, completion, complete, dependencies=dependencies
        ) == "committed"
        assert record.status.retired
        next_turn = dependencies.turn
        assert next_turn is not None
        await dependencies.series.prepare_context(next_turn)
        next_record = handoff.begin(replacement.turn_id, provider_context=next_turn.context)
        next_turn.record = next_record
        with pytest.raises(PermissionError):
            handoff.status_start(record)
        original = dependencies.original_factory()
        async with original:
            with pytest.raises(PermissionError):
                await original.run_sync(lambda tx: bridge._worker_facet().claim(stale_start, tx))
            await original.rollback()
        assert await _receipt_sources(database, record, dependencies=dependencies) == durable


@pytest.mark.asyncio
async def test_dead_weak_finish_owner_cannot_be_replaced_or_taken_over(
    receipt_database: _Database, catalog: Any,
) -> None:
    database = receipt_database
    async with _receipt_owner(database, open_first=False) as (
        handoff, bridge, admission, dependencies
    ):
        saved: dict[str, Any] = {}

        async def finish_owner():
            turn = await dependencies.series.open_turn(admission)
            dependencies.turn = turn
            await dependencies.series.prepare_context(turn)
            record = handoff.begin(turn.admission.turn_id, provider_context=turn.context)
            turn.record = record
            await _receipt_cursor(
                database, handoff, bridge, record, catalog, dependencies=dependencies
            )
            durable = await _receipt_sources(database, record, dependencies=dependencies)
            permit = handoff.finish(record, "SUCCEEDED")
            assert permit is not None and record.status.body_task is None
            assert type(record.status.finish_owner_ref) is weakref.ReferenceType
            assert record.status.finish_owner_ref() is asyncio.current_task()
            await dependencies.series.finish_turn(turn, record=record)
            saved.update(record=record, permit=permit, durable=durable)

        task = asyncio.create_task(finish_owner())
        await task
        witness = weakref.ref(task)
        del task
        await asyncio.sleep(0)
        gc.collect()
        assert witness() is None
        record, permit = saved["record"], saved["permit"]
        assert record.status.finish_owner_ref() is None
        original = dependencies.original_factory()
        with pytest.raises(PermissionError):
            handoff.status_bind_transaction(record, permit, original)
        await original.aclose()
        with pytest.raises(PermissionError):
            handoff.status_acknowledge(record, permit)
        with pytest.raises(PermissionError):
            handoff.status_retry(record, permit)
        # The child already finished its actual manager turn. Do not finish twice.
        assert dependencies.turn is not None and dependencies.turn.session_finished
        replacement = SessionAdmission(
            uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False
        )
        dependencies.turn = await dependencies.series.open_turn(replacement)
        await _assert_pending_receipt_replacement(
            database, handoff, bridge, record, replacement, saved["durable"],
            dependencies=dependencies,
        )
        assert dependencies.turn.context is None


@pytest.mark.asyncio
async def test_real_finish_failure_never_seals_completion(
    receipt_database: _Database, catalog: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.services.privacy.operation_lifetime import OperationLease

    database = receipt_database
    async with _receipt_owner(database) as (handoff, bridge, admission, dependencies):
        turn = dependencies.turn
        assert turn is not None
        record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = record
        await _receipt_cursor(database, handoff, bridge, record, catalog, dependencies=dependencies)
        durable = await _receipt_sources(database, record, dependencies=dependencies)

        def broken_finish(lease):
            raise RuntimeError("synthetic real finish failure")

        with monkeypatch.context() as patch:
            patch.setattr(OperationLease, "finish_body", broken_finish)
            with pytest.raises(RuntimeError, match="^synthetic real finish failure$"):
                handoff.finish(record, "SUCCEEDED")
            assert record.status.finish_permit is None
        replacement = await _open_replacement(dependencies, record)
        assert turn.session_finished and turn.finish_task.result() is None
        assert record.status.finish_permit is None and not record.status.retired
        await _assert_pending_receipt_replacement(
            database, handoff, bridge, record, replacement, durable, dependencies=dependencies
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("ordering", ["before", "after"])
async def test_receipt_preserved_and_late_close_generation_needs_own_ack(
    receipt_database: _Database, catalog: Any, ordering: str,
) -> None:
    database = receipt_database
    async with _receipt_owner(database) as (base, bridge, admission, dependencies):
        handoff = _ScriptedCleanup(
            base.operations, base.resolve_admission, base.routes, base.citations,
            status=bridge, uow_factory=base._uow_factory,
            status_repository=base._status_repository,
        )
        turn = dependencies.turn
        assert turn is not None
        record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = record
        terminal = await _receipt_cursor(
            database, handoff, bridge, record, catalog, dependencies=dependencies
        )
        durable = await _receipt_sources(database, record, dependencies=dependencies)
        loop = asyncio.get_running_loop()

        async def script(record, cleanup):
            first = handoff._status_cleanup_mutation(
                record, cleanup, event="close_requested", sources=terminal.sources
            )
            candidate = replace(terminal, revision=terminal.revision + 1)
            changed = Event()

            def change():
                try:
                    handoff._request(record, "privacy_shield")
                finally:
                    changed.set()

            def write(tx):
                facet = bridge._worker_facet()
                if ordering == "after":
                    facet.claim(first, tx)
                loop.call_soon_threadsafe(change)
                assert changed.wait(WAIT_SECONDS)
                if ordering == "before":
                    with pytest.raises(PermissionError):
                        facet.claim(first, tx)
                    return
                facet._record_candidate(first, tx, candidate=candidate)

            original = dependencies.original_factory()
            async with original:
                handoff.status_bind_transaction(record, first, original)
                await original.run_sync(write)
                if ordering == "after":
                    await original.commit()
            ack = handoff.status_acknowledge(record, first)
            assert ack == ("committed" if ordering == "after" else "rolled_back")
            assert cleanup.acknowledged_cause_generation == (1 if ordering == "after" else 0)
            for wide, reason in cleanup.scopes.items():
                await handoff._direct_owned(record, cleanup, reason)
                cleanup.applied_scopes.add(wide)
            assert record.status.cause_generation != record.status.acknowledged_cause_generation
            follow = handoff._status_cleanup_mutation(
                record, cleanup, event="close_requested", sources=terminal.sources
            )
            assert follow._expected_revision == terminal.revision + int(ordering == "after")
            preserved = replace(terminal, revision=follow._expected_revision + 1)
            assert await _receipt_apply_candidate(
                database, handoff, bridge, record, follow, preserved, dependencies=dependencies
            ) == "committed"
            assert record.status.cursor.phase == "answered"
            assert record.status.cursor.terminal_source_id == terminal.terminal_source_id
            completion = handoff.finish(record, "CLOSED")
            assert completion is not None
            assert await _receipt_apply_candidate(
                database, handoff, bridge, record, completion,
                replace(preserved, revision=preserved.revision + 1, cleanup_complete=True),
                dependencies=dependencies,
            ) == "committed"
            assert record.status.finish_owner_ref is None

        handoff.script = script
        cleanup = handoff._request(record, "error")
        assert cleanup.owner is not None
        database.additional_cleanup_tasks.append(cleanup.owner)
        await handoff.failed(record, RuntimeError("test error"))
        assert cleanup.owner.done()
        failure = cleanup.owner.result().error
        if failure is not None:
            database.additional_cleanup_errors.append(failure)
            raise failure
        await dependencies.series.finish_turn(turn, record=record)
        assert turn.session_finished and turn.finish_task.result() is None
        assert await _receipt_sources(database, record, dependencies=dependencies) == durable


@pytest.mark.asyncio
@pytest.mark.parametrize("blocked_by", ["scope", "generation"])
async def test_finish_without_all_scopes_or_cause_ack_keeps_pending(
    receipt_database: _Database, catalog: Any, blocked_by: str,
) -> None:
    database = receipt_database
    async with _receipt_owner(database) as (base, bridge, admission, dependencies):
        handoff = _ScriptedCleanup(
            base.operations, base.resolve_admission, base.routes, base.citations,
            status=bridge, uow_factory=base._uow_factory,
            status_repository=base._status_repository,
        )
        turn = dependencies.turn
        assert turn is not None
        record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = record
        terminal = await _receipt_cursor(
            database, handoff, bridge, record, catalog, dependencies=dependencies
        )
        durable = await _receipt_sources(database, record, dependencies=dependencies)

        async def script(record, cleanup):
            if blocked_by == "scope":
                permit = handoff._status_cleanup_mutation(
                    record, cleanup, event="close_requested", sources=terminal.sources
                )
                assert await _receipt_apply_candidate(
                    database, handoff, bridge, record, permit,
                    replace(terminal, revision=terminal.revision + 1), dependencies=dependencies,
                ) == "committed"
            else:
                for wide, reason in cleanup.scopes.items():
                    await handoff._direct_owned(record, cleanup, reason)
                    cleanup.applied_scopes.add(wide)
            assert handoff.finish(record, "CLOSED") is None
            assert record.lease is None and record.status.finish_permit is None

        handoff.script = script
        cleanup = handoff._request(record, "error")
        assert cleanup.owner is not None
        database.additional_cleanup_tasks.append(cleanup.owner)
        await handoff.failed(record, RuntimeError("test error"))
        assert cleanup.owner.done()
        failure = cleanup.owner.result().error
        if failure is not None:
            database.additional_cleanup_errors.append(failure)
            raise failure
        replacement = await _open_replacement(dependencies, record)
        assert turn.session_finished and turn.finish_task.result() is None
        await _assert_pending_receipt_replacement(
            database, handoff, bridge, record, replacement, durable, dependencies=dependencies
        )


@pytest.mark.asyncio
async def test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits(
    receipt_database: _Database, catalog: Any,
) -> None:
    database = receipt_database
    async with _receipt_owner(database) as (handoff, bridge, admission, dependencies):
        series = dependencies.series
        roots = (
            series.source, series.provider, series.sessions, series.tracker,
            database.factory, database.engine, database.engine.pool, database.process_lease,
        )
        old: list[Any] = []
        historical: list[Any] = []
        for _ in range(4):
            turn = dependencies.turn
            assert turn is not None
            if turn.context is None:
                await series.prepare_context(turn)
            record = handoff.begin(admission.turn_id, provider_context=turn.context)
            turn.record = record
            start = handoff.status_start(record)
            terminal = await _receipt_cursor(
                database, handoff, bridge, record, catalog, old, dependencies=dependencies
            )
            durable = await _receipt_sources(database, record, dependencies=dependencies)
            historical.append((record, durable))
            completion = handoff.finish(record, "SUCCEEDED")
            assert completion is not None
            assert await _receipt_apply_candidate(
                database, handoff, bridge, record, completion,
                replace(terminal, revision=terminal.revision + 1, cleanup_complete=True),
                dependencies=dependencies,
            ) == "committed"
            assert record.status.retired and record.status.body_task is None
            assert record.status.attempt is None and record.status.finish_owner_ref is None
            assert record.status.start is None and record.status.cursor is None
            assert record.status.finish_permit is None and record.status.acknowledged is None
            with pytest.raises(PermissionError):
                handoff._status_reservation_attempt(record)
            old.append(start)
            admission = await _open_replacement(dependencies, record)
            assert turn.session_finished and turn.finish_task.result() is None
            for previous, snapshot in historical:
                assert await _receipt_sources(
                    database, previous, dependencies=dependencies
                ) == snapshot
            assert all(left is right for left, right in zip(roots, (
                series.source, series.provider, series.sessions, series.tracker,
                database.factory, database.engine, database.engine.pool, database.process_lease,
            ), strict=True))
        turn = dependencies.turn
        assert turn is not None and len(series.turns) == 5
        await series.prepare_context(turn)
        next_record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = next_record
        assert len({item.adult.id for item in series.turns}) == 5
        assert len({id(item.context) for item in series.turns}) == 5
        original = dependencies.original_factory()
        async with original:
            for stale in old:
                with pytest.raises(PermissionError):
                    await original.run_sync(
                        lambda tx, token=stale: bridge._worker_facet().claim(token, tx)
                    )
            await original.rollback()
        assert bridge._slot is next_record.status
        for previous, snapshot in historical:
            assert await _receipt_sources(database, previous, dependencies=dependencies) == snapshot
```

## 4. Actual outstanding integration and evidence dependencies

- ROOT's production sidecar migration/codec/repository readers already exist and
  have their own bounded qualification. Reuse the exact sidecar interface in
  `.superpowers/sdd/search-durable-production-implementation-brief.md`: table
  `search_operation_subject_bindings`, its twelve explicit fields, and
  `repository._subject_bindings.require(tx, key=..., turn_id=..., admitted_at=...)`.
  `_receipt_sources` authenticates inside the worker and returns only plain values.
- `tests/fixtures/search_status_owned.py::_Owner` already has the tenth
  `subject: SearchSubjectSnapshot` field, and route authoring already selects the
  exact captured subject/generation. Reuse those implemented dependencies; do not
  duplicate the conversion or supply an unbound default. Remaining prerequisite
  work is the explicit retained-original plumbing in the custody correction.
- Focused series cases are required before receipt activation: same roots across
  five real turns; sixth admission rejected before SQL/admission; wrong and
  finished turn rejected without mutation; old-slot prepare refusal preserving
  SQL/slot/permit/source; each captured generation verified against actual SQL;
  retained-original/setup/task-construction/finish-timeout/cancellation holds;
  dead actual child task collectible with pending weak finish permit unusable.
  Existing standalone 26 cases do not cover this new series capability.
- The three failure/cause/scope cases above now demand actual manager outcomes.
  Source inspection indicates their intentional handoff failure or missing
  scope/ack can coexist with successful *lifetime* finish because the synthetic
  resource hooks do not fail and the actual lease is released. This is an
  unverified prediction, not permission to convert a real coverage failure to
  success. If the real manager instead raises `SafetyBlockedError`, these exact
  oracles require a dedicated child-contained negative lifetime conversion before
  activation. Preserve its actual error/task/SQL roots; do not catch and suppress
  it in these positive fixture owners. No negative receipt child implementation
  is claimed here because no such runtime outcome has been established.
- Cleanup tasks returned by `_ScriptedCleanup` produce `_Result`, not
  `None`; the shared database finalizer must continue checking task failure and
  shared errors without reinterpreting this as durable completion. Their actual
  `.result().error` is checked by each body before manager finish.

Review checklist completed against source: all six real receipt callsites are
included; weak owner opens and finishes inside the child; five-turn turnover
keeps historical rows and no manual retirement; pending begin omits context and
matches the exact old-slot error; immutable signed receipt checks are retained;
mechanics-only probes remain unchanged. No test, import, lint, dependency action,
Git mutation, network action or production file write was run by this author.
