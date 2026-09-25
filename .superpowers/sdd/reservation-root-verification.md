# Owner-lockout reservation ROOT verification — 2026-09-24

## Outcome and scope

The genuine internal reservation/options/challenge/retirement-snapshot producer is implemented. Across separate bounded ROOT runs, **24 unique new native cases**, **6 inherited native controls**, and **203 affected unit/security/contract checks** passed. This is finite component verification, not a single full-suite pass, a connected real-attestation ceremony, Phase 1 completion, or home-play readiness.

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`; branch `feat/live-cloud-production-composition`. Existing linked-worktree isolation was verified and unrelated dirty changes were preserved. No schema/migration or version-one record format changed. ROOT alone edited Python and ran runtime/static tools; agents supplied source and evidence review.

## Implemented contract

- `OwnerLockoutReservationService.reserve` validates the exact canonical public P-256 recovery JWK and request/scope shape before allocation, then owns one actual closed-enrollment lease and the bound original writer through positive release.
- Actual installed scope and existing positive recovery epoch are reauthenticated; absent/overflow epoch is denied, never initialized or reset.
- Replay lookup uses installation epoch plus request ID, not the supplied proof key. Complete scope, key, relying-party/origin and request must match. Live reserved replay returns original authenticated options unchanged and rolls back; progressed/history states cannot restart registration.
- New reservations freeze prior owner authority before challenge creation. The actual WebAuthn options producer creates the challenge. The same writer inserts canonical challenge, sealed reserved/revision-one run, and sealed retirement snapshot, then authenticates actual SQL readback before its single commit.
- Shared live-challenge quota checking is read-only in this path. Ordinary challenge cleanup behavior is preserved; reservation does not delete expired frozen history.
- Entry, actual read/insert observation, recorded update, original 120-second deadline and final fresh clock checks prohibit deadline extension and clock regression.
- Cancellation or insertion failure preserves the primary error and exact original rollback/release custody. A lost actual commit response is propagated without an automatic observer or retry; explicit same-request retry authenticates the existing bundle.

The new `reservation_inputs` fixture branch stops before synthetic run/challenge/candidate/factor seeding. Its reservation tests exercise the real producer. The full finish fixture still synthetically seeds its reservation and candidate; passing inherited finish controls does **not** connect genuine reservation to genuine candidate attestation.

## Verification record

Full commands and outputs are retained beside this report as `reservation_*-launch.json` and `reservation_*-result.json`. Every ROOT runtime used the existing venv, a 180-second process-group bound, a 512 MiB prelaunch free-space guard, no bytecode/pytest cache, unique scratch under `/private/tmp`, and no more than two concurrent runtime groups. All ROOT runtime handles for this component are now terminal, including collection session 22259.

| Selection | Terminal output | Result |
| --- | --- | --- |
| Initial absent-surface RED | 64e505 | Two expected test-body missing-module failures; genuine setup/teardown completed |
| First implementation attempt | a933cd | Three failures from detached-return equality; corrected below |
| Initial production/replay/changed-key cases | b88a3c | 3 passed, 22.07 s |
| Actual challenge/run/snapshot insertion rollback | 3b00c3 | 3 passed, 21.37 s |
| Unfinished conflict, scope reauthentication, expired replay | 50e1c1 | 3 passed, 21.44 s |
| Actual challenge tamper, final expiry, cancellation | 41b157 | 3 passed, 24.08 s |
| Missing/overflow epoch | 23b41e | 2 passed, 16.88 s |
| Zero/string request ID | 27bde3 | 2 passed, 15.14 s |
| Empty/noncanonical recovery key | 20f098 | 2 passed, 15.14 s |
| Actual lookup/read/insert clock-regression cases | cbb038 | 3 passed, 19.76 s |
| Two quota cases plus one lost-commit-response case | e3041c | 3 passed, 22.09 s |
| Inherited real factor-recorder controls | 5bd8bf | 3 passed, 23.60 s |
| Inherited replacement/grant/history controls | 916e9d | 3 passed, 29.18 s |
| Affected unit/security/dependency-contract selection | 6c124b | 203 passed, 7.16 s |
| Final strict mypy | 6d02c2 | 7 production files clean |
| Final Ruff | 2af507 | 12 files clean |
| Final format check | 607905 | 12 files already formatted |
| Final collection | 0c05ad | Exactly 24 new cases collected |
| Pre-report diff check | c7e35d | Clean |
| Final source SHA-256 | 51287b | 12 file hashes recorded |

Count reconciliation: initial 3 + boundaries 15 (state 3, invalid 4, epoch 2, rollback 3, final-boundary 3) + quota 2 + time 4 (clock 3, lost-response 1) = **24 unique new cases**. The corrected initial three are not counted again for failed predecessors. Inherited six and unit/security/contract 203 are separate groups. `reservation_epoch_quota` is an old label for the two epoch cases, not quota coverage.

The affected unit/security/contract selection was:
`test_local_presence_async.py`, `test_local_console_post_auth.py`, `test_owner_lockout_records.py`, `test_owner_lockout_record_links.py`, `test_owner_lockout_proof.py`, `tests/security/test_webauthn_ceremony.py`, and `tests/contract/test_dependency_direction.py`.

Native runs and collection emitted the existing LangChain pending-deprecation and already-imported pytest fixture rewrite warnings. The 203-check selection emitted the LangChain warning. Mypy emitted an unused `LocalAuthentication` configuration-section note. None of the terminal passing native groups reported a setup, teardown, timeout or custody failure.

## Failures and corrections retained

1. **64e505 was an absent-surface RED**, not proof of a preexisting behavioral defect. The service module did not yet exist; both assertions reached the real fixture and failed in the test body.
2. **a933cd exposed a real implementation error.** The shared synchronous worker boundary converts returned dataclasses into sealed `_SynchronousDataRecord` values. Comparing the detached insert return directly with a canonical dataclass failed on class identity despite equal data. The correction removed that redundant detached comparison, without changing the shared async boundary or insert API. The repository still performs actual by-ID SQL readback, strict parsing, challenge authentication and complete canonical equality before returning. b88a3c is the corrected three-case successor. The separate actual-SQL-options corruption test in 41b157 proves the retained readback guard denies tampering.
3. Source review caught the quota test setup's existing ordinary-login rate limit before its first execution. The fixture advances its fake clock by 60 seconds at loop index seven so it can create 16 actual live challenges without tripping the separate 10-per-minute limiter; the original 120-second challenges remain live. No production rate limit was weakened.
4. Intermediate Ruff output caf7b8 found service import ordering and a 102-character test SQL literal. Import ordering and literal wrapping were corrected; terminal successors 2af507/607905 pass. Earlier `reservation_ruff-result.json` and `reservation_format-result.json` contain launch objects (sessions 21641/45064), not terminal success evidence. Their terminal companions preserve caf7b8/ef4ee7; the authoritative final files are `reservation_ruff_final-result.json` and `reservation_format_final-result.json`.

All failed scratch and outputs are retained. No manual cleanup, fabricated resource release, quarantine clearing or external/native-auth intervention was used.

## Source pins and review

Exact SHA-256 hashes for all 12 changed Python files are in `reservation-final-pins.json` (51287b). These final pins supersede overlapping earlier component pins. Final source successors after behavioral/type checks differ only by service import ordering and a test SQL-literal line wrap. The fixture additionally gained its read-only `old_canonical` field for the later real quota test; its earlier branch/cleanup behavior was unchanged. Do not represent the entire matrix as rerun against every final byte.

Independent repository/service/test review accepted the real SQL-readback correction and identified the quota setup correction above. Independent evidence review reconciled the counts, retained both failure stages, and flagged stale boundary wording plus launch-only static files. Its final read-only review of this report and the corrected boundary found no factual inconsistencies. The current-boundary and handoff notes are updated and the final static outputs are now terminal. The candidate-proof source proposal remains unimplemented.

## Remaining project boundary

Next internal work is genuine replacement-passkey attestation, candidate-specific recovery proof and candidate staging, followed by the connected reservation-to-factor-to-finish path. Ordinary replacement-login evidence/fresh normal-session proof key, first actual DPoP qualification with nonce/replay rotation, and both family-writer qualification guards remain open. Dedicated recovery transport/API/CLI/client/UI, truthful retired-approval UI and real onboarding receipt production also remain.

The separate installed owner HTTP/Edge composition decision is unanswered. Installed commissioning, robot/VPN reachability and home play are not verified. No Git writes, dependency installs, network/listener changes, installed database/credential changes, native authentication, VPN or robot operations occurred. Earlier unrelated native-cleanup and intermittent byte-capacity caveats remain unresolved.

Disk observation 348f01 showed about23GiB free; the later final observation9b9a5c showed about **21 GiB free**, confirming the user's recovered space despite external variation. Post-document diff checkf15b6b was clean and hash recheckc7e53b matched all12 pins; outputs are in `reservation-final-doc-checks.json`. The 512 MiB launch guard remains. Goal stays ACTIVE; this component is meaningful progress, not project completion.
