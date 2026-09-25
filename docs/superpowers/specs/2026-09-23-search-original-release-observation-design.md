# Original async UoW full-release observation

Adopted small internal observer extension, 2026-09-23. Implementation is not yet
released. This is part of fixing ordinary search cleanup ownership and does not
alter transaction behavior, persistent data, authority or public household APIs.

## Need and decision

Search cleanup will retain its exact native original before awaiting entry. Entry
can fail before sync UoW creation, leaving `transaction_outcome=None` even after
successful cleanup. None alone is ambiguous. Existing native tests intentionally
preserve this outcome API. The native private `_terminal_release_complete` already
tracks SQL closure, owner/lock release, source release and task-owner clearance.

Options: permanently leave all such attempts pending (incomplete liveness); infer
release from None or unlocked state (insufficient evidence); expose the existing
full-release bit through a separate read-only observer (selected).

## Exact API

In `services/transactions/protocols.py`, add a runtime-checkable protocol named
`AsyncUnitOfWorkReleaseSource` with one read-only property:

```python
@runtime_checkable
class AsyncUnitOfWorkReleaseSource(Protocol):
    @property
    def terminal_release_complete(self) -> bool: ...
```

On native `AsyncUnitOfWork`, add:

```python
@property
def terminal_release_complete(self) -> bool:
    """Whether this original has completed every native release stage."""
    return self._terminal_release_complete
```

No setter, invented snapshot, write permit or extra state. Preserve all existing
TransactionOutcome fields/states and its None behavior. Do not extend the general
sync/async write protocols, reserve an early transaction ID or change the timing
of any native release stage. The accessor is observation, not an ownership test.

The subsequent lifecycle orchestration must read the exact retained original
after entry settles and its owning task performs cleanup. The no-created-transaction
branch requires outcome None plus this property exactly True and no bound/claimed
worker; it does not report rollback. Existing not_started/active/committed/
rolled_back/unknown outcomes still follow the actual transaction ID and full-exit
rules. No native flag can authorize a replacement owner or retry by itself.

## Verification contract

Real migrated SQLCipher, real async factory and same-task recovery. New assertions
must first fail on the absent observation. Cover close-before-entry and repeated
close; lock-wait cancellation without releasing another original's lock;
claim-owner versus sync-construction failure and correct release counts; actual
failed BEGIN/not_started and successful BEGIN/partial entry with a real ID;
preallocation and entered-transaction source-release failure after unlock; foreign
recovery rejection and original-task recovery. Full-release remains false through
every incomplete stage and turns true only after all native cleanup finishes.

Tests may delegate/inject native faults, but may not manufacture positive outcomes,
replace the lock with a fake or use another task to repair an owned original. Keep
existing source retention, cancellation, primary-error and outcome tests intact.

## Scope and holds

Only protocols.py, async_unit_of_work.py and explicitly selected native test files
are in implementation scope. No new dependency, Git writes, schema/signing/consent/
identity changes, network, installed state, credentials, robot or VPN operations.
Use existing isolated worktree/venv and one named runtime owner. This spec is not
an implementation plan/release, completed ordinary cleanup or full Phase 1 claim.
Native source evidence: .superpowers/sdd/search-unsent-preentry-exit-source-findings.md.
