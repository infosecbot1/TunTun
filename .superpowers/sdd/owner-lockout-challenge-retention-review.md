# Independent challenge-retention plan review

2026-09-24. Source-only. No Python/imports, tests, native operations, Git or network. ROOT retains runtime and implementation ownership.

Reviewed the complete 334-line plan at SHA-256 `df7f94f04d71ba2e943762958496a20b6c14b5ae84ba80f39846ffda2238991a`, the actual options/cleanup path and seed helpers, current storage fixture/factory close behavior, the proposed 0026 schema, and the migration preflight finding.

## Verdict

**Hold for one P1 test-custody defect.** The proposed retention SQL is a correct narrow response to the retained-FK cleanup regression, and the six new behavioral cases are meaningful. Neither tests nor production may be released from this appendix as written. Independently coherent 0026 adoption is also still a prerequisite; current-schema missing tables are not the intended behavioral RED. No other P1/P2 SQL/schema correctness defect was found in this bounded review.

## P1 — Test cleanup can delete storage while originals are unresolved and replace the primary failure

The new tests end with bare `finally: await factory.aclose()` at plan lines 203–204 and 242–243. They use `migrated_database`, whose actual finalizer at `tests/integration/storage/conftest.py:36–39` unconditionally disposes the engine and unlinks the exact DB/WAL/SHM paths. The statement at plan line 328 that ROOT will retain/reconcile unresolved cleanup does not guard that finalizer; pytest can execute it before ROOT receives the failure.

Actual `AsyncUnitOfWorkFactory.aclose()` (`async_unit_of_work.py:771–794`) rejects publisher/native quarantine before shutdown and also rejects shutdown by its active owner. Its successful factory shutdown is not a per-original terminal proof: the factory does not supply this test with an inventory of every original allocated by ordinary options. An original's terminal-release stage can fail after releasing the transaction lock (`async_unit_of_work.py:278–304`). Merely checking that shutdown returned therefore does not prove every original completed full release. The proposed tests neither retain/register those originals nor establish that proof before subsequent observers or deletion.

If a body failure is already propagating and `factory.aclose()` raises, the bare `finally` also makes the cleanup exception the outward primary. This violates the required primary/secondary identity contract; exception context alone is not preservation of the original primary.

### Bounded necessary correction

- Supply a guarded, synthetic, test-owned fixture/custody mechanism for these exact cases. Do not inherit an unconditional deleting parent finalizer and hope an outer check can stop it. Include the existing quota-control node in the custody-safe gate or provide its equally bounded safe fixture routing.
- Establish a strong custody root before first factory/native allocation, retaining the actual factory, engine, paths and every original used by the genuine options calls, including rate-admission/read/write transactions. Observation must forward actual operations, not replace production authority or the ordinary service graph.
- Permit observers, final engine disposal and exact DB/WAL/SHM removal only after the relevant actual originals have completed terminal release and the factory shutdown has genuinely completed. On unresolved entry/exit/release/shutdown, retain exact resources and inhibit fixture deletion. Do not clear quarantine or infer full release solely from a released lock or closed factory.
- Preserve the body/operation exception as primary and attach cleanup failures as secondary while completing bounded cleanup attempts. A cleanup-only failure must still fail the test. A timeout must not enter an unconditional deletion path.

The correction needs complete fixture/finalizer bodies and focused source review, not a new full failure matrix or changes to product cleanup policy.

## SQL and behavioral checks that pass

- The existing cleanup at `owner_passkeys.py:1429–1463` deletes expired challenges without regard to incoming references. Proposed 0026 adds exactly the three relevant parent references: run registration challenge, login-evidence challenge, and qualification challenge (main plan lines 6004–6010, 6064–6067 and 6074–6078). Retained rows therefore make the original cleanup fail enabled FKs. The shared helper is used by ordinary login, registration and step-up preparation.
- All three `NOT EXISTS` predicates are inside the candidate SELECT before `ORDER BY ... LIMIT`. Each reference column is unique/index-backed in the proposed schema. The unchanged 64-row bound applies to eligible rows, so retained expired challenges do not consume batch capacity. Global cleanup remains global and open-challenge quota semantics remain unchanged.
- The run case isolates run-reference retention. Login and qualification cases each add their own reference to the ordinary login challenge without also populating the other login-reference family, so omitting either corresponding predicate is detectable. The run row supplies required linkage but does not authenticate positive recovery.
- The tests place retained rows before the removable set by expiry, seed exactly 65 removable rows, then require 64 and one deletions across two real public options calls. They check returned fresh challenge identity/expiry, exact retained challenge/evidence equality before teardown, and enabled FK consistency. This detects both retention failure and exclusion applied after LIMIT.
- The seed values match the proposed SQL shape and existing helpers: current owner/credential IDs and principal are present; recovery-purpose linkage satisfies its new branch; login/qualification FKs point to real rows. Synthetic `{}` evidence/MACs are correctly classified as schema-only fixtures, never authenticated run/login/qualification proof.
- Three missing-table cases retain the 0026 version declaration and require a real SQL failure with challenge rows unchanged. They do not incorrectly assert that separately committed rate admission is rolled back. No fallback schema detection or FK suppression is proposed.

## Schema/adoption boundary

The current full-head fixture migrates to head; once 0026 is coherently adopted, the predicate's unconditional table references are compatible with that supported schema. The partial identity fixture intentionally omits WebAuthn challenge storage and does not justify a mixed-version fallback. Historical migration fixtures should retain their explicit historical scenarios. The separate P2 schema-inventory correction is not included in this review or authorized by it.

The seven-case gate is finite and appropriate only after the custody correction and 0026 prerequisite. Success would establish ordinary options issuance plus challenge retention/bounded pruning/schema refusal, not authenticated recovery, login qualification, full Tasks 1–3 acceptance or home readiness.
