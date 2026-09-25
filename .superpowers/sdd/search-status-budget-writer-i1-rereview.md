# Owned budget writer — I1 source re-review

2026-09-23. **I1 resolved at the bounded source-review level. C0 / I0 / M0.**
The original review66929cd5 remains preserved. This re-review covers only its
partial-entry recovery correction and new tests, not a fresh full-branch review
or runtime/production acceptance. Covering gate73236 is pending in the exact
author-report snapshot reviewed below.

## Correction and regression assessment

Both owned write and committed-read wrappers in
`apps/core/src/tuntun_core/services/budget/guard.py:593` and `:725` now inspect
the genuine original outcome and attempt that original's `aclose()` outside
`if entered`. This covers entry failure after actual BEGIN when native entry
cleanup leaves the connection/ownership incomplete. The recovery remains in the
original task and uses the existing object; no transaction broker, replacement
UoW, cleanup owner or retry loop was introduced.

`__aexit__` remains conditional on successful entry. Write acknowledgment remains
conditional on actual binding. Thus recovering an unbound original still cannot
manufacture an acknowledged rollback or permit retry. The selected primary is
re-raised even after successful recovery; a recovery failure contributes only the
existing fixed secondary note. The committed-read path retains its original
committed write acknowledgment and does not return a value from failed entry.
The previously reviewed post-read exact-owner check remains unchanged.

I compared the revised control flow with actual native `__aenter__`, `_finish_exit`,
`aclose`, terminal ownership release and sync `close`/`_terminate`. Native `aclose`
uses sync `close`, rather than invoking sync `__exit__` again. It is also safe for
the genuine pre-BEGIN/no-outcome path: when no sync object exists it performs
only the existing terminal ownership-release handling. No native mechanics changed
in this correction. Previously successful-entry exit/recovery/ack ordering is
preserved; only the previously skipped recovery branch is extended.

## New regression tests and teardown

Read every assertion and the full surrounding test control flow in
`tests/integration/search/test_search_status_budget_shell.py:332` onward.
The new parameterized test covers both write and committed read. It runs actual
sync BEGIN on a real original, then raises a selected primary and fails the first
native exit. Transparent recovery instrumentation checks exact original identity,
same task, live original sync object, held writer lock and incomplete outcome
before invoking real `aclose` and observing the actual sync `close`.

Assertions run before fixture teardown: exactly one new original, exactly one
native exit fault and sync-close recovery, complete original exit, released lock,
original primary identity, exact opaque note and entire-note payload absence.
Negative tripwires reject callback execution, async exit, commit, claim, bind,
acknowledgment and retry during the failed-entry path; all remain unused.

After restoring faults the tests compare the whole database and cursor. The
write case remains unclaimed and rejects retry/resume. The committed-read case
retains the exact prior outcome/token and completes a subsequent genuine
read-only replay. The outer `finally` executes after the monkeypatch context
restores all seams, then closes actual originals in the owner task even if the
production-recovery assertion fails. No new child task, thread barrier, unbounded
task join or substitute cleanup success was added.

## Evidence and limits

The complete updated author report distinguishes genuine focused RED
97196/786dc5 (both recovery-before-propagation assertions failed) from fixture
expectation correction41336/5d202f (sync close versus sync exit), then records
focused GREEN87757/5b28cf: 2 passed, 32 deselected, 1 warning. All three used
the exact reported `-k partial_entry` command. The reported fixture correction
matches the actual native control flow and retains the meaningful assertions.
The report also records v2 Ruff18/format18/mypy7 and keeps covering73236 pending.
V1 combined603 and prior storage/persistence receipts remain historical coverage
with the disclosed bounded reuse, not v2 runtime proof from this reviewer.

I inspected source and the named author-report receipts only; I did not execute
Python, SQL, imports, collection, static checks or tests, and did not independently
observe their terminal tool output. Root retains execution-evidence adjudication.
No production/test edits, Git, external/device/credential actions, cleanup or
children were used. Only this new report was written. Previously required later
composition, route/receipt/validation/lifecycle/restart, caller-fixture migration,
Gate B and installed/home/soak/trial/release work remains mandatory. The passing
source re-review grants no source/runtime acceptance or full-objective completion.

## Frozen identity

Initial c1faf0 and final ff9448 checks matched all 18 v2 manifest entries. Comparison
with v1 shows only guard.py and the shell test changed; their captured correction
before-images match v1. No concurrent source change was observed.

```text
51afb4bdfdb818411ca89a40382af5adbd32d1dce75eb7705f8175f161023c3b  search-status-budget-writer-implementation-report.md
6d3b58e2951d33b0e4399877fcfe8ed024e129003f65b90d74f6103a2dab471c  search-status-budget-writer-implementation-i1-correction.patch
71c13ec043abc2fb3ab677e6f4b80274ea26837e9ce055f50402ffa8eb66e90f  search-status-budget-writer-implementation-v2-final.sha256
b600936bdd075262b1dc4ea22a8467c0d930ae407a487f49d443448756e5a008  search-status-budget-writer-implementation-v2-full-context.patch
382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1  apps/core/src/tuntun_core/services/budget/guard.py
d54ced28b64aaab8cfc645fb1d40668189aae35f06fcae10de2a5ce14e31838c  tests/integration/search/test_search_status_budget_shell.py
37b18b0fb796a534f5bb12b29e8254e0e07f49f750fb4b7d79bcf0ad6ad0d4ad  correction-before guard.py
8f8e598009b5ae719842c3e7f2dd441bf0358a6ab28744fc9a4ff7d6502417b7  correction-before test_search_status_budget_shell.py
```

Artifact names above resolve under `.superpowers/sdd/`; source paths resolve from
the assigned worktree. Original controlling review brief remains d401ab1a and the
original review report remains66929cd5. Final report/gate updates are separate
evidence and do not alter this reviewed source identity.
