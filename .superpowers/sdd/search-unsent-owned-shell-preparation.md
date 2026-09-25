# Owned route shell — code-plan preparation

2026-09-23. Root source preparation, NOT an implementation release. Read with
the adopted `2026-09-23-search-owned-route-removal-design.md`. The full plan must
combine this shell with the exact bridge, repository, guard, fixture and fault
test code; this document alone is not executable project scope.

## Shell boundary

Add TYPE_CHECKING imports for `_OperationHandoff`, `_Record`, `_Cleanup` and
`SearchCloseReason` in route_authorization.py. Use the existing `suppress` import
for a content-free secondary note helper. Native original protocol/type
alignment belongs in the bridge/port code: factory return remains the same
actual original and the route note operation validates the separate release
observer without widening general transaction-write protocols.

The planned helper and method below are exact code, subject to checking the final
bridge spellings before inclusion in the complete plan. This uses manual entry
only to retain the factory original before its await; every successful entry
still receives its actual native exit, and failed entry receives same-task close.

```python
def _route_cleanup_error(
    primary: BaseException | None, secondary: BaseException
) -> BaseException:
    if primary is None:
        return secondary
    with suppress(BaseException):
        BaseException.add_note(
            primary, f"additional search route cleanup failure: {type(secondary).__name__}"
        )
    return primary


# Method on SearchRouteTurnLifecycle.
async def close_owned_turn(
    self,
    *,
    handoff: _OperationHandoff,
    record: _Record,
    cleanup: _Cleanup,
    reason: SearchCloseReason,
) -> None:
    handoff._cleanup_owner(record, cleanup)
    if handoff.routes is not self:
        raise PermissionError("search_cleanup_owner")
    if type(reason) is not str or reason not in _SEARCH_ROUTE_CLOSE_REASONS:
        raise ValueError("search route lifecycle close reason invalid")
    token = handoff._status_prepare_route_removal(record, cleanup)
    try:
        original = handoff._uow_factory()
    except BaseException as primary:
        try:
            handoff._status_abandon_route_preparation(record, cleanup, token)
        except BaseException as secondary:
            _route_cleanup_error(primary, secondary)
        raise

    primary_error: BaseException | None = None
    entered = False
    bound = False
    acknowledgment = "unresolved"
    try:
        handoff._status_note_route_original(record, cleanup, token, original)
        await original.__aenter__()
        entered = True
        handoff._status_bind_route_original(record, cleanup, token, original)
        bound = True
        await original.run_sync(
            lambda db: handoff._status_repository.capture_route_removal_in_uow(
                db, preparation=token
            )
        )
        ownership = handoff._status_seal_route_removal(record, cleanup, token)
        if ownership is None:
            await original.rollback()
        else:
            await original.run_sync(
                lambda db: handoff._status_repository.remove_route_source_in_uow(
                    db, ownership=ownership
                )
            )
            disposition, subject_id, revoked_ids = handoff._status_route_effect(
                record, cleanup, token
            )
            # The accessor validates disposition and all effect data against
            # the retained claim/candidate. The shell supplies no target IDs.
            assert disposition in {"unsent", "sent"}
            await self._revocation_effects.schedule_after_commit(
                original,
                event_id=self._event_id_factory(),
                subject_id=subject_id,
                purpose=ConsentPurpose.WEB_SEARCH.value,
                revoked_route_authorization_ids=revoked_ids,
                now=_trusted_route_boundary_now(self._clock()),
            )
            await original.commit()
    except BaseException as error:
        primary_error = error
        if not bound:
            try:
                handoff._status_route_entry_failed(record, cleanup, token, original)
            except BaseException as secondary:
                primary_error = _route_cleanup_error(primary_error, secondary)
    finally:
        try:
            if entered:
                await original.__aexit__(
                    None if primary_error is None else type(primary_error),
                    primary_error,
                    None if primary_error is None else primary_error.__traceback__,
                )
            else:
                await original.aclose()
        except BaseException as secondary:
            primary_error = _route_cleanup_error(primary_error, secondary)
            # Bounded same-task recovery of the same original, never a new
            # factory result or a shield-created replacement task.
            try:
                await original.aclose()
            except BaseException as recovery_error:
                primary_error = _route_cleanup_error(primary_error, recovery_error)
        try:
            acknowledgment = handoff._status_ack_route_original(record, cleanup, token)
        except BaseException as secondary:
            primary_error = _route_cleanup_error(primary_error, secondary)
        if acknowledgment == "unresolved":
            try:
                handoff._status_route_recovery_failed(record, cleanup, token)
            except BaseException as secondary:
                primary_error = _route_cleanup_error(primary_error, secondary)
    if primary_error is not None:
        raise primary_error
    if acknowledgment not in {"committed", "checked_empty"}:
        raise PermissionError("search_status_pending_recovery")
```

## Root review obligations before release

- The note operation must retain the exact real original without reading a native
  outcome prematurely. A malformed factory result is rejected, but a valid native
  original must not become unretained if a later observation raises. Test note
  failure separately if protocol validation can invoke a callback.
- A test delegate that raises after a successful active bind must not cause
  `_status_route_entry_failed` to clear that bound state; that method rejects
  the downgrade, the same original is closed, and its real rollback can settle.
- Ack failure is retained/pending even if native release succeeded. Do not turn
  delivery of an exception or a result into known transaction outcome.
- This shell never waits on its own settlement signal. `_clean` observes the
  preceding ordinary attempt only, and later waiters inspect unresolved state
  after the done failure signal.
- Early-close and per-scope handoff call sites, pending finish retention and
  fallback owner retention must change in the same implementation unit. They
  are not supplied by adding this method alone.
- Empty permit absence is allowed only after token-only bridge seal has proved
  checked-empty. Optional ownership in repository deletion remains forbidden.
- Shared lifecycle's historical factory is intentionally unused by this method.
  A raising trap on it plus genuine handoff factory proves the wiring in tests.
