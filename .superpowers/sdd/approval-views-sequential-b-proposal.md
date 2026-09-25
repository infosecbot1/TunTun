# Exact proposal: sequential reader instrumentation and clocks (group B)

Status: source-only proposal, not applied or executed. Scope: seven existing definitions / fourteen cases. Read base module SHA-256: `b440aacc942467a3f42129d4f805d6ef6f10b441e3d7c6a08ae1a19387a1d919`. ROOT may apply the nonoverlapping remaining-A proposal concurrently; re-pin and preserve those changes before application.

Replace only the seven full decorated definitions below. No import, helper, fixture, production, shared cleanup or other test change is necessary. Blocks were transcribed from their current originals, preserving original decorators and bodies except the explicit fixture/harness/canonical wrappers and the two accepted staging substitutions described below.

## Exact scope and invariants

| Definition suffix (each begins `test_`) | Cases |
| --- | ---: |
| `same_presentation_with_changed_exact_current_facts_is_rejected` | 1 |
| `stage_worker_failure_never_publishes_a_model` | 2 |
| `real_reader_order_keeps_publication_after_rollback_and_actual_exit` | 1 |
| `in_place_caller_mutation_during_read_is_rejected` | 2 |
| `post_exit_clock_movement_never_publishes` | 4 |
| `every_clock_sample_is_chained_to_its_immediate_predecessor` | 2 |
| `final_sample_cannot_equal_any_minted_token_expiry` | 2 |

Every definition adds exactly one singleton indirect `guest_identity_services_only_inputs` parameter, one existing accepted harness call inside one existing canonical worker, and final `require_owner_observation`. No new direct original or sync connection is added. The production reader continues to allocate and close its own original on the actual canonical task; wrapping the reader in another original would change behavior and is explicitly not proposed. The fixture retains sole shutdown responsibility.

All original monkeypatches are installed after the accepted harness has fully completed its genuine setup, consent and initial preference staging. Preserve original patch order and leave restoration to the unchanged pytest monkeypatch fixture. Do not move patches around setup, inject synthetic reader results, or add a rescue exit/rollback to satisfy a test.

- Exact-current-facts drift: the original first consent assessment runs, then the same reader original's real `run_sync` increments the owner's authority generation using the identical SQL/arguments; rowcount one and exactly two assessment calls remain. No separate committed mutation replaces this in-transaction drift.
- Worker failure: the original `AsyncUnitOfWork.run_sync` is still awaited by `marked_run_sync`; the original loader names are still patched and raise the exact operation-specific error while `inside_worker_boundary` is true, reset in `finally`. This retains the real native-worker callback route and its original assertions. The test does not assert OS-thread identity; do not invent such coverage or substitute an outer-controller failure.
- Ordering: preserve all five wrapped source/projection functions, real auth/consent delegation, actual rollback call, and actual exit completion before appending `exit`. Keep two-auth/two-consent counts, exact thirteen-label ordered subsequence, sealing and public return. No extra test-owned original/rollback/exit is introduced after instrumentation.
- Caller mutation: original first-authentication delegation precedes the exact in-place filter or principal mutation. Keep both original cases and the original reader-only `pytest.raises((PermissionError, ValueError))` scope.
- Post-exit clock movement: await genuine original exit before selecting the unchanged backward/naive-datetime/idle-expiry/absolute-expiry value. Keep all four values and error types; do not advance time before real exit.
- Finite samples: retain both exact four-offset tuples, original initial sample, generator/iterator shape, patch point and expected `PermissionError`. Production `SqlOwnerApprovalReader.approvals` has four ordered sampling sites: observed, reauthenticated, post-exit issue, final publication. The first backward sequence rejects at the third site and the second at the fourth; do not assert all four values are always consumed.
- Minted expiry: retain the original initial sample before setup decisions, real `_decide_child` for handles, budget then provider staging for cursors, six-minute observed offset, page limit one, and exact `(observed, observed, observed, observed + five minutes)` iterator. Only the two pre-patch `_stage_action` calls become existing `_accepted_stage_action` calls. These helpers preserve real same-original receipt/provenance/staging and commit, adding release proof without sampling the patched clock.

## Clock and cleanup compatibility

Inspected unchanged `_canonical_await`, `_settle_worker`, `require_owner_originals_released` and `require_owner_observation`: their observation/settlement paths do not call the harness clock or reader, seal tokens, allocate an extra original, or invoke a patched reader rollback/exit. The controller uses the existing event-loop timeout, not `h.clock.now`. Harness and accepted staging clock accesses occur before each finite iterator is installed. No new `now()` logging or assertion is permitted after installation.

The current reader source pin is `63b00a84c8548df7b25f1bef03796c67987ff1f93e9269a69445a877dcc0e473`. Its actual transaction/rollback/exit and post-exit issuance path remains untouched. Setup continues to use the accepted exact-factory authority graph and pre-original registration; no new lifecycle, authority, registration, timeout, gate, worker-cleanup policy or application behavior is requested. No case here has group C's overlapping-original prerequisite.

This source-only analysis identifies no required expansion beyond the specified wrappers and accepted staging substitutions. Unexpected native cleanup, sample exhaustion, authority or timing failure must be diagnosed, not silently worked around.

## Exact replacement 1: same-presentation exact-facts drift

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_same_presentation_with_changed_exact_current_facts_is_rejected(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        original = ConsentService.assess_latest_in_uow
        calls = 0

        async def drift_after_first_assessment(
            self: Any,
            uow: Any,
            *args: Any,
            **kwargs: Any,
        ) -> Any:
            nonlocal calls
            assessment = await original(self, uow, *args, **kwargs)
            calls += 1
            if calls == 1:
                changed = await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE subjects SET authority_generation=authority_generation+1 "
                            "WHERE id=?",
                            (str(h.context.principal.subject_id),),
                        ).rowcount
                    )
                )
                assert changed == 1
            return assessment

        monkeypatch.setattr(
            ConsentService,
            "assess_latest_in_uow",
            drift_after_first_assessment,
        )
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, ApprovalFilter())
        assert calls == 2

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 2: native-worker loader failures

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize(
    "operation",
    ("load_approval_evidence_data", "load_approval_support_data"),
)
async def test_stage_worker_failure_never_publishes_a_model(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        original_run_sync = AsyncUnitOfWork.run_sync
        inside_worker_boundary = False
        observed_failure = False

        async def marked_run_sync(self: Any, work: Any) -> Any:
            nonlocal inside_worker_boundary
            inside_worker_boundary = True
            try:
                return await original_run_sync(self, work)
            finally:
                inside_worker_boundary = False

        def fail_in_worker(*_args: Any, **_kwargs: Any) -> Any:
            nonlocal observed_failure
            assert inside_worker_boundary
            observed_failure = True
            raise RuntimeError(f"{operation} worker gate")

        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", marked_run_sync)
        monkeypatch.setattr(views, operation, fail_in_worker)
        with pytest.raises(RuntimeError, match=f"{operation} worker gate"):
            await _reader(h).approvals(h.context, ApprovalFilter())
        assert observed_failure is True

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 3: real publication ordering

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_real_reader_order_keeps_publication_after_rollback_and_actual_exit(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        reader = _reader(h)
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        events: list[str] = []

        def wrap_sync(name: str, label: str) -> None:
            original = getattr(views, name)

            def observed(*args: Any, **kwargs: Any) -> Any:
                events.append(label)
                return original(*args, **kwargs)

            monkeypatch.setattr(views, name, observed)

        wrap_sync("load_approval_evidence_data", "stage1")
        wrap_sync("approval_history_support_selection", "selection")
        wrap_sync("load_approval_support_data", "stage2")
        wrap_sync("verify_approval_history", "verify")
        wrap_sync("project_approval_requests", "project")

        authority_type = type(h.owner.auth.sessions)
        original_auth = authority_type.require_sole_current_owner_in_uow

        async def observed_auth(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("auth")
            return await original_auth(self, *args, **kwargs)

        original_assess = ConsentService.assess_latest_in_uow

        async def observed_assess(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("consent")
            return await original_assess(self, *args, **kwargs)

        original_rollback = AsyncUnitOfWork.rollback

        async def observed_rollback(self: Any) -> Any:
            events.append("rollback")
            return await original_rollback(self)

        original_exit = AsyncUnitOfWork.__aexit__

        async def observed_exit(self: Any, *args: Any) -> Any:
            result = await original_exit(self, *args)
            events.append("exit")
            return result

        original_seal = OwnerApprovalTokenCipher.seal_request

        def observed_seal(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("seal")
            return original_seal(self, *args, **kwargs)

        monkeypatch.setattr(authority_type, "require_sole_current_owner_in_uow", observed_auth)
        monkeypatch.setattr(ConsentService, "assess_latest_in_uow", observed_assess)
        monkeypatch.setattr(AsyncUnitOfWork, "rollback", observed_rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", observed_exit)
        monkeypatch.setattr(OwnerApprovalTokenCipher, "seal_request", observed_seal)

        result = await reader.approvals(h.context, ApprovalFilter())
        events.append("returned")

        assert result.items
        assert events.count("auth") == 2
        assert events.count("consent") == 2
        expected = (
            "auth",
            "stage1",
            "selection",
            "stage2",
            "verify",
            "project",
            "consent",
            "consent",
            "auth",
            "rollback",
            "exit",
            "seal",
            "returned",
        )
        positions: list[int] = []
        start = 0
        for label in expected:
            position = events.index(label, start)
            positions.append(position)
            start = position + 1
        assert positions == sorted(positions)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 4: in-place caller mutation

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("mutation", ("context", "filter"))
async def test_in_place_caller_mutation_during_read_is_rejected(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        filters = ApprovalFilter()
        authority_type = type(h.owner.auth.sessions)
        original = authority_type.require_sole_current_owner_in_uow
        calls = 0

        async def mutate_after_first(self: Any, *args: Any, **kwargs: Any) -> Any:
            nonlocal calls
            exact = await original(self, *args, **kwargs)
            calls += 1
            if calls == 1:
                if mutation == "filter":
                    object.__setattr__(filters, "limit", 2)
                else:
                    principal = h.context.principal
                    object.__setattr__(principal, "session_version", principal.session_version + 1)
            return exact

        monkeypatch.setattr(
            authority_type,
            "require_sole_current_owner_in_uow",
            mutate_after_first,
        )
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, filters)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 5: post-exit clock movement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize(
    "movement",
    ("backward", "non_utc", "idle_expired", "absolute_expired"),
)
async def test_post_exit_clock_movement_never_publishes(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    movement: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        initial = h.clock.now()
        current = initial
        monkeypatch.setattr(h.clock, "now", lambda: current)
        original_exit = AsyncUnitOfWork.__aexit__

        async def move_after_exit(self: Any, *args: Any) -> Any:
            nonlocal current
            result = await original_exit(self, *args)
            current = {
                "backward": initial - timedelta(microseconds=1),
                "non_utc": datetime(2026, 9, 22),
                "idle_expired": h.context.principal.idle_expires_at,
                "absolute_expired": h.context.principal.absolute_expires_at,
            }[movement]
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", move_after_exit)
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 6: immediate-predecessor clock samples

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize(
    "samples",
    (
        (timedelta(0), timedelta(seconds=2), timedelta(seconds=1), timedelta(seconds=1)),
        (timedelta(0), timedelta(seconds=1), timedelta(seconds=3), timedelta(seconds=2)),
    ),
)
async def test_every_clock_sample_is_chained_to_its_immediate_predecessor(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    samples: tuple[timedelta, timedelta, timedelta, timedelta],
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        initial = h.clock.now()
        clock_samples = iter(initial + offset for offset in samples)
        monkeypatch.setattr(h.clock, "now", lambda: next(clock_samples))
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, ApprovalFilter())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 7: minted token expiry equality

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("minted", ("handle", "cursor"))
async def test_final_sample_cannot_equal_any_minted_token_expiry(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    minted: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        initial = h.clock.now()
        observed = initial
        filters = ApprovalFilter()
        if minted == "handle":
            await _decide_child(h)
        else:
            await _accepted_stage_action(h, "budget")
            await _accepted_stage_action(h, "provider")
            observed += timedelta(minutes=6)
            filters = ApprovalFilter(limit=1)
        samples = iter((observed, observed, observed, observed + timedelta(minutes=5)))
        monkeypatch.setattr(h.clock, "now", lambda: next(samples))
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, filters)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## ROOT verification gates (not performed here)

Before applying, confirm these seven original definitions and all accepted helpers are unchanged from the inspected base; retain concurrent A-batch changes. Independently compare the exact replacements: seven definitions / fourteen cases, literal original matrices/assertions/expected-error scopes, one unchanged direct SQL drift call, original patch ordering/delegation, both finite iterator expressions, unchanged clock-call sites in each test body, and only the two pre-patch staging substitutions. All other definitions/imports/helpers must remain unchanged. There must be seven canonical wrappers, no test-owned direct original, no new helper and no added clock sample.

ROOT's bounded runtime selection should exercise all fourteen cases plus accepted-view regression/composition controls as appropriate. Record exact selected IDs/count, hashes, terminal output and limitations. Canonical wait remains ten seconds; no native/static pass is claimed here. In particular, failures must come from the instrumented reader path with released real originals, not setup, controller timeout, fixture cleanup or exhausted iterators.

Only shell/JavaScript source reads/transcription and this Markdown write were performed. No source/application edits, Python/import/static/native/test/Git execution, installed access or network access.

