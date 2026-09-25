# Spec compliance: Compliant within the bounded Task 4 gate

- **Spec compliance: Approved. Task quality: Approved.** I1 and I2 are resolved; the prior old-job/new-process-epoch cannot-verify item is resolved for the worker-only witness. No Critical or Important findings remain in this correction.
- Reviewed the Task 4 brief, fix brief, v1 review, appended implementation report, and the complete v2 packet. Packet SHA-256 matches `2843b3a6dbf825baba23896487366d7bf494bb436b462282d4fd60c4bcfd4844`. Base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09` and the production worker's unchanged-from-v1 identity are supplied review metadata, not independently reverified Git state.

## Strengths and prior finding dispositions

- **I1 resolved:** the stale-native test protects task creation, gate waiting, native transitions, and assertions with `try/finally`, then releases and joins its owner (`tests/unit/privacy/test_post_response_worker_supervisor.py:1225`, `:1258`). The concurrent test does the same with both owner handles, including failure during creation of the second task (`:1262`, `:1291`). `_join_exact_worker_tasks` gathers saved owners and the exact owned-task registry, then gathers remaining owned descendants after those owners have settled (`:466`); the global helper releases the gate before joining (`:480`). No OS task discovery is used.
- **I1 retained-child subcase resolved:** the saved old-task handle starts as `None` before the protected block, so early failures still reach cleanup; `finally` releases the child and explicitly gathers that handle and the worker registry (`tests/unit/privacy/test_post_response_worker_supervisor.py:1629`, `:1648`). The original scope/idempotency and still-running-child assertions remain (`:1584`). A scheduler yield is no longer used as a substitute for joining.
- **I2 resolved:** one shared scope dataclass and boundary own the matching fixture validation (`tests/fixtures/privacy_worker_boundary.py:19`, `:26`, `:42`). All three builders use that implementation (`tests/e2e/test_privacy_interrupt.py:694`; `tests/integration/privacy/test_post_response_audit_replay.py:154`; `tests/integration/faults/state_boundary_support.py:785`). Exact scope type/owner, expiry, exact CLOSED observation type, current epoch, and current observation equality are checked. Module documentation explicitly limits this to worker testing (`tests/fixtures/privacy_worker_boundary.py:1`). The unit boundary's specialized controls remain separate as authorized (`tests/unit/privacy/test_post_response_worker_supervisor.py:758`).
- **Prior old/new epoch cannot-verify resolved at Task 4 scope:** the witness derives durable job and activation-receipt UUIDs from an explicit old epoch, supplies a distinct current epoch to `StaticAuthority`, verifies the scope observes that current epoch, and asserts preservation of original job/receipt/effect identities and generation (`tests/unit/privacy/test_post_response_worker_supervisor.py:1416`, `:1455`, `:2114`). It does not invent persisted epoch lineage or reject an older durable generation.
- The worker's four scoped effect calls, independent audit/component calls, per-marker validation, and final synchronous credit check remain visible in the reviewed packet (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:572`, `:578`, `:646`, `:939`, `:944`, `:999`). The fixture factoring preserves required transport/budget scope keywords and scope-free audit methods (`tests/e2e/test_privacy_interrupt.py:500`; `tests/integration/privacy/test_post_response_audit_replay.py:78`; `tests/integration/faults/state_boundary_support.py:721`).

## Critical findings

None within the bounded Task 4 correction.

## Important findings

None within the bounded Task 4 correction.

## Minor findings and qualifications

- **M1 retained, root-owned baseline noise:** the reported pytest pending-deprecation warning and mypy unused platform-configuration note remain (`.superpowers/sdd/global-privacy-task-4-report.md:296`). They are not shown to be regressions from this correction. No dependency or configuration edits are requested here.
- **M2 — report overstates deadline validation:** `.superpowers/sdd/global-privacy-task-4-report.md:333` says the shared fixture requires a finite deadline, but `tests/fixtures/privacy_worker_boundary.py:45` only compares loop time with the deadline; that comparison does not reject NaN or positive infinity. Correct the report wording to describe expiry checking. This does not block the bounded refactor: explicit non-finite rejection was not its requirement, and its worker scenarios supply ordinary finite timeout values.

## Cannot verify from this packet; retained root qualifications

- Production construction, concrete adapter rejection of worker doubles, database/quiescence coverage, and Task 5/6 connected acceptance remain separate gates. The explicit fixture disclaimer is evidence of scope, not proof of concrete adapter enforcement (`tests/fixtures/privacy_worker_boundary.py:1`; `.superpowers/sdd/global-privacy-task-4-report.md:340`).
- The cleanup probe's reported causal RED/GREEN chronology and suite results are implementation evidence claims, not independently replayed here (`.superpowers/sdd/global-privacy-task-4-report.md:215`, `:285`). The probe is not part of the six-source review packet. Static inspection resolves I1; root owns the fresh independent verification and implementer handle-status qualification.
- The historical search cancellation timing hold remains open and unchanged. This approval does not grant overall global/Phase 1 acceptance (`.superpowers/sdd/global-privacy-task-4-report.md:340`).

## Checks, handle status, and freeze

- Read the diff once in sequential chunks; recovered only the tool-truncated context around the worker marker loop. A later mechanical packet scan extracted source line references. No changed source files or outside-diff runtime code were reread; no cross-file investigation was necessary.
- No suites, cleanup probes, Git commands, installs, network/live-system actions, or OS process discovery/list/kill were run. Root is independently running fresh verification.
- All reviewer read-only tool commands completed with exit 0. No background commands or live reviewer terminal/session/task handles were created or remain. Implementer handle cleanup is reported at `.superpowers/sdd/global-privacy-task-4-report.md:338`; its runtime status was not independently inspected.
- Sole write: this review report through `apply_patch`. Report frozen after creation; no source/test edits or Git writes.

## Assessment

**Task quality: Approved.** The correction closes both blocking review findings with bounded test cleanup and shared fixture support, and supplies the missing explicit epoch witness. The minor report wording issue and existing warnings do not undermine this Task 4 gate; production and historical timing qualifications remain root-owned.
