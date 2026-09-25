# Owner profile HTTP/results checkpoint — 2026-09-20

The active goal remains **Finish the remaining work!** This is a verified offline
implementation slice, not completion of C12/C13/Task25/Phase1. HEAD remains f779ee8;
all current and pre-existing changes remain unstaged/uncommitted.

## Implemented

- Executable authenticated profile export POST and delete DELETE routes registered
  in OwnerApiApplication, with default-unavailable narrow mutation ports.
- Strict canonical path/idempotency header/body validation, no query/duplicate JSON
  fields or client-supplied authority, exact-label Unicode fidelity, closed TTBK
  whole-profile format, top-level428 preparation and stored passkey-grant execution.
- Exact receipt target/scope validation; content-free denial/conflict/unavailable
  errors; external reconciliation mapped503 without claiming completed deletion;
  final current-session publication check and preserved DPoP nonce/no-store.
- Internal builder now supplies profile mutation and download ports using the same
  WebAuthn owner authority, action runtime, local authentication, and atomic UoW.
- Session-bound restart-safe result resolution authenticates executed preparation,
  proposal, receipt and consumed passkey grant before payload access. Same-owner
  other-session requests fail. One-time download clears the durable token/payload.
- Immutable60-second HTTP lifetime, bounded remaining-seconds response, no retry
  renewal, final timing/authority fences, and existing target/session stream checks.
  Ten-minute storage retention and600-second streaming ceiling remain distinct.
- Persisted grant issuance/consumption bounds, while valid consumed-context recovery
  remains allowed after current wall-clock expiry.
- Python DTOs, generic TypeScript client, OpenAPI and generated TypeScript aligned.
  Exact composed/decomposed labels stay distinct through preparation and retry.

## Review repairs

Independent grant, wire/client, result-gate and HTTP spec/quality reviews approved
the final changes. Result review found deleted-target terminal cleanup rollback at
expiry and stale durable clock observation. Both received RED/GREEN regressions.
A follow-up delayed observation write now has a bounded post-write release fence.
The durable watermark represents the completed authority observation, while the
later clock sample checks release only; no exact post-commit timing guarantee is
claimed. Every later HTTP consume independently enforces its own60-second bound.

Root's real pending-backup HTTP test exposed the existing action executor's fixed
`execution_ambiguous_requires_reconciliation` wrapper. The route now maps only that
code to503 external_pending; the existing provider/executor semantics are unchanged.
The retry keeps the consumed grant and durable claim and produces exactly one receipt.

Final static checks also found decorator-proxy mypy typing and ESLint control-regex
issues. Narrow callable casts and explicit scalar control checks fixed them without
weakening validation; independent narrow re-review approved both.

## Root verification

1. API/coordinator/results/download/boundary suite: **571 passed**,3 existing warnings,
   104.46s. Command:
   `.venv/bin/python -m pytest tests/integration/api tests/unit/api tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_profile_results.py tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/security/test_loopback_dpop.py tests/security/test_owner_auth_admission.py tests/security/test_owner_api_boundary.py -q --tb=short`
2. Local auth/recovery/production passkeys/DTO/OpenAPI/dependency suite: **186 passed**,
   1 existing warning,111.30s. Command:
   `.venv/bin/python -m pytest tests/integration/identity/test_local_authentication.py tests/security/test_recovery.py tests/integration/storage/test_production_owner_passkeys.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_dto_registry.py tests/contract/test_owner_api_openapi.py tests/contract/test_owner_profile_consent_dtos.py tests/contract/test_dependency_direction.py -q --tb=short`
3. Full admin Vitest: **117 passed** in9 files. Full admin tsconfig typecheck passed.
4. Ruff check and formatting passed all18 touched Python files. Strict mypy passed
   all10 touched production modules. Existing unused LocalAuthentication mypy config
   note is unrelated. OpenAPI generator check and diff whitespace passed.
5. Vite production build passed37 modules to fresh temporary output
   `/private/tmp/tuntun-owner-admin-build.esMqN7`; no deployed artifact was changed.
  Vite only noted that an outside-root output directory would not be emptied.

After the final typing/lint-only repairs, root reran70 route/DTO contract cases and
all117 admin tests successfully, plus full admin typecheck and scoped ESLint. No
review findings remain. All root/agent test commands are finished. The eight temporary
dependency symlinks were removed after verification; pre-existing node_modules cache
directories and the sibling installed dependency tree were preserved. Recreate only
those workspace-local links if another full admin check is needed; do not invoke
pnpm install/exec for discovery. Final compilation and diff whitespace passed.

Agent verification also includes172 contract/generator passes (3 platform skips),
108 gate/result-store/download regression passes,58 local-auth and21 recovery passes.
Do not add these overlapping numbers to the root totals.

The root used installed sibling dependencies after verifying identical admin package
and pnpm lockfiles. Temporary dependency links fixed app/root test import resolution;
no package download/install was needed. One early agent pnpm invocation attempted
blocked DNS resolution (downloaded0/added0) and was stopped; do not repeat it.
No provider, Keychain, hardware, real database/secrets, deployment, staging, commits,
push or merge occurred. Warnings are existing LangGraph and multiprocessing-fork noise.

## Next work, not claimed complete

- Wire internal profile runtime into the actual owner application container/listener.
- Complete higher-level browser/CLI passkey handoff and exact-label workflow; existing
  generic client alignment is not the full UI/CLI. Never copy backup CLI's caller-
  serialized AuthContext as a production authentication boundary.
- Implement expiry-time prepared-display/draft key cleanup and external data-only
  export recipients; complete the remaining C12 action registry and C13 routes.
- Continue owner recovery/identity integration and other exact Phase1 deliverables.
- Physical/provider/model/Keychain/lifecycle/release acceptance remains separate and
  requires the saved explicit owner opt-ins and real evidence.

Companion reports: owner-profile-http-report.md, owner-profile-wire-report.md,
owner-profile-result-gate-report.md, consumed-grant-time-bounds-report.md.
