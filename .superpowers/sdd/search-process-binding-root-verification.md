# Process/native-target admission repair — ROOT verification

2026-09-24. Mandatory process guard behavior is verified offline. The full frozen
compatibility selection is NOT green and the full process slice/Phase1 is NOT
accepted as complete. Five pre-existing cancellation/cleanup failures remain.

## Fresh post-format evidence

- ROOT complete finite30-selector selection: session43476, terminal39910e,
  exit1, **76 passed / 5 failed / 2 warnings in53.51s**. It includes all three
  original production baseline cases and all new guard tests. No known failure
  was excluded, reclassified as xfail or changed into a denial assertion.
- ROOT Ruff24:6a6b58 PASS; format24:0f51e8 PASS.
- ROOT strict mypy5, no incremental cache:session10183 terminal3cfd82 PASS.
  Existing unused LocalAuthentication override note remains.
- Raw ROOT command/result/poll objects:search-process-binding-root-terminal.json,
  SHA25680540dbbf2f3d4cf5f0b72c53826414001cf18ab2b79a53d6c3e89641f0e544a.
- All24 final source hashes match before/after ROOT gates (8004b2/d205a3).
  Final manifest efc209959e800c6dc98c01fb38709c4ab89106228c5c9eb7f5a052e19b953d64;
  task-only diff ba32fad87a8aa772159d1c1108513e33b38a0e4fff5d88df5324ec0c6d27855c.
- Accepted lifecycle and acquisition test unchanged90d6056f/0c78e4b3 (1a0eed).
  HEAD unchangedf779ee813929fdcf142d4adc681d2704c83f3a09 (d05295), index empty0b6a5a.

The first genuine released-lease and wrong-native-database regressions failed
before this code (1760b7); those exact assertions now pass alongside the held-
correct-target control. Supporting tests verify no second verification connection,
no writes during successful qualification, same-engine foreign factory rejection,
copied-acquisition rejection, wrong epoch/closed original, missing guard and
immutable one-shot guard configuration. One new supporting test originally used
the wrong registry error string; its correction was source-reviewed against the
already accepted lifecycle implementation, with the initial failure preserved.

## Independent source review

owner_lockout_transaction_plan reread main-authored16 against source checkpoint,
then the final hash set. Verdict: Spec Compliant / Quality Approved for mandatory
guard implementation, C0/I0/M0. Only imports/wrapping/unused import removal and the
approved test-string correction followed initial review. It explicitly excluded
its own companion8 from independent approval. ROOT independently reread all8
final companion diffs0ced07/6ae525 and found no blocking source issue. No reviewer
runtime is claimed; fresh ROOT behavior evidence is above.

## Unresolved failures — no safety waiver

The selected three search budget-drain cases, global reconciliation search case
and transport cancellation case still fail with search_status_pending_recovery /
operation_coverage_unproven and downstream safety errors. Exact saved beforeimage
overlay513c39 reproduced all5:22 hashes verified,12 mapped paths loaded including
all9 required originals, no working-file swaps or new guard import. ROOT read
the complete result e468e8. Full current compact trace7be192 also retained.

Real route removal does not supply an authenticated terminal interruption/failure
source; transport also uses an explicitly recording-only lifecycle fixture. The
existing terminal-source requirement must remain intact. This repair proves
process admission, not terminal cleanup, source adoption, restart recovery or
successful cancellation. See search-process-binding-cancellation-checkpoint.md.

## Next work and authority

Durable subject-binding sidecar, real capture-compatible positive fixtures,
target-only quiescence, connected deletion and restart qualification remain.
Connected deletion acceptance remains7/8 HELD. Gate B's three genuinely major
audit lineage/legacy adoption/version-retention decisions were asked separately
via asynchronous questions; no preselected answer is approval. No Gate B schema,
metadata, restore or producer activation is authorized by this report.

All ROOT and implementation runtime handles are terminal. ROOT owns idle runtime;
main worker is SOURCE ONLY rebasing the durable follow-on plan. No Git writes,
dependencies, installed state, network/provider/native credentials, robot or VPN
actions occurred. After real ENOSPC, storage recovered enough for bounded gates;
latest df4e3d82 has670MiB available. Do not delete evidence/user data or launch
large gates while storage is constrained. Full goal remains ACTIVE and unfinished.
