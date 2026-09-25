# Search process binding implementation handback

Implementation complete within the adopted 24-path scope; **not full gate acceptance**.
All worker runtime handles are terminal. Runtime ownership returns to ROOT.
The five pre-existing cancellation/privacy failures remain unresolved, with no
expected-failure conversion, positive-assertion relaxation, or cleanup bypass.

## Implemented boundary

Mandatory actual-start verification binds the original async UoW and sync transaction
to the retained exact factory/executor/transaction lock, configured native database
target and genuinely acquired CoreProcessLease. Real production composition installs
the guard; missing guard, copied acquisition, foreign factory, wrong epoch, closed
original, released original lease and wrong configured database deny. Verification
uses the original transaction and opens no extra connection. Existing subject/start
checks are preserved. There is no optional production process fallback.

All 22 existing beforeimages are retained under search-process-binding-before;
two new files were absent. Main 16 and companion 8 had disjoint ownership. Final
task-only delta: search-process-binding-review-diff.patch. Exact final 24-file
manifest: search-process-binding-final.sha256. No lifecycle.py, migration,
sidecar, subject-capture fixture activation or unrelated production edit.

## Verification evidence

Full raw command/poll/result objects: search-process-binding-terminal.json.

- Primary genuine production TDD baseline: ROOT retained two behavioral RED denials
  (released lease and wrong native target) with held/correct-target positive control,
  refreshed 1760b7. Assertions preserved.
- Primary gate initially 8 passed / 1 failed (61ea05): copied acquisition correctly
  raised core_process_lease_not_acquired, not the planned not_held regex. ROOT approved
  exactly that supporting test regex correction; no production change. Rerun:
  **9 passed**, 74b5d9.
- Original/readback compatibility: **8 passed**, ced664.
- Financial/route/answer compatibility: **18 passed**, 6df653.
- Data-lifecycle and accepted subject compatibility: **13 passed**, f87386.
- Graph/workflow compatibility: **25 passed**, 609229.
- Guest compatibility: **3 passed**, bb1b5e.
- Total successful selected cases: **76**. These behavioral results precede final
  mechanical formatting; ROOT fresh verification is still required.
- Exact 24-file Ruff and format checks: **passed**, e59c39. Initial Ruff 17 findings
  were only import ordering, one now-unused uuid4 import, and line wrapping; fixed
  within owned changes. Formatting diff was read before applying.
- Exact 5 production files, strict mypy with no incremental cache: **passed**,
  371c94. Existing unused LocalAuthentication override note only.

## Known unresolved compatibility failures

Exact cancellation/privacy group has **5 failures**, initial 76e62d output truncated.
Authorized short-trace rerun 7be192 preserves complete chains: three budget-drain
tests and transport cancellation deny with provider_operations_unproven; global
handoff close denies with search_status_pending_recovery.

Authorized beforeimage diagnostic 513c39 (session 68789 terminal) reproduced the
**same five failures**: all 22 saved-byte SHA values verified, 12 distinct mapped
paths loaded including all nine required originals. Both canonical and top-level
pytest aliases were overlaid; no new guard import and no working-file swap.
Launcher: search-process-binding-beforeimage-diagnostic.py. This observation
establishes the failures predate this slice, not that cleanup is complete or that
the full compatibility gate passes. Pytest source snippets used current canonical
linecache despite compiled beforeimage line numbers; loaded-byte hashes and
exception chains are the evidence, not those displayed snippets.

Genuine route lifecycle lacks a terminal completion proof at these boundaries;
transport additionally uses an explicitly no-proof test resource. Production
continues to retain pending recovery/coverage faults. No repair was authorized or
implemented here.

## Scope, storage and handback

Main frozen plan a4ae4f0f04ea2a6d412e7d5a535cfd246960045cb8a4e3a74f1d8104171e9687;
companion da6d554768f32baa1e49b637b509600d34f869af7d4e88d77f6799b9f82271b7.
Source checkpoint was fully read by ROOT before any gates; independent main-source
review reported no correctness findings. Final ROOT verification/review is pending.

A disk-full approval-system failure interrupted one evidence write, not a test.
Work stopped without deletion or bypass. After ROOT verified recovered storage,
the exact retained raw result was persisted. Subsequent authorized launches checked
at least 512 MiB available. No network, installed state, native credentials,
dependencies, Git writes, robot or VPN actions occurred.

Skills used: executing-plans, test-driven-development, verification-before-completion,
systematic-debugging and using-git-worktrees; ROOT coordinates independent SDD review.
The existing linked worktree was used. No full durable binding, restart, target
quiesce, deletion success, native-safety or Phase 1 completion claim.

**All runtime terminal; ownership returned to ROOT. No further worker runtime.**
