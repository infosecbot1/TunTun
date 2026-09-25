# Core time issuer health revalidation — root acceptance, 2026-09-23

Status: ACCEPTED SOURCE/OFFLINE for this bounded async repair. Full commissioning,
native trusted-time authority, home readiness and Phase1 remain incomplete.

## Exact scope and preserved behavior

Task1 complete, uncommitted per standing Git hold; HEAD unchanged
f779ee813929fdcf142d4adc681d2704c83f3a09 (0f47c2). Root revalidated isolation
e6c31d/b447e2 and clean before/source hash3addc4 with absent testc88c16 before release.
Only production insertion is eight lines in
apps/core/src/tuntun_core/adapters/reachy/time_issuer.py (7878d4).
New tests/unit/reachy/test_core_time_issuer_health.py contains19 regression cases.

The issuer now re-observes synchronized/no-step authority after awaited sequence
reservation, rechecks endpoint immediately, validates exact-positive generation
and compares it with the original captured integer. Failure occurs before UTC
sampling/signing. Original denial/cancellation propagate, consumed sequence is
not retried/reused, and healthy proofs retain real Ed25519 verification.
No wire schema, constructor, native clock policy or installed composition changed.

## Evidence

- Reproduced original defect twice before repair:2fail2controls3a3bff and
  2fail6pass42e9d5 with existing issuer tests.
- Implementer RED:18failed1passed64dc74; focusedGREEN19; final75facc2e.
  Full report and exact invocation appendix root-read c1c10d/82f120.
- Root fresh authorized combined75: session67003, launchd439c0, terminal0330bd,
  exit0,75passed2inheritedwarnings1.10s. Includes all19new cases,6explicit fake-
  socket issuer/bootstrap nodes,47Edge secure-time cases and3contract nodes.
  Raw command/launch/terminal/statics: time-issuer-health-root75-terminal.json.
- Root original reproduction now4passed0.97s:98729/bf9dfa ->92cf50 exit0.
  Raw artifact time-issuer-health-root-reproduction-terminal.json.
- Root Ruff5c0824 and formatc303e2 pass; strictmypy899d20 succeeds for2files.
  LangChain/audioop warnings and inherited unused macOS mypy note remain visible,
  unsuppressed. These inherited minor items are recorded, not silently discarded.
- Independent source review COMPLIANT / APPROVED, noCritical/Important findings;
  report time-issuer-health-task-1-review.md fully root-read44188a.
  Its runtime/preimage cannot-verify items are resolved by root evidence above.
- Root read full final test674407 and exact production diff7878d4. Final two hashes
  match author and pre-verification observations5c60f5/0400ae; manifest below.
  Whitespace check9e8bd1 exits0. Prior accepted shared3/timer8 hashes all match31bcd0.

## Limits and next work

Tests use synthetic external ports/private test data; full WSS module intentionally
not run because it includes real listeners. No native/installed clock, installed
DB, credentials/Keychain, SSH/network/listener/provider/Reachy/VPN, package install
or Git mutation performed. Source inspection is not physical qualification.

Next real producer remains Mac durable request/issuer and actual first-owner/
owner-console entrypoints, pinned public exchange, genuine Edge live ceremony/
collectors and durable-gated installed readers. Policy audit root-read787cf7:
missing numeric parameters are not automatically major choices. Native source
semantics must be qualified before health thresholds; asking for arbitrary seconds
cannot repair unknown source semantics. Certificate lifetime is materially tied
to attended renewal under existing R:15613. User was asked once asynchronously
for acceptable renewal cadence; no answer/approval presumed. Other outstanding
major decisions and installed authority holds remain unchanged.

All implementer/reviewer runtime/source ownership returned to ROOT. No live runtime
handles. WholePhase1 goal ACTIVE; do not redispatch this accepted repair.

