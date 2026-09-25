# C2 v1 review — root adjudication

The v1 packet is not accepted. Root main-read independent report02c918, all1998
packet lines (prior1–520, de91b4, ecf513,22fee2), and actual affected source1d9477.
Root fresh v1 gate68599->786a18 passed469 in45.74s; strict ebb04d, Ruff a3c54a,
format c0d9db pass. These tests do not cover the newly identified contradictions.

I1 is a missing signed request/event actor equality, not new current authority.
I2 is supported by actual local_memory expiry writer820740/c94cd1 and migration
0005 constraints3ae207: pending decision columns are null; terminal time/actor
are present; actual elapsed expiry writes its transition after the deadline.
I3 must check every retained cancellation association, not first insertion order.
I4 is supported by actual atomic external completionc8c2de: succeeded claim and
executed proposal are written together. Missing optional claim remains allowed;
present contradictory completion does not. Actual revoked-state vocabulary is
cancelled_subject_revoked/settled_subject_revoked, not a new generic revoked enum.
M1 adds prepared.created_at<=observation without assuming action/admin sessions
or source/preparation creation order. M2 requires real intended-memory.propose
pairing and accurate coverage claims; display-kind passthrough is not an actual
action-family matrix.

Original author released for regression-first corrections in pure history/new
verifier tests (existing snapshot tests only if needed) and report/test-note.
Shared domain7e37c810, event repository/port/storage tests remain frozen. All old
root pure/static handles terminal. No SQL, production hooks, GET or installed
claim. Independent rereview and fresh final-byte verification remain required.
