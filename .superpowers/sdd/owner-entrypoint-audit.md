# Owner entrypoint audit — 2026-09-20

Historical audit: browser transport limits/metadata and higher-level profile-client
findings below are superseded by the accepted browser-workflow-checkpoint.md.
Stale-open preparation cleanup is superseded by prepared-expiry-checkpoint.md.
Browser UI/recovery, CLI handoff and installed-service prerequisites remain open;
confirmation/PIN issuance timing is superseded by the accepted
owner-prepared-issuance-checkpoint.md (historical owner-step-up-expiry-audit.md retained).

Read-only audit, not production activation. Actual worktree HEAD f779ee8;
preceding accepted backend checkpoint is owner-profile-http-results-checkpoint.md.

## Installed listener prerequisites

bootstrap/container.py `production_installed_phase1_application` returns a bare
readiness FastAPI application. ProductionServiceRuntime in deploy/runtime_control.py
registers protocol/probe routes, then exposes the SAME app on admin and edge listeners.
It does not compose OwnerApiApplication or the production profile runtime.

Its private _ASGIHTTPListener handles connections serially, uses asyncio.run for
each request, and has no ASGI lifespan. _read_http_request stops at a header marker
within one chunk instead of framing full request bodies. _invoke_asgi buffers whole
responses and cannot support real streaming/disconnect semantics. Do not attach
sensitive owner routes to this transport as-is. A persistent-loop, lifespan-aware,
bounded HTTP transport and distinct owner/edge exposure must precede activation.
Installed local dependency discovery: h11 exists transitively; uvicorn/hypercorn do
not. No dependency was installed or network call made. Choice of production server
and packaging needs an explicit implementation plan, not a silent custom-server
expansion or an unavailable optional factory declared complete.

OwnerReadPorts still needs concrete adapters for19 required callables. Existing
production operational views can supply some sources; missing services must not be
represented by fabricated empty successful responses. Reuse fixed installed storage,
key custody, and action/identity runtime composition without running real Keychain.

## Browser and CLI audit

cli/main.py has no profile command. Do not copy backup.py's caller-serialized
TUNTUN_OWNER_AUTH_CONTEXT_JSON, supplied binding, or direct credentials into a new
production authority boundary. The bootstrap secret-FD exception is not permission
for ordinary profile operations.

The low-level admin client already supports closed profile intents, raw exact-label
validation, generated idempotency, server428 preparation, bound passkey, and exact
retry. owner-console-client.ts has no typed profile mutation cases; App.tsx has no
profile lifecycle controls. Its narrowed client omits downloadOneTime. The accepted
master plan places export/delete in Privacy/Access; existing People/Identity contains
enrollment, so do not assume enrollment UI completes the workflow.

Concrete transfer mismatch: client.ts limits binary reads to1 MiB/10 seconds, whereas
whole-profile encrypted action results permit2 MiB. A valid export can consume its
one-time token before the browser rejects it. Separate header/body deadlines, support
the actual bounded archive limit, and preserve safe server filename/media metadata.
The high-level download wrapper currently returns bytes only.

The client also hides its generated idempotency/grant retry state. A new UI mutate()
invocation after external_pending generates a new operation rather than resuming the
original durable claim. Specify a resumable in-memory handle/controlled retry before
claiming pending-operation handling; never put authority/tokens in URLs or persistent
web storage. Exact labels must not be trimmed or Unicode-normalized.

CLI/browser handoff remains a genuine design gap: launch/discovery, bounded single-use
coordination, cancellation/expiry/restart, output ownership and byte transfer are not
specified. Session-bound downloads cannot simply be shared between a browser session
and a separate terminal session. Prefer browser-selected profile/exact label to avoid
personal data in argv, but this is a proposed direction, not an accepted protocol.
External data-only export recipients also remain separate; current archives use only
the local key slot.

## Expiry audit boundaries

The accepted C12 line6890 explicitly requires stale-open preparation key cleanup.
The new prepared-expiry brief covers only unexecuted open/expired rows. Executed replay
and result authorization currently decrypt the proposal; external_pending recovery
also needs it. Do not shred those draft keys until their own retention/replay evidence
policy is implemented. Logical live-row erasure is not forensic WAL/backup purge.

Adjacent follow-up: owner_passkeys.py _binding_for_prepared checks open state but not
timestamps on confirmation/PIN paths. Passkey routes already call require_for_session.
Final execution fails at expiry, but the confirmation/PIN issuance boundary should
also enforce created_at<=now<expires_at independently of the cleanup sweep.

External-pending follow-up: repo permits post-expiry claim lookup, but the proposal
require_pending_current_in_uow path may reject an expired proposal during resumed
external execution. Verify the actual executor/reconciliation path before changing it;
preserve consumed grant and durable claim identity, never repeat external effects.

Audit agents: owner_profile_cli_audit and prepared_expiry_audit; root inspected the
container/listener/key bootstrap directly. No real services, databases, keys, providers,
hardware, network installs, or deployments occurred.
