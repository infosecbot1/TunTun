# Overview client contract validation design

Date: 2026-09-21. Accepted under the user's delegated small-design authority.
Scope: repair the existing browser overview response decoder; not the backend
Overview GET, not a new overview policy, and not full Phase 1 acceptance.

## Chosen design

Keep the existing exact five-key response and real authenticated client read path.
Replace the weak integer/string checks only with the existing bounded-integer and
aware RFC3339 helpers plus the exact ConsentHealth enum and active<=total relation.
The authoritative unchanged OverviewView permits profile_count and
active_profile_count in 0..16, pending_operation_count in 0..128, and
consent_health exactly ok|needs_attention|unavailable. generated_at is an aware
timestamp: preserve valid Z and numeric-offset values, leap days and fractional
seconds. Zero counts remain accepted on the wire even though a future
current-owner production reader may reject an inconsistent empty SQL snapshot.

Chosen over (a) adding a new general schema-validation dependency, which is
unnecessary and unauthorized, and (b) duplicating backend business semantics in
the client. No decoder should decide which consent states mean healthy.

## Error and compatibility contract

Malformed values must reject through the existing content-free
"overview response is invalid" error. Exact-key/canonical-JSON, request signing,
nonce/session generation fencing, no-store and authentication behavior are
unchanged. Do not coerce numeric strings/booleans, clamp counts, parse bare dates,
or apply a UTC-only restriction absent from the DTO. Do not export a test-only
validator. Call the real client with synthetic canonical HTTP responses.

## Allowed changes

Only apps/admin/src/api/owner-console-client.ts and
apps/admin/src/api/owner-console-client.test.ts. Reuse existing test helpers.
No shared timestamp helper change, generated client/OpenAPI/schema/dependency,
UI layout, production SQL, server, Git, installation or live-system changes.

## Evidence

Table-driven client rejection tests: each lower/upper count violation,
active>total, fractional/unsafe numbers, strings/booleans/null, unknown health,
malformed/unaware/impossible-date timestamps, missing and extra keys. Positive
coverage: zero/max counts, all three health values, aware offsets, leap-day and
fractional timestamps. Observe behavioral RED on new regression cases before the
minimal fix, then full client and admin tests, TypeScript, lint, isolated build,
independent review and exact dirty-tree preservation.

## Self-review

No public-contract or authorization changes; all exact bounds copied from
api/profile_consent_dtos.py:122-133. Existing decoding helpers support this local
repair. This does not make the currently unavailable production overview reader
available and does not increase the accepted 14/19 owner-read count.
