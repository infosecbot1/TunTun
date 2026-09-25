# Known-committed start replay draft — root source review

2026-09-23. Source preparation reviewed only; NO import/collection/runtime release.

Root fully read report and all619 draft lines (6d8fdc/047fc2/31b204), matched all
four frozen hashes e70e5b, and independently checked current real bridge _ack,
repository start/pointer/coverage schema and migration0023 (e70e5b/9e2599/b6c645).
The core fixture obtains all positive rows/cursors from actual original start/
decision commit/exit/ack. Bound-but-unclaimed rollback acknowledgment agrees with
current _ack semantics; unbound issued start remains unclaimed. No fake outcome,
terminal row, cleanup_complete, replacement or successful cleanup is inserted.

12 functions /36 source-counted cases, ALL UNEXECUTED. Test-only _read verifies
the adopted core handoff/repository protocol; it is not the future production
workflow shell. Later genuine same-operation decision acknowledgments remain
allowed: adopted start lookup/verifier expose original tuple/key, not a new
revision authority. The genuine revision-at-read-exit case correctly observes
one actual decision issuance, not a lookup-generated mutation or SQL refresh.

Negative tamper uses actual schema-valid primitive values while deliberately
breaking semantic pointer/source/admission integrity; snapshots are taken after
corruption to prove no repair. The actual close barrier fences second lookup after
complete read exit; restored same-original cleanup and existing failed cleanup
owner are drained without claiming successful lifecycle proof. Native unknown and
incomplete outcomes stay fenced until legitimate known-commit exit/ack; unknown
cannot become rollback from missing or present source.

Frozen draft:
edb9d52def97f170cbef2d8785906d8d0c6e354d065b6a310bcfcc0568cd6ceb
Report:
0d2bba1d0461ffe0d026a4f76e10bc907efd304753ed4043b0a033f0a47f398d
Full added-file patch:
3190c0b2b7b807e21fd4bb3e391cefbf205254c910a5fbb6362a315565cd2710
Manifest:
f128651999fc3412682a651e8121850e136146cc44dab1e81586ecf79555cdb8

Draft ownership returns to ROOT and stays HELD/uncollected. Future increment A
requires explicit exact-hash file/runtime handoff, actual callable prerequisites,
genuine RED/GREEN, producer-shell/composition tests, independent implementation
review and fresh root verification. Field/type/import/formatter assumptions are
not runtime-validated by this review. Producer cancellation/partial-entry recovery,
full route/source replay, genuine terminal-session minimization and successful
replacement/removal/retirement proofs remain mandatory later prerequisites, not
counted here. All original full-objective gates and standing holds remain active.

