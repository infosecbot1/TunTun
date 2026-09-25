# Actual global worker stale-scope diagnostic

2026-09-21. Root command75864 polled terminal exit0, toolchunk920cdf.
Actual PrivacyPostResponseWorker with production15s global deadline, actual
PrivacyAuthorityStore, existing in-memory job/component/effect fixtures. A subclass
of EffectPort only gates budget on two asyncio.Events; no network/DB/hardware.

Start global_reconcile_once(periodic_recovery) with closed native generation1;
await the actual budget effect entry, then reopen via the synthetic verified-owner
observation. In a second isolated run reopen and close again (generation2). Release
the budget effect and await the actual worker result. The worker's entry snapshot
is never revalidated after _start_and_collect before success accounting.

Observed exact outputs:

```text
reclosed=False initial_generation=1 current_generation=1 current_closed=False
receipt_closed=True receipt_generation=1 credited_sweeps=1
remaining_tasks=0
reclosed=True initial_generation=1 current_generation=2 current_closed=True
receipt_closed=True receipt_generation=1 credited_sweeps=1
remaining_tasks=0
```

This proves stale global completion attribution, not that budget rows were touched
or a real robot was safe. Required next worker change: capture exact closed native
epoch/generation/raw word once per attempt, propagate scope to concrete effects,
and reject changed observation before current global-success accounting/receipt.
An observation does not lock concurrent native transitions or authorize reopen.
Historical partial effects may remain valid; do not erase them or call them a
current global safety proof. Keep independent component/transport/budget/audit work.

All Tasks were joined in finally; no root process remains. No source/test edits,
dependency/network/listener/VPN/robot/credentials/installed DB/Git writes.
