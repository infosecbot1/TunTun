# Direct memory history pure stage — root acceptance

2026-09-22: ACCEPTED SOURCE/OFFLINE for the exact two paths in
`owner-approval-direct-memory-pure-accepted.sha256`, uncommitted.

## Scope and evidence

Root fully read release/report/source (8acec8), entire unit test (11a5d9),
and independent review (bb71c2). Review Spec Compliant / Quality Approved;
no Critical or Important findings. Packet1562d98e is the full absent-baseline
increment; source e055b1cf and test25d04479 remained unchanged through review.

Root fresh exact command:
`.venv/bin/python -m pytest --noconftest tests/unit/memory/test_direct_approval_history.py -q --tb=short`
0690c9/session94152 -> terminal0efa22, exit0, 37 passed in1.71s.
Root Ruff check ab6bc5 and Ruff format --check40d25c on both exact paths exit0.
Root strict source mypy300714/session71709 -> db0fa7 exit0, one source clean.
Existing unused LocalAuthentication configuration note remains disclosed; the
independent Minor finding is retained for later authorized configuration cleanup,
not suppressed or treated as a production failure. Author report retains actual
36failed/1passed callable RED and final37GREEN provenance.

## Accepted versus still required

Accepted: direct semantic protocol/writer, exact input/request/target/time
validation, actual signer commitment and fixed evidence shape, legacy no-op,
error propagation, and scripted storage interaction/replay value behavior.

NOT accepted or inferred: real consumed-grant/current authority, production
wiring, same-UoW await revalidation, SQL first-slot/replay, source/result rollback,
cancellation, expiry or public terminal retry. These are the full six-path
feature's remaining integration requirements. No direct API completion, owner
approval GET, installed/home readiness, or full Phase1 completion claim.

No shared production or SQL fixture path was edited in this stage. Child remains
sole SQL owner. Full direct source release waits for accepted child handoff and
fresh beforecopies of the three existing paths; no automatic bootstrap manifest
advance. All root handles terminal; HEAD/index unchanged; no Git/install/live
systems/credentials/robot operation.

