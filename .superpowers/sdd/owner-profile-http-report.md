# Owner profile HTTP composition evidence

Implemented api/profile_mutations.py ports and routes/profiles.py handlers, registered
in OwnerAppDependencies/application, and extended the internal production builder with
profile_mutations and downloads fields backed by OwnerProfileExportResults.

Initial RED: new tests/integration/api/test_owner_profile_routes.py failed collection
because api.profile_mutations was absent. A subsequent test fixture setup error was
corrected to use existing fully-populated read ports; not treated as feature evidence.
Initial GREEN:24 route tests passed. Additional RED: four final-publication session
revalidation cases and compact UUID path acceptance. Repaired with existing canonical
UUID path validator and current-session publication check. Braced URL is rejected
earlier by transport400, as intended, rather than route422.

Real integration cases now use executable owner login/passkey options+verification,
fresh P-256 proof key and unique DPoP per request/rotated nonce, exact profile preparation,
bound passkey step-up, execution/replay and encrypted TTBK one-time download. Initial
test setup mismatches (localhost listener vs required127.0.0.1 and missing login path
segment) were corrected, not production policy loosened. Four direct/HTTP cases passed
in the33-pass route/storage run that still had expected negative-route RED failures.

Added fifth SQLCipher case: backup reconciliation fails once; HTTP503 exposes only
pending code, prepared state stays external_pending and grant remains consumed; exact
retry produces one executed receipt. Current full route/storage/app suite is running.
Existing exact app inventory is intentionally updated for the one newly added export
path (delete shares existing profile read path). Root final verification pending.

Static: strict mypy passed four touched production modules before the canonical-path
and final-publication changes; final lint/typecheck still required. No staging/commits.
DTO/client and result gate are independently implemented/reviewed companion tasks.

Known scope limits: no service listener startup/deployment or broader production
container activation; no CLI/browser UI workflow/expiry cleanup/external recipients.
This slice is not complete C12/C13/Task25/Phase1.

## Composed-route final regression

The pending-backup case initially returned403. Investigation traced this to the
existing external action coordinator, which persists an ambiguous claim and wraps
provider failures as PermissionError(execution_ambiguous_requires_reconciliation).
The route now recognizes only that fixed code as503 external_pending; it does not
change executor/provider failure handling or expose underlying exception text.
Regression case confirms durable pending state, consumed grant, no receipt before
reconciliation, then the same request/grant completes and replay preserves one receipt.

Final route/storage/app run:
`.venv/bin/python -m pytest tests/integration/api/test_owner_profile_routes.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/api/test_owner_app_composition.py -q --tb=short`
143 passed,1 existing LangGraph warning in25.29s. Final broader root verification and
accepted review results are recorded in owner-profile-http-results-checkpoint.md:
571 API/result/security plus186 auth/contract tests passed; final70 route/DTO cases
also passed after typing-only repair.18-file Ruff and10-file strict mypy/compile,
OpenAPI drift and whitespace checks passed. No pending review findings remain.
