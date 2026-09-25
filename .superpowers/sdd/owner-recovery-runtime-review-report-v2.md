# Owner recovery runtime composition review v2

Date: 2026-09-20  
Scope: cumulative v2 task-only packet at unchanged HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`

## Verdicts

- **Spec Compliance: Spec Compliant**
- **Task Quality: Approved**

Both Minor findings from the v1 review are resolved without changing runtime
behavior or widening the authorized task. No Critical, Important, or Minor
findings remain in the cumulative v2 task-only diff.

## Finding resolution

### V1 Minor 1: persisted-state reads used two connections — resolved

`tests/integration/storage/test_owner_recovery_runtime.py:164` now provides a
connection-taking `factor_state_from_connection` helper. The atomic/replay test
calls it at `:284` from the same connection that reads the recovery credential,
recovery challenge/grant, admin sessions, and audit bodies. The resulting values
are captured before the connection closes and all prior assertions remain.

The engine-taking `factor_state` wrapper delegates to the same helper, preserving
the required adapted helper for the separate binding test.

### V1 Minor 2: recovery audit argument was cast to `Any` — resolved

`apps/core/src/tuntun_core/bootstrap/container.py:162` imports the existing
recovery `AuditPort` under the scoped name `RecoveryAuditPort`, and `:3670` casts
the existing `AsyncAuditLedger` only to that protocol. The cast no longer erases
the whole constructor boundary, creates no new protocol or adapter, and retains
the exact same runtime ledger object required by the task.

## Cumulative strengths

- The shared local-presence builder remains pure and uses the prescribed receipt
  and audit key material.
- Backup composition retains its wrapper signature and native observation closure
  timing.
- Recovery receives the exact composed authentication service, UoW factory,
  runtime clock, local-presence service, and `AsyncAuditLedger`.
- Bundle fields remain required and concrete.
- The real head-migrated SQLCipher tests cover construction purity, dependency
  identity, atomic single use, replay, exact binding, persisted state/audits, and
  the prohibition on treating recovery assurance as passkey authority.
- The v2 changes are confined to the two files needed to resolve review findings;
  the cumulative packet remains within the original five authorized files and
  adds no route, DTO, public ceremony, configuration, secret slot, or runtime
  protocol.

## Critical findings

None.

## Important findings

None.

## Minor findings

None.

## Cannot verify

- Per the review contract, I did not rerun the prior or focused suites. The
  appended implementer evidence reports 38 focused tests passed with the same
  existing LangChain warning, plus clean Ruff, formatting, production strict-mypy,
  byte-compilation, and scoped diff checks.
- Root's final 270-case aggregate and full static gates were still in progress when
  this review was performed, so their final results are not part of this verdict's
  independently available evidence.
- The exact unchanged 62-route inventory and broader owner-app/OpenAPI behavior
  were not independently enumerated. The cumulative task-only diff contains no
  route-facing edit, and the v1 implementer evidence reported the prescribed
  contract suites green.
- No external/native/real-secret system was exercised; construction purity is
  assessed from the guarded integration test and cumulative task-only diff.

## Gate conclusion

The focused fixes fully resolve the v1 review findings. On the supplied cumulative
v2 task-only evidence, the owner-recovery runtime composition is Spec Compliant and
Task Quality is Approved.
