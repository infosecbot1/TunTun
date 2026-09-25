# Narrow closed-enrollment lease typing amendment

Source-only recommendation; no Python/source edits or runtime performed. Resolve the actual incompatible `__enter__` override without weakening annotations, adding an ignore, or changing the base lease contract.

## Recommendation

Use composition for `_ClosedEnrollmentLease`. A tiny private `_ClosedEnrollmentPositiveLease` inherits the real `_PositiveLease` **without overriding entry/exit**, adding only an explicit strong reference back to the closed-enrollment wrapper. This preserves the existing registry/lock/denied/retention implementation and roots the complete wrapper/original/factory graph when native release fails. The wrapper's independent `__enter__` can correctly return itself.

Do not genericize or widen `_PositiveLease.__enter__`: its existing direct callers at `deploy/installation_ownership.py:435–436,476–477,497–498` depend on `with lease as store` yielding `LockedOwnershipStore`. A generic return adapter would modify those established base contracts for a single new consumer. Composition is confined to the new module and two representation-specific test assertions.

## Exact production edits

In `apps/core/src/tuntun_core/deploy/owner_lockout_scope.py`, replace the existing class header with these two declarations (future annotations and `ReleaseLayout` are already imported):

```python
class _ClosedEnrollmentPositiveLease(_PositiveLease):
    def __init__(self, owner: _ClosedEnrollmentLease, layout: ReleaseLayout) -> None:
        super().__init__(layout.database)
        self._owner = owner


class _ClosedEnrollmentLease:
```

Inside `_ClosedEnrollmentLease.__init__`, replace only:

```python
        super().__init__(layout.database)
```

with:

```python
        self._positive = _ClosedEnrollmentPositiveLease(self, layout)
```

Preserve the existing `_layout`, `_factory`, `_provenance`, `_store` and `_original` initialization. Add the following exact forwards after initialization:

```python
    @property
    def quarantined(self) -> bool:
        return self._positive.quarantined

    @property
    def _denied(self) -> bool:
        return self._positive._denied

    @_denied.setter
    def _denied(self, value: bool) -> None:
        self._positive._denied = value

    def retain_unreleased(self, originals: tuple[object, ...]) -> None:
        self._positive.retain_unreleased(originals)
```

Replace the wrapper entry body with:

```python
    def __enter__(self) -> _ClosedEnrollmentLease:
        self._store = self._positive.__enter__()
        return self
```

In its existing typed `__exit__`, replace only `return super().__exit__(kind, error, traceback)` with:

```python
            return self._positive.__exit__(kind, error, traceback)
```

Keep the current primary-preserving `except BaseException` and `raise ... from None`. Keep `bind_original`, `require_scope_in_uow`, `close_original`, `ClosedEnrollmentAuthority` and signed-record reader unchanged. In particular the current `self._denied = True` in exhausted `close_original` now sets the actual registered positive lease's flag; it does not maintain a disconnected copy. There is no new cleanup implementation or outcome inference.

The strong graph is now: `_POSITIVE_QUARANTINE` → actual `_ClosedEnrollmentPositiveLease` → `_owner` wrapper → exact `_original` and `_factory`. The contained positive lease also owns its original `OwnershipStore.locked()` context and any `retain_unreleased` inventory. The `_owner` reference is established before registration, lock acquisition or native entry. Successful base exit releases/removes the actual positive lease as before; exhausted cleanup remains denied/registered until process exit. The harmless mutual references are not authority and do not replace the actual registry root.

## Exact existing test adaptation

Only `tests/fixtures/owner_lockout_terminal_probe.py` directly assumes that the wrapper itself is the positive-registry entry. At both existing occurrences (current lines 145 and 170), replace:

```python
    assert any(item is lease for item in _POSITIVE_QUARANTINE)
```

with:

```python
    assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
    assert lease._positive._owner is lease
```

These retain the exact identity/strong-root oracle; do not replace them with a truthy registry/count check. Preserve every original/factory/native guard/lock/close-attempt/no-readback/no-deletion/primary assertion and the child report unchanged.

No other staged test changes are required for this amendment. `test_owner_lockout_closed_scope.py:90–113` still delegates unresolved-original retention via `lease.retain_unreleased`; its negative-case `_original` and `not lease.quarantined` assertions at 332 remain valid. `_denied`, `_store` and `_original` reads in the terminal child retain their exact meaning. Existing class-method monkeypatches on `_ClosedEnrollmentLease` in scope/readback tests still target the same wrapper. No public port or committer changes are necessary to solve this override issue.

ROOT retains the existing finite scope/terminal/readback tests and strict typing checks; no new selector or matrix is added here. Other typing corrections in the graph remain independent.

## Inspected pins

- `deploy/owner_lockout_scope.py`: `57d1db2942f4947a66d2f91d179f6dd8ef2cec6d2973592440d48caa29b300e1`.
- `deploy/installation_ownership.py`: `4c2da77602c84f99d1f03b304cc6d780628c18ddfdfe3531ab83ccfc100d3817`.
- `tests/integration/storage/test_owner_lockout_closed_scope.py`: `014150c5c7357df91e0d8393a1e3edd45e609d19879317320d7b2a31b59a6cfc`.
- `tests/fixtures/owner_lockout_terminal_probe.py`: `eb862959aba338cf4dda57ab9619d8603f6f67f2b71ccf31e2eb4aeeae770da3`.

The first two paths are under `apps/core/src/tuntun_core/`. This amendment supersedes only the new wrapper's inheritance representation, not the original custody or signed-scope behavior.
