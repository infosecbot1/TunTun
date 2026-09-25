# Closed-enrollment lease typing amendment review

## Verdict

Accept the bounded source amendment `28f8a6cc1127db7c8365e2a02c5da89c5579ab9654c50e6dab847b835bbb2ea9`. No actionable P1/P2 defect found. This is approval of the stated composition correction and two exact identity-oracle adaptations, not runtime or connected lockout acceptance.

## Independent checks

- Actual `deploy/installation_ownership.py::_PositiveLease.__enter__` returns `LockedOwnershipStore`. Its direct installed-ownership callers use that result as the store. Current `_ClosedEnrollmentLease.__enter__` instead returns its wrapper, so its inheritance override is genuinely incompatible. Removing that inheritance and retaining a contained positive lease fixes the mismatch without changing the base return contract or weakening annotations.
- `_ClosedEnrollmentPositiveLease` inherits actual entry/exit unchanged. Base construction creates the lock context but does not enter it or register the instance. The `_owner` reference is therefore installed before `_POSITIVE_QUARANTINE.append`, lock acquisition, or native entry. The registry's rooted instance strongly reaches the wrapper and its exact `_original`, `_factory`, layout and store; the wrapper also reaches the contained lease.
- The wrapper `_denied` getter/setter operates on the registered positive lease's actual field. Exhausted `close_original` therefore still prevents base exit from releasing the lock/removing the root. `quarantined` and `retain_unreleased` forward the genuine base behavior, including setting denial and retaining supplied original identities before aggregate merging. No fabricated terminal result or new cleanup path is introduced.
- Wrapper entry stores the real locked store and returns itself. Wrapper exit forwards the original exception triple and retains the existing primary-preserving exception handler. The base's successful release/removal, failed-entry removal, quarantined refusal, and original exception propagation remain intact. Mutual references are not used as authority or a substitute for registry rooting.
- Actual `test_owner_lockout_closed_scope.py` uses wrapper methods/properties (`bind_original`, `require_scope_in_uow`, `retain_unreleased`, `_original`, `_store`, `quarantined`). All remain present with the same meanings. Its class-method monkeypatch continues to target the wrapper. No test depends on the wrapper being an instance of `_PositiveLease`.
- Actual terminal probe has exactly the two stated registry-identity assertions. Replacing each with `item is lease._positive` plus `lease._positive._owner is lease` retains the exact rooted graph before and after genuine fixture teardown. All original/task/factory/native/lock assertions, three-close-attempt oracle, zero readback, primary identity, refusal to dispose/unlink and normal child-exit behavior remain unchanged. Scope/readback tests need no representation adaptation beyond those two child sites.

The amendment leaves signed-record verification, scope projection, same-original binding, factory identity, committer control flow and public protocols unchanged. It adds no selector, matrix, policy or source producer. Other graph typing issues are neither resolved nor waived by this review.

## Inspected source pins and limits

Paths below are relative to the workspace; production paths are beneath `apps/core/src/tuntun_core/`.

| Source | SHA-256 |
| --- | --- |
| `deploy/owner_lockout_scope.py` | `57d1db2942f4947a66d2f91d179f6dd8ef2cec6d2973592440d48caa29b300e1` |
| `deploy/installation_ownership.py` | `4c2da77602c84f99d1f03b304cc6d780628c18ddfdfe3531ab83ccfc100d3817` |
| `tests/integration/storage/test_owner_lockout_closed_scope.py` | `014150c5c7357df91e0d8393a1e3edd45e609d19879317320d7b2a31b59a6cfc` |
| `tests/fixtures/owner_lockout_terminal_probe.py` | `eb862959aba338cf4dda57ab9619d8603f6f67f2b71ccf31e2eb4aeeae770da3` |

The actual scope/terminal consumers and existing terminal-readback plan were inspected, not executed. Only this review Markdown is authored; no Python edits/imports, tests, runtime, Git or network operations occurred. ROOT retains the existing finite runtime and strict-typing gates after applying the amendment.
