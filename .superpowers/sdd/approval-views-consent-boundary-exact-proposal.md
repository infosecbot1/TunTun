# Exact proposal: post-exit consent-boundary singleton

Status: source-only exact proposal for independent review; not applied or executed. Scope is **only** `test_consent_next_change_equality_after_actual_exit_never_publishes` (one case). ROOT accepted the existing-primitives direction in design `dd5079fc550521a67303297c3296fafd36674b5aa8c2681af6e92aa83cc239d1`, not other group C migrations.

Base views module SHA-256: `2ac4ec1704c2318c8b16d25d514493a497d0b20b7d179a3cee3eef4960b4747e`. Replace only this decorated definition. No imports, module helpers, shared primitives, lifecycle/authority controls or other test definitions change.

## Preserved semantics and ownership

- Use the unchanged accepted harness under the existing singleton fixture and one canonical exercise. Its exact bound authority and registrations remain unchanged; no new original, factory, installation transition or close/dispose authority is introduced.
- Preserve all five SQL expressions/arguments/order: credential read, admin-session insert, credential/session-authority insert, fresh-deadline read and combined proposal-deadline read. Only the two sync interval wrappers change to existing custody-owned connections. Credential row unpacking remains inside the connection; only its two primitive fields escape. All deadlines are detached scalars/tuples before the connection closes.
- Preserve the genuine one-year consent boundary, one-minute-before-boundary current time, new session UUID and all session authority values. Replace the raw legacy preference helper with existing `_accepted_stage_preference`, which retains genuine receipt-backed public staging. Preserve every original deadline/session assertion and clock-patch position.
- The exit wrapper remains byte-for-byte in substance: await the actual `original_exit(self, *args)`, then set `entered`, then await `release`, then return its result. It neither closes twice nor fabricates an exit proof. The same original two-second `wait_for(entered.wait(), 2)` precedes moving time to the consent boundary.
- The reader child is registered with existing `_tracked_worker`. After gate release, `asyncio.wait((task,))` observes actual completion without propagating controller cancellation into that child. The existing outer canonical ten-second wait remains the normal-path bound. No fresh timeout is added or existing timeout enlarged.
- A single `finally` releases the gate and settles an allocated reader exactly once. Normal reader completion is observed before settlement, so normal settlement does not inject cancellation and replace the intended denial. Error paths may cancel the unfinished reader through the existing settlement primitive. The reader itself retains production ownership of its actual original; no additional `owner_original` surrounds it.
- After settlement, `task.result()` is called only if done and captures the actual exception object. There is **no gather and no second await of the child**: the result inspection already observes its completed outcome. A still-pending task is neither inspected nor awaited outside settlement and remains registered on settlement failure.

## Error precedence and diagnostics

Controller error is primary by identity. Without one, an unexpected completed operation error is primary, ahead of simultaneous settlement error. Otherwise settlement error is primary. Every observed exception object is retained in custody diagnostics; additional unexpected errors get phase notes on the original primary. A reader `PermissionError` is expected outcome data, never passed as a primary that could suppress settlement failure.

The actual expected denial object is re-raised inside the final original-type `pytest.raises(PermissionError)` only after successful settlement. Returning a model reaches that context without an exception and fails. Unexpected operation/controller/settlement errors are raised outside that expected-error context. A controller or settlement `PermissionError` therefore cannot accidentally satisfy the reader-denial assertion.

When the real settlement helper has an earlier controller primary, its own caught cleanup failure stays in custody `errors` and its existing note is attached to that primary; it does not re-raise into `settlement_error`. This is retained failure evidence, not a successful release claim. Do not clear that registration/error or add a retry. A second interruption during settlement remains evidence under the existing helper policy; no unconditional cleanup-success claim is made.

No local reducer function is introduced: the phase loop is inline. The unchanged `_finish_pending_tasks` helper and its independent test remain untouched and are not also called on this registered worker.

## Exact replacement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_consent_next_change_equality_after_actual_exit_never_publishes(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        assert h.consent.expires_at is not None
        boundary = h.consent.expires_at
        assert boundary - h.consent.created_at == timedelta(days=365)
        current = boundary - timedelta(minutes=1)
        principal = h.context.principal.model_copy(
            update={
                "admin_session_id": uuid4(),
                "authenticated_at": current,
                "idle_expires_at": current + timedelta(minutes=15),
                "absolute_expires_at": current + timedelta(hours=8),
            }
        )
        with owner_sync_connection(h.custody, commit=True) as tx:
            credential_id, credential_version = tx.exec_driver_sql(
                "SELECT id,credential_version FROM webauthn_credentials "
                "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
                (str(principal.household_id), str(principal.subject_id)),
            ).one()
            tx.exec_driver_sql(
                "INSERT INTO admin_sessions "
                "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
                "session_version,access_mode,authenticated_at,idle_expires_at,"
                "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(principal.admin_session_id),
                    str(principal.household_id),
                    str(principal.subject_id),
                    None,
                    principal.owner_generation,
                    principal.profile_version,
                    principal.session_version,
                    principal.access_mode,
                    utc_storage(principal.authenticated_at),
                    utc_storage(principal.idle_expires_at),
                    utc_storage(principal.absolute_expires_at),
                ),
            )
            tx.exec_driver_sql(
                "INSERT INTO webauthn_session_authorities "
                "(admin_session_id,credential_id,credential_version,created_at) "
                "VALUES (?,?,?,?)",
                (
                    str(principal.admin_session_id),
                    str(credential_id),
                    credential_version,
                    utc_storage(current),
                ),
            )
        h.context = type(h.context)(principal=principal)
        monkeypatch.setattr(h.clock, "now", lambda: current)
        h.proposal_id = await _accepted_stage_preference(h)
        with owner_sync_connection(h.custody) as tx:
            fresh_deadline = parse_utc_storage(
                tx.exec_driver_sql(
                    "SELECT expires_at FROM memory_proposals WHERE proposal_id=?",
                    (str(h.proposal_id),),
                ).scalar_one()
            )
            all_deadlines = tuple(
                parse_utc_storage(str(row[0]))
                for row in tx.exec_driver_sql(
                    "SELECT expires_at FROM memory_proposals WHERE household_id=? "
                    "UNION ALL SELECT expires_at FROM action_proposals WHERE household_id=?",
                    (str(principal.household_id), str(principal.household_id)),
                ).all()
            )
        live_request_deadlines = tuple(deadline for deadline in all_deadlines if deadline > current)
        assert fresh_deadline in live_request_deadlines
        assert live_request_deadlines
        assert all(deadline > boundary for deadline in live_request_deadlines)
        assert principal.idle_expires_at > boundary
        assert principal.absolute_expires_at > boundary

        entered = asyncio.Event()
        release = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__

        async def gated_exit(self: Any, *args: Any) -> Any:
            result = await original_exit(self, *args)
            entered.set()
            await release.wait()
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_error: BaseException | None = None
        settlement_error: BaseException | None = None
        try:
            task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(h.context, ApprovalFilter()),
            )
            await asyncio.wait_for(entered.wait(), 2)
            monkeypatch.setattr(h.clock, "now", lambda: boundary)
            release.set()
            # Observe completion without cancelling the reader on controller
            # interruption. The outer canonical wait retains its ten-second bound.
            await asyncio.wait((task,))
        except BaseException as error:
            controller_error = error
        finally:
            release.set()
            if task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        release,
                        controller_error,
                    )
                except BaseException as error:
                    settlement_error = error
                if task.done():
                    try:
                        task.result()
                    except BaseException as error:
                        operation_error = error

        primary = controller_error
        for phase, error in (
            ("controller", controller_error),
            ("operation", operation_error),
            ("settlement", settlement_error),
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if phase == "operation" and isinstance(error, PermissionError):
                continue
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"consent_boundary_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert task is not None and task.done()
        with pytest.raises(PermissionError):
            if operation_error is not None:
                raise operation_error.with_traceback(operation_error.__traceback__)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Required controller model before native execution

The model must extract and execute the **exact controller block above**, from `task: asyncio.Task[Any] | None = None` through the final denial assertion, not a handwritten approximation. Supply the surrounding `h`, `case`, gate objects, fake clock/monkeypatch, `_reader` and `ApprovalFilter` as explicit model seams. Extract the actual unchanged `_tracked_worker` and `_settle_worker` definitions too; use a model registry and custody lookup, with only the release-proof function/selected wait fault seam stubbed. Keep actual asyncio tasks and explicit events for deterministic ordering. Models are not native tests and must not import production or run SQL.

Every allocated-worker model checks exact task registration, gate release on exit, exactly one settlement invocation, and that no normal path calls `task.cancel`. Successful proof removes exactly that worker; failed proof retains its registration and exact error object. No worker is passed to gather. Verify identity with `is`, not just exception type/string. Retain secondary exception objects and required phase notes. A no-worker construction failure has zero settlement calls.

| Case | Deterministic injection and required result |
| --- | --- |
| 1. Normal denial | Model reader records real-exit milestone, sets entered, waits release, then raises preallocated `PermissionError P`. Boundary patch follows entered; settlement starts only after completion. Final expected-error assertion consumes that same P, registration removed, diagnostics retain P. |
| 2. Unexpected model return | Same gate order, reader returns a sentinel. Successful settlement occurs first; final `pytest.raises` fails rather than publishing success. |
| 3. Unexpected operation error | Reader raises preallocated `ValueError O` after release; successful settlement. Controller raises the identical O outside the expected-denial block. |
| 4. Reader cancellation | Reader terminates with a controlled `CancelledError O`; no controller interruption. Preserve the actual captured cancellation identity as unexpected operation failure, never turn it into a passing denial. |
| 5. Entered wait failure | Inject a preallocated timeout/error C at the original entered wait while reader is pending. Finally releases gate, settlement handles the reader once, and identical C wins over any resulting child cancellation/error. |
| 6. Boundary patch failure | After entered, inject preallocated error C from the controller clock-patch call. Gate still releases in finally, settlement occurs once, identical C remains primary. Include a `PermissionError C` variant to prove it cannot satisfy the final reader-denial block. |
| 7. Controller cancellation during completion observation | Reader has entered/release but is held at a model-only completion gate. Cancel controller while it awaits `asyncio.wait`; verify child is not implicitly cancelled by that wait. It may be cancelled only when the real settlement helper starts. Preserve the caught controller cancellation identity and retain child/cleanup errors. |
| 8. Expected denial plus proof failure | Completed reader P; release-proof stub raises S inside actual settlement. Identical S is raised, P remains diagnostic, worker stays registered. Include `PermissionError S` to prove a settlement denial is not mistaken for reader denial. |
| 9. Unexpected operation plus proof failure | Completed O plus release-proof S. Identical O wins, S is in custody errors and diagnostics, secondary settlement note is attached; worker remains registered. |
| 10. Unexpected return plus proof failure | Reader returns sentinel, release proof raises S. Identical S wins; do not replace it with the later no-exception assertion failure. |
| 11. Controller plus operation plus proof failure | C already primary, completed unexpected O, real helper's proof raises S. Identical C wins; O is diagnostic with operation note; S remains exact custody error with the helper's cleanup note on C. Settlement's suppression with C must be modeled faithfully. |
| 12. Second interruption during settlement | Start with controller C; deterministically interrupt during the actual helper's wait. Helper retains the interruption in custody errors/notes and registry as applicable. C identity wins; no second settlement and no pending gather. |
| 13. Settlement interruption without controller failure | Reader already done; interrupt at settlement's await before proof/removal. The captured settlement interruption is primary after expected P (or secondary to unexpected O in a paired variant). Registration remains retained. |
| 14. Unresolved child | Existing controller C routes a genuinely pending, model-controlled child into settlement; inject the helper's bounded-wait result as not-done. Exact unresolved error remains in custody errors, C wins, task remains registered and is not result-inspected. Model-only teardown must subsequently release/drain this intentionally retained child without presenting that cleanup as production behavior. |
| 15. Reader failure before entered | Reader fails O before setting entered; original entered wait fails C. Earlier controller failure C remains primary and O is retained as secondary. Do not convert this into a matching reader denial merely because O is a PermissionError. |
| 16. Reader construction failure before allocation | `_reader(h)` raises C before producing a coroutine/task. Gate still releases, identical C is primary, registry unchanged, settlement called zero times. Do not model a registry-append failure by inventing ownership guarantees absent from the unchanged helper. |

Each fault seam must identify its exact await/phase and distinguish injected events from actual helper behavior. Avoid real two-/ten-second sleeps: use explicit event control and the documented bounded-wait fault seam. Model-only teardown is mandatory for intentionally unresolved tasks. The model's outer runner may bound itself, but must not claim coverage of the production canonical outer-timeout machinery, SQLCipher drain, filesystem locks, real authority graph, actual native exit or the full consent-year oracle. Save both failures and corrected reruns honestly; do not silently change the controller to make a model pass.

## ROOT review and execution gates

Independently review this exact controller/error policy and model proposal before application. Verify one changed definition / singleton case, five original SQL expressions and all original assertions/milestones, unchanged accepted helpers/imports, one tracked reader, exactly one reader settlement call, one canonical wrapper, no direct child cancellation or gather, and no altered shared timeout/authority/lifecycle. A runtime gate/error cannot serve as the intended PermissionError.

After exact-controller model acceptance and source/static review, ROOT alone may run the native singleton plus relevant accepted reader/composition controls in the existing bounded harness. Record selected IDs/count, hashes, terminal output and limits. The model is prerequisite evidence, not native proof. No static/model/native test was run while writing this proposal.

Only shell/JavaScript source reads/transcription and this Markdown write were performed. No source/application edit, Python/import/static/model/native/test/Git execution, installed access or network access.

