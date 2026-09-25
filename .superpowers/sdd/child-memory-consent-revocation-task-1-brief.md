# Task 1: Exact child-memory consent revocation

Read the full bounded spec at child-memory-consent-revocation-spec.md in this same
directory; it is the complete task, not the wider unfinished writer design.
Use TDD. Read actual source and preserve the 213-file dirty baseline. No commits,
Git writes, install/download, live listeners/process service tests, installed DB,
credentials, provider, Reachy, SSH or VPN actions. Local private synthetic SQLCipher
and in-process tests are authorized. Use apply_patch for edits.

You own the four specified production files and narrowly required tests listed in
the plan (you need not read the whole plan). Existing accepted fixture is
tests/integration/memory/test_child_memory_proposal_authority.py; actual capture
pipeline/ConsentService is present there. The fixture's synthetic initial receipt
does not prove real grant/revoke, so exercise the actual service and production
cascade for the positive cancellation and rollback. Credential-boundary fixture
AuthContext is allowed for consent, never memory approval. Query/seed valid future
action/prepared records explicitly as synthetic join tests; do not claim passkey.

Source points: ConsentService._revoke_in_active_uow currently drops current.id;
ConsentRevocationCascade/CloudRoute handler are in services/identity/consent.py;
Biometric handler in identity/revocation_handlers.py; Search handler in
services/search/route_authorization.py around1399; production handler mapping in
bootstrap/container.py::_build_task1_identity_services. Existing expiry cleanup in
adapters/sqlcipher/owner_auth_repositories.py::_expire_stale_prepared accepts state
expired at the original TTL; preserve its exact relationships and retention.
0019_child_memory_proposal_auth is current head; no migration needed here.

First write real failing cancellation test, run it and record the relevant output.
Then implement the spec minimally, audit all apply_in_uow callers and run focused
coverage. Raise genuine unresolved requirements immediately, but ordinary typed
constructor/SQL/test choices are yours. No parallel source implementers under SDD;
the other agent only writes a passkey recipe. Root may run read-only inspections.

Report to child-memory-consent-revocation-task-1-report.md in this directory:
implementation, exact RED/GREEN commands/output, files, self-review, limitations.
Mark source/test freeze explicitly. Run Ruff check/format and relevant strict mypy
with existing config; do not claim inherited failures fixed if out of scope.
Final reply under15lines: DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT, no commits,
test summary, concerns and absolute report path. Do not advance Task2 yourself.
