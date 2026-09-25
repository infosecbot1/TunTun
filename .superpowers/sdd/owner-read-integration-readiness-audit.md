# Installed owner reads: integration readiness

2026-09-20. Read-only source audit of the current dirty worktree at HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`. No service, listener, database,
provider, Keychain, hardware, dependency installation, or deployment was used.

## Finding

The accepted C13 route/DTO layer is not an installed owner console. The production
application factory at `apps/core/src/tuntun_core/bootstrap/container.py:3288`
still builds only `/health/ready`. A repository search for `OwnerReadPorts(`
finds constructions only in `tests/integration/api/test_owner_app_composition.py`
(lines 460, 489, and 1616); no concrete production bundle is present.

`apps/core/src/tuntun_core/api/owner_reads.py:99` requires nineteen readers:
overview, providers, budget, Reachy, offline capabilities, privacy, access,
passkeys, profile, consents, enrollment, memory, backups, profile list, memory
list, approval list, search, search status, and audit. Those are closed callable
ports, not nineteen completed storage/runtime adapters. The route layer enforces
canonical paths and filters, exact result types and request/result binding, and
current owner context after awaits; unavailable readers fail closed with 503.
Preserve those checks instead of supplying empty successful placeholder views.

## Existing reusable foundation

`bootstrap/operational_views.py` already has production SQLCipher-backed usage
and audit-retention readers, budget evidence, health probes, bounded queue/disk
checks, and runtime projections. That bundle is not `OwnerReadPorts` and its
schemas/authority need explicit mapping. Its `_UNKNOWN_RUNTIME_ACTIVITY` signals
and deliberately degraded probes must remain unknown/degraded until trustworthy
activity/readiness authorities are actually connected.

Profile, consent, enrollment, passkey, memory and search services/repositories
exist, but this audit does not claim every required authorized DTO projection is
already available. Each reader needs a source/authority/DTO mapping and synthetic
integration test before inclusion in a real bundle. In particular, accepted C13
requires memory/approval projection policy **before decryption**: owner-not-subject
views disclose only permitted opaque administrative fields; subject, current
guardian, or stored-audience authority is needed for private bodies. A general
owner session is not blanket household-memory authority.

## Installed transport prerequisite

The existing `.superpowers/sdd/owner-entrypoint-audit.md` describes the separate
transport gap: the current installed runtime shares an application across owner
and Edge listeners and the private `_ASGIHTTPListener` lacks the persistent
lifespan/loop and bounded streaming/framing behavior needed for owner operations.
This audit rechecked the bare application factory and absent reader bundle, not
every transport branch. Do not mount the sensitive owner application on that
shared listener as a shortcut. Select and verify the loop/lifespan, framing,
streaming, and owner-versus-Edge exposure design before installed activation.

## Sequencing

1. Keep existing authenticated route and profile mutation/result tests as the
   contract baseline; do not reopen their accepted implementations.
2. Write a concrete nineteen-reader authority/source/DTO plan. Build meaningful
   groups with real synthetic SQL/runtime dependencies and no successful stubs.
3. Complete separate installed owner transport/application composition only after
   its explicit exposure/lifecycle design is settled. No external dependency
   installation or real service activation is authorized by this audit.

The nearer independently scoped offline work is the face durable-liveness adapter
identified in `face-integration-readiness-audit.md`; internal recovery dependency
composition is also possible under its existing contract. Browser same-tab versus
cross-login recovery, a usable owner-recovery ceremony, profile CLI handoff,
external export recipients, and physical acceptance remain distinct unfinished
items, not hidden inside the read-port task.
