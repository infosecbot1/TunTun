# Recovery factor transaction time Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. ROOT alone edits Python/runs checks; agents source-review.

**Goal:** Real moving-clock factor consumption produces the exact V1 shared timestamp, without allowing factors to expire before commit.

**Architecture:** RecoveryService owns one timestamp sampled after entering its writer. Private grant/presence consumption helpers share it; public methods retain their own clock behavior. Re-read actual consumed PIN expiry, then check fresh time after all audits immediately before commit. This prerequisite supports the actual same-UoW recorder, not a substitute for that unfinished integration.

**Tech Stack:** Existing Python/pytest/SQLCipher venv; no dependency changes.

**Execution checkpoint (2026-09-24):** Completed as the dedicated-action-only
compatibility amendment below. Six focused native cases pass across3/2/1 groups;
three existing connected controls and139 focused unit/contract cases pass. Genuine
initial RED3 and separate presence not-yet-valid RED1 are retained. Strict mypy3,
Ruff/format5 and diff checks pass. Full evidence/limitations:
`.superpowers/sdd/factor-time-root-verification.md`. Code blocks below preserve the
original proposal; the amendment and actual production files are authoritative.
The actual factor recorder, reservation and qualification are not completed here.

## Global Constraints
- Existing isolated live-cloud-production-composition branch; preserve dirty tree.
- ROOT-only Python;180s process groups,512MiB disk guard,max2 groups,unique private scratch,no bytecode/cache.
- No Git writes/install/network/installed data/native auth/listeners/VPN/robot/manual cleanup.
- Minor internal timestamp design preapproved. No schema/record/proof-policy change.
- Keep real factor producers, HMACs, audit, custody, rollback and one-time code semantics.

## Design and alternatives
The existing evidence demands PIN/presence/code/grant timestamps be equal.
Independently sampled real clocks violate this; fixed FakeClock concealed it.
Use a shared private transaction time plus final fresh expiry checks. A public
caller-chosen time is unnecessary authority; new V2 timestamp fields are a larger
schema/reader change and not required for one atomic operation.
Future scoped recorder checks run/candidate deadlines after its awaits and before
the same final commit check. It must not weaken freshness or release its scope lease early.

## Task1: Genuine native RED
- [x] Add the early-yield fixture preserving existing custody and untouched normal branches:
```diff
*** Begin Patch
*** Update File: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/owner_lockout_support.py
@@
-        if phase in {"snapshot_probe", "overflow_canonical", "overflow_session"}:
+        if phase in {"snapshot_probe", "overflow_canonical", "overflow_session", "factor_inputs"}:
@@
-        recovery = await services.recovery.consume(
+        if record_probe == "factor_inputs":
+            require_owner_observation(custody)
+            yield SimpleNamespace(
+                factory=factory,
+                clock=clock,
+                authenticator=authenticator,
+                services=services,
+                run=run,
+                scope=scope,
+                pin_id=pin_id,
+                code_id=code_id,
+                pin_grant=pin_grant,
+                presence=presence,
+                snapshot=lambda: _canonical_snapshot(factory),
+            )
+            return
+        recovery = await services.recovery.consume(
*** End Patch
```
- [x] Create tests/integration/storage/test_recovery_factor_writer_time.py:
```python
from __future__ import annotations

from datetime import timedelta

import pytest
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_original
from tests.integration.storage.test_owner_recovery_runtime import RECOVERY_CODE
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["factor_inputs"], indirect=True),
]


async def _consume(case):
    return await _canonical_await(
        case.factory,
        case.services.recovery.consume(
            case.pin_grant.grant_id, RECOVERY_CODE, case.presence, case.run.binding
        ),
    )


async def test_real_recovery_factors_share_one_writer_time_with_advancing_clock(
    lockout_case, monkeypatch
):
    case = lockout_case
    real_now = case.clock.now

    def ticking_now():
        case.clock.advance(timedelta(microseconds=1))
        return real_now()

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", ticking_now)
        grant = await _consume(case)

    async def read():
        async with owner_original(case.factory) as original:
            times = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT pin.consumed_at,presence.consumed_at,code.revoked_at,"
                        "recovery.issued_at FROM authentication_grants pin "
                        "JOIN local_presence_receipts presence ON presence.id=? "
                        "JOIN auth_credentials code ON code.id=? "
                        "JOIN authentication_grants recovery ON recovery.id=? "
                        "WHERE pin.id=?",
                        (
                            str(case.presence.receipt_id),
                            str(case.code_id),
                            str(grant.grant_id),
                            str(case.pin_grant.grant_id),
                        ),
                    ).one()
                )
            )
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return times

    times = await _canonical_await(case.factory, read())
    assert times == (utc_storage(grant.issued_at),) * 4
    assert grant.issued_at < case.clock.now()


@pytest.mark.parametrize(
    ("seconds", "denial"),
    [
        (61, "local_presence_receipt_expired"),
        (-1, "recovery_transaction_clock_regressed"),
    ],
)
async def test_recovery_rechecks_fresh_time_after_real_audits_before_commit(
    lockout_case, monkeypatch, seconds, denial
):
    case = lockout_case
    before = await case.snapshot()
    real_now, real_append = case.clock.now, case.services.recovery._audit.append
    offset, events = timedelta(), []

    def observed_now():
        return real_now() + offset

    async def append(uow, draft, **kwargs):
        nonlocal offset
        result = await real_append(uow, draft, **kwargs)
        if draft.action_code == "auth.recovery.grant_issued":
            events.append(draft.event_id)
            offset = timedelta(seconds=seconds)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", observed_now)
        patch.setattr(case.services.recovery._audit, "append", append)
        with pytest.raises(PermissionError, match=f"^{denial}$"):
            await _consume(case)
    assert len(events) == 1
    assert await case.snapshot() == before

```
- [x] Run all3 using boundedBase and fresh mktemp basetemp. Expect unequal actual
timestamps and missing expiry/regression denials; setup errors are not behavioral RED.

## Task2: Common time and fresh commit fence

Compatibility amendment: shared timestamp applies only to the exact dedicated
credential.owner_lockout.replace binding. Ordinary recovery preserves its public
factor consumers and post-presence issuance clock (test_recovery.py:490). Final
PIN expiry reads its actual context.consumed_at, not the later ordinary issuance
time. Both paths get final fresh expiry/regression validation. An additional real
ordinary-path native control must delay presence9 seconds and prove unchanged
issuance/expiry. Native RED dec0ad reproduced all3 proposed failures.
- [x] After genuine RED, apply with the dedicated-only compatibility amendment:
```diff
*** Begin Patch
*** Update File: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/auth/local.py
@@
     async def consume_in_uow(
@@
     ) -> AuthContext:
+        return await self._consume_in_uow_at(
+            uow, grant_id, binding, now=self._clock.now()
+        )
+
+    async def _consume_in_uow_at(
+        self,
+        uow: IdentityUnitOfWork,
+        grant_id: UUID,
+        binding: object,
+        *,
+        now: datetime,
+    ) -> AuthContext:
         supplied = _require_action_binding(binding)
-        now = self._clock.now()
         grant = await uow.run_sync(lambda tx: self._load_grant(tx, grant_id))
*** Update File: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/auth/local_presence.py
@@
     async def consume_verified_in_uow(
@@
     ) -> None:
+        await self._consume_verified_in_uow_at(uow, receipt, now=self._clock.now())
+
+    async def _consume_verified_in_uow_at(
+        self,
+        uow: IdentityUnitOfWork,
+        receipt: LocalPresenceReceipt,
+        *,
+        now: datetime,
+    ) -> None:
         receipt = _require_presence_receipt(receipt)
-        now = _require_aware_time(self._clock.now(), "local presence consume clock")
+        now = _require_aware_time(now, "local presence consume clock")
+        if now < receipt.issued_at:
+            raise PermissionError("local_presence_receipt_not_yet_valid")
*** Update File: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/auth/recovery.py
@@
-from tuntun_core.services.storage_time import utc_storage
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
@@
         async with self._uow_factory() as uow:
-            context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
+            # One linearization time for the atomically committed factor set.
+            now = self._clock.now()
+            context = await self._authentication._consume_in_uow_at(
+                uow, pin_grant_id, binding, now=now
+            )
             _require_pin_context(context)
-            await self._presence.consume_verified_in_uow(uow, verified_presence)
-            now = self._clock.now()
+            await self._presence._consume_verified_in_uow_at(
+                uow, verified_presence, now=now
+            )
@@
-            await uow.commit()
-            return issued.grant
+            pin_expires_at = await uow.run_sync(
+                lambda tx: _consumed_pin_expiry_in_tx(tx, pin_grant_id, now)
+            )
+            # After all factor/audit awaits, immediately before the single commit.
+            final_now = self._clock.now()
+            if final_now < now:
+                raise PermissionError("recovery_transaction_clock_regressed")
+            if final_now >= pin_expires_at:
+                raise PermissionError("auth_grant_expired")
+            if final_now >= verified_presence.expires_at:
+                raise PermissionError("local_presence_receipt_expired")
+            if final_now >= issued.grant.expires_at:
+                raise PermissionError("recovery_grant_expired")
+            await uow.commit()
+            return issued.grant
@@
-def _require_recovery_binding(binding: ActionBinding) -> ActionBinding:
+def _consumed_pin_expiry_in_tx(
+    tx: UnitOfWorkProtocol, pin_grant_id: UUID, consumed_at: datetime
+) -> datetime:
+    row = tx.exec_driver_sql(
+        "SELECT expires_at FROM authentication_grants WHERE id=? "
+        "AND assurance='pin_verified' AND assurance_source='pin' "
+        "AND consumed_at=? AND revoked_at IS NULL",
+        (str(pin_grant_id), utc_storage(consumed_at)),
+    ).fetchone()
+    if row is None or type(row[0]) is not str:
+        raise PermissionError("pin_binding_required")
+    return parse_utc_storage(row[0])
+
+
+def _require_recovery_binding(binding: ActionBinding) -> ActionBinding:
*** End Patch
```
- [x] Run same3 native cases, existing connected positive/rollback/history controls,
and pure focused helper/dependency tests; do not run unqualified broad-native fixtures.
- [x] Strict mypy3 production files, Ruff/format all changed files, diff check,
independent source review; save exact evidence and limitations. No commit step.

Self-review: no recorder completion claim, no new states, no shared clock mutation
in production, no fictitious consumption rollback. Time shifts occur after real
audit appends in denial tests; exact database snapshots must remain unchanged.
