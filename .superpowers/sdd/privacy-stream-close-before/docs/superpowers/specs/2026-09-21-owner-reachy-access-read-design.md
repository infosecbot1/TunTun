# Owner Reachy and access status reads

## Purpose and authority

Connect the existing authenticated owner console to real Reachy transport/session/
privacy observations and the exact owner-app boundary configuration. This is a
read-only Phase 1 increment, not installed-listener, robot, or home acceptance.
Small projection and internal source-composition changes are covered by the
user's preapproval. No new authority or mutation is added.

The full Phase 1 goal remains unchanged. Offline ASR status is the next separate
source-lifecycle increment: its existing model activation may create lock files,
and usable-model verification requires noncapturing model initialization. It
must not be folded into a GET or replaced with an always-ready manifest check.

## Alternatives and selected approach

1. **Selected:** separate GET DTOs with independent observed facts and UTC
   `observed_at`, sharing actual process-owned sources and owner authorization.
   This expresses missing evidence without inventing last-change timestamps.
2. Reuse legacy mutation-era DTOs: rejected because their required `updated_at`
   has no source, and Reachy's exclusive flags lose degraded-plus-privacy facts.
3. Add persisted state history or live network probes: unnecessary for status
   projection and would expand storage/runtime authority and implementation.

Keep `ReachyView`, `AccessConfigView`, gesture POST, access PATCH, privacy DTOs,
offline DTOs, and all mutation receipts unchanged. Only GET `/reachy` and GET
`/access` receive new concrete response types; generated schema/client bindings
and strict client validators move together.

## Public contracts

`OwnerReachyStatusView` in `api/operational_read_dtos.py` contains exactly:

- `state`: `not_configured|ready|privacy_blocked|unavailable|degraded`.
- `transport_configured`: strict boolean.
- `transport_ready`: strict boolean or required null.
- `authenticated_session_available`: strict boolean or required null.
- `privacy_closed`: strict boolean or required null.
- `gesture_tests`: the exact existing one-option presentation registry.
- `observed_at`: strict aware UTC datetime, not a transition time.

Apply the first matching row; preserve independent facts in every state:

| Configured | Transport ready | Session available | Privacy closed | State |
| --- | --- | --- | --- | --- |
| false | null | null | any | not_configured |
| true | false | any | any | degraded |
| true | null | any | any | unavailable |
| true | true | false/null | any | unavailable |
| true | true | true | null | unavailable |
| true | true | true | true | privacy_blocked |
| true | true | true | false | ready |

Unconfigured transport cannot carry transport/session observations. A closed
privacy authority does not prove physical stop acknowledgement or mask a failure.
Ready means only the observed transport latch, authenticated-session pointer and
open privacy fact agreed; it does not attest hardware/audio/gesture performance.

`OwnerAccessStatusView` contains exactly `access_mode: Literal["loopback"]`,
`lan_https: None`, and `observed_at` with the same strict UTC rule. These are
configuration facts for the composed app, not evidence that a listener is running
or a configuration-change time. LAN remains unavailable in owner app/auth code.

Both models inherit frozen, strict, extra-forbidden `OwnerApiModel`. No defaults
may turn omitted facts into false/zero/current time. Legacy GET-shaped payloads
must fail strict client validation. The configured gesture registry is display
metadata, never an execution grant.

## Source ownership and app binding

New frozen, redacted `OwnerReachyAccessReadSources` in
`bootstrap/owner_reachy_access_sources.py` owns references to:

```python
boundary: OwnerApiBoundaryConfig
supervisor: ReachyTransportSupervisorState | None
current_session: CurrentReachySessionChannel | None
privacy_authority: PrivacyAuthorityStore | None
```

The existing privacy class is `PrivacyAuthorityStore`. Boundary is exact and loopback.
Supervisor/channel must be both present or both absent; present concrete objects
must have exact types. Privacy may be absent, producing unknown, not open.

`ProductionContainer.owner_reachy_access_read_sources(boundary)` constructs this
bundle only from its own exact supervisor/channel and privacy runtime authority.
It performs no I/O or new source injection. Both owner runtime/read builders
require `reachy_access_read_sources` and share the existing passkey service.

`OwnerReadPorts` gains optional `bound_boundary` metadata, default null for
generic/test bundles. Validate that metadata separately from the nineteen
callable readers. Production builder always supplies `sources.boundary`.
`OwnerAppDependencies` rejects a nonnull bound boundary that is not its exact
boundary object. Thus production configuration cannot describe a different app,
even if that app happens to have an equal-looking loopback mode.

## Reader and concurrency

`OwnerReachyAccessReader` in `adapters/sqlcipher/owner_reachy_access_views.py`
accepts keyword-only `household_id`, `async_uow_factory`, `clock`, `authority`,
and `sources`. It exposes async `reachy(context)` and `access(context)`.

- Validate exact owner context/principal, UUIDs, versions, UTC clocks and the
  configured household before touching runtime sources.
- Use the existing `require_current_in_uow` owner authority inside rollback-only
  async SQL transactions before source inspection and again after awaited work.
  Never hold a transaction while awaiting the session-channel lock.
- Reject backwards/non-UTC time, expired contexts, changed authority, malformed
  composition and cancellation. Cancellation propagates unchanged.
- Reachy brackets session snapshot/revalidation plus final authorization with
  supervisor readiness and privacy epoch/raw-word observations. A changed
  bracket/token causes one full observation retry; a second change fails closed
  with the existing generic unavailable response.
- Only `snapshot()`'s exact unavailable result proves session absence. A failed
  `revalidate(old_token)` may mean replacement; retry, never translate it directly
  into false. Re-sample initially absent session after awaited authorization.
- Missing source produces null. An ordinary individual observation error may
  produce null, but never a ready claim. Fail malformed source representations
  closed. Do not expose object IDs, device/session identity, epoch/generation,
  raw words, exception details or internal diagnostics.
- Final UTC/expiry checks occur after all adapter awaits and rollback. Use the
  completion timestamp of the stable observation. This remains an as-of status:
  the route performs its existing additional owner revalidation before returning.
  Do not claim an atomic lease across runtime components or future HTTP delivery.
- No workers, detached tasks, probes, model activation, SQL DML, persistent state,
  listener, credential access, recording, gestures, VPN or provider calls.

## Console

Show Reachy and offline resources independently so the still-unavailable offline
reader cannot hide real Reachy facts. Show access separately when the privacy
read is unavailable. English/Hindi labels distinguish configured transport,
transport latch, authenticated session, privacy authority closed and unknown.
Display `observed_at` as observation time and describe its bounded meaning.
No raw state-code-only UI, false hardware readiness, or false physical-stop claim.

Preserve prepared mutation/capability/authority-freshness gates. A successful
read does not enable any mutation. No visual overhaul or browser run is required;
use existing styles and synthetic DOM tests.

## Acceptance

- [x] Strict Python/TS state matrices, UTC/null/extra-field cases and legacy
  mutation-schema compatibility pass; both generators have no drift.
- [x] Real session-channel/privacy sources exercise absence, healthy, degraded,
  closed/unknown privacy, replacement/drain and close/reopen generation races.
- [x] Real synthetic SQL owner authority verifies revoked/expired/wrong-household
  denial, rollback/no-DML and cancellation; no source access precedes auth.
- [x] Production composition uses exact sources and rejects mismatched app
  boundaries; authenticated in-memory ASGI reads return nontrivial source values.
- [x] Independent EN/HI panels and unchanged prepared controls pass DOM tests;
  affected/full console tests, typing, lint and private output build pass.
- [x] Scoped Python tests/statics and independent component/final reviews pass;
  original dirty paths are preserved. No Git/live/home acceptance is implied.

## Design self-review

The new GET contracts carry observations, not invented update history. Source
ownership and app-boundary equality are explicit. No optional capability is
enabled. Offline readiness has a distinct unresolved lifecycle, not a fake
success source. The scope is two real GET connections through client/UI, with
the rest of Phase 1 still open. Proceed under small-change preapproval.
