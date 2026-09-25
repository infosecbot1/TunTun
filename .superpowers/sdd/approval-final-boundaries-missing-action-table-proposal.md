# Final-boundaries missing action table — exact singleton proposal

Source-only proposal for exactly
`test_direct_enrollment_fails_closed_when_modern_action_table_is_missing` at
frozen source `a58bd6b1098af8b7a27c8260a88e987d4360d9eff24133816d6bb1d184976547`.
It incorporates independent design review `323dfdc83330c6f4066969a653a58ec42c2d836053363290e779b38c359d8523`.
No source application or execution is authorized here.

## Import and neighbor scope

No import, plugin, shared-helper, production or neighbor-definition change is
needed. Retain all current imports and aliases because untouched tests use them.
Replace only the named definition and its decorator with the block below.

## Exact whole-definition replacement

```python
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_direct_enrollment_fails_closed_when_modern_action_table_is_missing(
    lockout_case,
    monkeypatch,
):
    case = lockout_case

    # Phase 1: compose the accepted real graph in its own canonical owner task.
    h = await lockout_support._canonical_await(
        case.factory,
        _accepted_owner_memory_harness(case),
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    # Phase 2: retain the unchanged genuinely signed FACE receipt producer and
    # its internally canonical committed SQL phase.
    consent = await _receipt(
        SimpleNamespace(
            factory=h.factory,
            household=h.context.principal.household_id,
            owner=h.context.principal.subject_id,
            keys=h.keys,
            clock=h.clock,
        ),
        h.child_id,
        child=True,
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    async def exercise() -> None:
        owner_task = asyncio.current_task()
        assert owner_task is not None
        coordinator = _coordinator(h, consent=consent)
        _, _, prepared, grant = await _prepare(h, coordinator)
        command = _request_command(prepared)
        proposal_id = prepared.binding.proposal_id
        service = h.identity.identity_services.enrollments
        mutations = h.identity.identity_services.enrollment_mutations
        ownership = service._action_ownership
        family = service._lockout_family
        actual_ownership = ownership.require_unstaged_in_uow
        calls = []

        def schema_state(tx):
            names = {
                row[0]
                for row in tx.exec_driver_sql(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?)",
                    ("action_proposals", "damaged_action_proposals"),
                ).fetchall()
            }
            return (
                "action_proposals" in names,
                "damaged_action_proposals" in names,
            )

        def hide_action_table(tx):
            if schema_state(tx) != (True, False):
                raise RuntimeError("action_ownership_setup_schema_unexpected")
            tx.exec_driver_sql(
                "ALTER TABLE action_proposals RENAME TO damaged_action_proposals"
            )
            state = schema_state(tx)
            if state != (False, True):
                raise RuntimeError("action_ownership_setup_schema_unproved")
            return state

        def restore_action_table(tx):
            state = schema_state(tx)
            if state == (False, True):
                tx.exec_driver_sql(
                    "ALTER TABLE damaged_action_proposals RENAME TO action_proposals"
                )
            elif state != (True, False):
                raise RuntimeError("action_ownership_restoration_schema_ambiguous")
            state = schema_state(tx)
            if state != (True, False):
                raise RuntimeError("action_ownership_restoration_schema_unproved")
            return state

        async def observed_ownership(uow, binding):
            assert asyncio.current_task() is owner_task
            matching_originals = [
                (original, recorded_owner)
                for original, recorded_owner in case.custody["originals"]
                if original is uow
            ]
            assert matching_originals == [(uow, owner_task)]
            calls.append(("ownership", uow, binding.proposal_id))
            return await actual_ownership(uow, binding)

        async def forbidden_family(*args, **kwargs):
            calls.append(("family", args, kwargs))
            raise AssertionError("family qualification must be unreachable")

        def expected_sentinel(error):
            return type(error) is PermissionError and error.args == (
                "action_ownership_store_unavailable",
            )

        def expected_operation(error, interval_error):
            return interval_error is None and expected_sentinel(error)

        def retain_restoration_error(error):
            for name in ("diagnostics", "errors"):
                retained = case.custody[name]
                if not any(item is error for item in retained):
                    retained.append(error)

        def select_primary(
            setup_error,
            operation_error,
            operation_interval_error,
            restoration_error,
            request_returned,
        ):
            if restoration_error is not None:
                retain_restoration_error(restoration_error)
                primary = setup_error
                if (
                    primary is None
                    and operation_error is not None
                    and not expected_operation(operation_error, operation_interval_error)
                ):
                    primary = operation_error
                if primary is None:
                    return restoration_error
                if restoration_error is not primary:
                    lockout_support._cleanup_note(
                        primary,
                        "missing_action_table_restoration_secondary:"
                        f"{type(restoration_error).__name__}",
                    )
                return primary
            if setup_error is not None:
                return setup_error
            if operation_error is None:
                if request_returned:
                    return AssertionError("missing action table request unexpectedly returned")
                return RuntimeError("missing action table request outcome absent")
            if expected_operation(operation_error, operation_interval_error):
                return None
            return operation_error

        before = await lockout_support._canonical_sql(
            h.factory,
            lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id),
        )

        setup_error = None
        operation_error = None
        operation_interval_error = None
        restoration_error = None
        request_returned = False
        try:
            damaged_state = await lockout_support._canonical_sql(
                h.factory,
                hide_action_table,
                commit=True,
            )
            assert damaged_state == (False, True)
        except BaseException as error:
            setup_error = error

        if setup_error is None:
            try:
                with monkeypatch.context() as local_patch:
                    local_patch.setattr(
                        ownership,
                        "require_unstaged_in_uow",
                        observed_ownership,
                    )
                    local_patch.setattr(
                        family,
                        "require_lockout_recovery_qualified_in_uow",
                        forbidden_family,
                    )
                    try:
                        await mutations.request(command, grant)
                        request_returned = True
                    except BaseException as error:
                        operation_error = error
            except BaseException as error:
                operation_interval_error = error
                if operation_error is None:
                    operation_error = error
                elif expected_sentinel(operation_error):
                    lockout_support._cleanup_note(
                        error,
                        "missing_action_table_expected_request_before_"
                        f"instrumentation_failure:{type(operation_error).__name__}",
                    )
                    operation_error = error
                elif error is not operation_error:
                    lockout_support._cleanup_note(
                        operation_error,
                        "missing_action_table_instrumentation_secondary:"
                        f"{type(error).__name__}",
                    )

        # This single call retains owner_original's pre-allocation
        # require_owner_observation gate. If a prior original is unreleased or a
        # sticky custody error exists, no restoration original or SQL is created.
        try:
            restored_state = await lockout_support._canonical_sql(
                h.factory,
                restore_action_table,
                commit=True,
            )
            assert restored_state == (True, False)
        except BaseException as error:
            restoration_error = error

        primary = select_primary(
            setup_error,
            operation_error,
            operation_interval_error,
            restoration_error,
            request_returned,
        )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert operation_error is not None
        assert expected_operation(operation_error, operation_interval_error)
        assert len(calls) == 1
        assert calls[0][0] == "ownership"
        assert calls[0][2] == proposal_id
        request_uow = calls[0][1]
        request_outcome = request_uow.transaction_outcome
        assert request_outcome is not None
        assert request_outcome.state == "rolled_back"
        assert request_outcome.exit_complete
        assert request_uow.terminal_release_complete

        after = await lockout_support._canonical_sql(
            h.factory,
            lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id),
        )
        assert after == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None
```

## Exact semantic preservation

- The existing real coordinator, `_prepare`, grant, command, both literal ALTER
  statements and complete `_rollback_state` equality remain.
- The ownership observer delegates the actual boundary and proves same-task UoW
  custody plus exact proposal ID. The family patch fails if reached and grants no
  authority. The accepted result requires the exact built-in `PermissionError`
  args `("action_ownership_store_unavailable",)`.
- Setup, request and restoration use sequential real originals. The restoration
  call enters the unchanged `owner_original` admission gate before allocation;
  the proposal neither pre-inspects around that gate nor bypasses sticky errors.
- A successful helper return is the only restoration proof. Any `R` means
  restoration is unverified and the fixture is unsafe to accept; it is not by
  itself called known schema damage. State equality and final custody success run
  only after expected `O` and proven restoration.
- The complete instrumentation/request interval is caught after damage. Context
  entry, either patch, request and context exit therefore cannot bypass the one
  restoration call. If context exit fails after unexpected `O`, `O` retains
  identity with an opaque secondary note. If it fails after the otherwise expected
  sentinel, the context failure is the unexpected primary; the expected sentinel
  is recorded only as an opaque note and cannot make that interval pass.
- `S` is always unexpected and retains identity. Without `S`, unexpected `O`
  retains identity. Exact expected `O + R` selects `R`; unexpected `S/O + R`
  keeps `S/O` primary with an opaque secondary note. The identical `R` is retained
  once in both custody lists. A returned request fails explicitly after restore.

## Required source-extracted model contract

Before application, ROOT's no-native model must extract this whole `exercise`
plus the real `_canonical_sql`, `owner_original`, `close_owner_original`,
`require_owner_observation` and original-release gate. It may use explicit fake
originals/factory/schema only; the exercise must run in a real asyncio task.

The matrix must cover:

1. normal setup, exact expected `O`, successful restore;
2. setup failure before rename with released original (restore admitted, no-op);
3. setup cancellation after simulated committed rename with released original
   (restore admitted and renames back; `S` identity retained);
4. setup failure with unreleased original;
5. request failure/cancellation with unreleased request original;
6. a pre-existing sticky custody error;
7. restoration callback, commit and exit/release failures, including restoration
   committed but release unverified;
8. returned request, unexpected `O`, exact expected `O + R`, unexpected `O + R`,
   cancellation `O + R`, and `S + R`.
9. instrumentation context entry/first-patch/second-patch failures and context-exit
   failure after returned, expected-error and unexpected-error request outcomes;
   every case must reach restoration. Unexpected `O` must retain identity plus the
   opaque instrumentation-secondary note; expected `O` plus exit failure must
   select the exit failure by identity.

Cases 4–6 must prove zero restoration-original allocations and zero restoration
SQL when admission blocks. Every `R` must be the exact object retained once in
both diagnostics and errors. Verify selected-primary identity and opaque notes.
Synthetic cancellation/fakes make no repeated-native or physical-readiness claim.

## Gates and pins

Independent exact SPEC/QUALITY review precedes source application. After
application, structural checks must prove this exact whole body, no import delta,
all other top-level definitions/helpers unchanged, and Ruff check/format. ROOT
alone runs focused native one plus a separately enumerated bounded regression set.

```text
a58bd6b1098af8b7a27c8260a88e987d4360d9eff24133816d6bb1d184976547  tests/integration/actions/test_owner_approval_final_boundaries.py
1b61e847fb5224ea465281bdf7842b6f79ed14cae5e9051d8b38d2aa38926104  apps/core/src/tuntun_core/services/identity/enrollment.py
e4bdf2231736d36be9f5a4372d19add93cf14d97caad121624ec651a8ee373a5  apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
```
