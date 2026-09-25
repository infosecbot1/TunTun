# Owner operational-read readiness — 2026-09-21

## Scope and current fact

This is a source inventory for only the remaining operational owner-read ports:
`reachy_reader`, `offline_capability_reader`, and `access_config_reader`.  It uses
`owner-read-source-map.md` as historical context, but the source locations below
are current-code facts.  It does not re-review or replace the already accepted
`CurrentReachySessionChannel.snapshot()/revalidate()` prerequisite.

All three are currently deliberately unavailable.  The sole production read
builder accepts identity/auth, memory, consent, and provider-budget sources at
`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:27-38`, then supplies
its `unavailable()` callable at lines 105-107 for Reachy, offline, and access at
lines 109-128.  The callable types remain closed owner-context-to-exact-DTO
ports in `apps/core/src/tuntun_core/api/owner_reads.py:78-125`; the routes call
them through the exact-model and post-await revalidation path at
`apps/core/src/tuntun_core/api/routes/owner_reads.py:168-205`.

The existing focused composition seam confirms that these three currently raise
`PermissionError("owner_read_source_unavailable")`, rather than returning an
invented success view: `tests/unit/api/test_owner_read_composition.py:406-420`
and `tests/integration/storage/test_owner_read_runtime.py:521-535`.

## Shared DTO and authority constraints

- `ReachyView` requires `state`, the truthful `ready`/`privacy_blocked` flag
  pair, a nonempty unique gesture registry, and `updated_at`
  (`apps/core/src/tuntun_core/api/operational_dtos.py:108-129`).
- `OfflineCapabilityView` requires a truthful ASR flag for its state, a closed
  prompt-catalog version, nonempty unique prompt options, and `updated_at`
  (`apps/core/src/tuntun_core/api/operational_dtos.py:151-174`).
- `AccessConfigView` requires `updated_at`, and its LAN shape is constrained by
  the selected access mode (`apps/core/src/tuntun_core/api/operational_dtos.py:267-294`).
- Owner request authentication itself is loopback-only: `OwnerRequestContext`
  rejects LAN contexts at `apps/core/src/tuntun_core/api/owner_auth.py:164-175`,
  and every owner read revalidates the current authenticated principal at
  lines 376-395.  This authority protects the request; it does not manufacture
  source observations or configuration timestamps.

The `clock.now()` value is therefore not a substitute for any of the three
`updated_at` fields.  The only timestamp-producing health probes are observation
times; they are not durable configuration/update times.

## 1. `reachy_reader` → `ReachyView`

### Available authority/observation

- `ProductionContainer` owns the Reachy supervisor and the accepted current
  session channel as process-lifetime members
  (`apps/core/src/tuntun_core/bootstrap/container.py:2023-2059`,
  `2103-2107`).  When all Reachy transport parts are installed it requires the
  complete set and includes the supervisor and current session in process
  readiness dependencies (`2141-2173`).
- The transport latch has a synchronous `ready` boolean: it is true only when
  there are no disconnect-degraded codes and no restart requirement
  (`apps/core/src/tuntun_core/adapters/reachy/session.py:186-211`).  It records
  neither transition time nor authenticated-session presence.
- The accepted current-session channel is created with the Reachy transport
  composition (`apps/core/src/tuntun_core/bootstrap/container.py:2380-2388`).
  Its accepted snapshot/revalidation contract remains at
  `apps/core/src/tuntun_core/adapters/reachy/current_session.py:161-177`;
  `require_ready()` only establishes that a current non-draining session exists
  (`78-80`).  No DTO work should alter this prerequisite.
- The only static gesture projection is the one-option closed registry,
  `REACHY_GESTURE_TEST_REGISTRY`, at
  `apps/core/src/tuntun_core/api/operational_dtos.py:297-299`.
- Privacy authority has a current closed/generation observation, but no wall
  time: `PrivacyAuthorityObservation` contains only process epoch, `closed`,
  generation, and raw word (`apps/core/src/tuntun_core/services/privacy/authority_store.py:94-100`);
  `state_snapshot()` fills those fields at lines 162-170.  The production
  container conditionally owns that authority through
  `privacy_post_response.authority` (`apps/core/src/tuntun_core/bootstrap/container.py:2255-2264`,
  `1327-1337`).
- Operational health can report a fresh **health probe** for the two Reachy
  readiness dependencies (`apps/core/src/tuntun_core/bootstrap/operational_views.py:435-448`),
  but this is not a Reachy owner-state projector.  `ReadinessComponentProbe`
  maps any dependency failure to generic `degraded`/`probe_failed`
  (`137-159`) and does not distinguish no installed transport, no authenticated
  session, restart-required transport, or privacy authority state.

### Exact projection gap

The `ReachyView` fields can only be built after a read-only projector receives
the already-owned supervisor, accepted session-channel observation, and (if
Reachy privacy blocking is part of the route semantic) the already-owned privacy
authority.  `build_owner_read_ports` receives none of those values today
(`owner_read_views.py:27-38`), and `build_owner_profile_mutation_runtime` calls
it with only the identity/action/provider sources
(`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:70-123`).

The missing decisions/snapshots are:

1. A closed mapping from component absence, transport latch state, current
   authenticated-session observation, and privacy closure to the five DTO states
   (`not_configured`, `ready`, `privacy_blocked`, `unavailable`, `degraded`).
   In particular, supervisor `ready` alone must not claim DTO `ready` because it
   does not prove a current authenticated session.
2. A truthful `updated_at` event/snapshot timestamp.  The supervisor and current
   session observations expose none, and health evidence time is merely the
   health read's observation time.
3. The intended semantics of `privacy_blocked`: the available privacy authority
   exposes only closed/generation and no Reachy-specific acknowledgement or
   transition time.  No default should infer the flag from an arbitrary health
   result.

This is read-only projection/composition work once those inputs and semantics
are authorized.  It is not authorization to start the WebSocket listener,
perform Reachy commissioning/recovery, issue gestures, inspect biometric/device
internals, or mutate the session channel.

### Existing seams

- `tests/integration/test_operational_runtime_composition.py:45-92` exercises
  production operational views without publishing usage/audit/runtime routes;
  it is a useful source-identity/health boundary seam, not a Reachy DTO test.
- Current session/transport unit and integration tests are the correct seams for
  the already accepted snapshot prerequisite; no new snapshot implementation is
  indicated by this inventory.

## 2. `offline_capability_reader` → `OfflineCapabilityView`

### Available authority/observation

- The owner DTO owns a closed prompt presentation registry and checks it has the
  same `guest-1` catalog version as the prompt module
  (`apps/core/src/tuntun_core/api/operational_dtos.py:58-70`, `301-356`).  This
  is display/test metadata only; it is not local-ASR readiness evidence.
- `_default_offline_model_registry()` only loads the governed manifest and
  constructs `ModelRegistry` (`apps/core/src/tuntun_core/bootstrap/container.py:458-467`).
  `ModelRegistry.load()` parses that manifest (`apps/core/src/tuntun_core/services/models/registry.py:644-711`).
- A registry can synchronously inspect/activate installed model files only by
  acquiring verified file descriptors.  `require_activated()` ultimately calls
  `activate()` (`services/models/registry.py:723-777`); this returns a
  caller-owned lease and is not an existing retained capability snapshot.
- `LocalAsrRecognizer` only asks the registry for both models while handling
  actual audio in `recognize()` (`apps/core/src/tuntun_core/offline/local_asr.py:81-129`).
  The default stack creates the recognizer from a supplied registry or the
  default registry at container build time (`bootstrap/container.py:3090-3128`).
- `ProductionContainer` does **not** retain an `offline_recognizer` or
  `offline_model_registry` member in its slot list
  (`bootstrap/container.py:2026-2059`).  `install_simulated_guest_app` accepts
  optional offline parts (`3170-3184`) and only wires the locally-built recognizer
  into the guest app (`3215-3231`).  That is guest-turn runtime composition, not
  an owner-read capability snapshot.
- `OperationalViews.health` deliberately constructs
  `WakeIdentityComponentProbe(identity_lifecycle, (), clock)`
  (`bootstrap/operational_views.py:417-430`).  An empty wake readiness tuple is
  always generic `degraded`/`probe_failed`
  (`220-252`), and focused composition coverage confirms the degraded missing-
  wake condition (`tests/integration/test_operational_runtime_composition.py:139-156`).
  It cannot attest that both ASR model files and the Vosk runtime are usable.

### Exact projection gap

There is no installed, retained, timestamped offline-ASR availability snapshot
from which `offline_asr_available`, the three-state DTO value, and `updated_at`
can be projected.  The missing ownership is a read-only observation held by the
installed offline runtime (including the exact model/runtime check result and
when it was observed), not another manifest loader or a call to `recognize()`.

If `state="privacy_blocked"` is to be emitted, it also needs an explicit policy
joining that retained availability snapshot to the current privacy authority.
The DTO requires `offline_asr_available=True` for that state
(`operational_dtos.py:158-166`); a closed authority alone is not proof that ASR
is installed or usable.  Conversely, a static prompt registry must never cause
`state="ready"`.

This is read-only snapshot/projection work after runtime ownership and timestamp
semantics are supplied.  It is not authorization to download/install models,
invoke Vosk with real audio, open a microphone/wake listener, run guest-turn
recovery, or add a new offline authority.

### Existing seams

- `tests/unit/offline/test_local_asr.py:43-113` supplies an injectable registry
  and decoder and proves both governed model IDs are required.  It is suitable
  for a pure snapshot-projector seam only after the real observation contract is
  defined; it is not evidence of installed runtime health.
- `tests/contract/test_owner_operational_dtos.py:348-383` covers the truthful
  state/ASR-flag matrix, and lines 493-499 cover the closed prompt registry.

## 3. `access_config_reader` → `AccessConfigView`

### Available authority/observation

- `OwnerApiBoundaryConfig` is the concrete immutable per-app boundary input:
  it accepts only `loopback`/`lan_https`, derives the required scheme, and
  validates the exact host/origin pair
  (`apps/core/src/tuntun_core/api/middleware.py:116-157`).
- The owner application currently allows only loopback composition:
  `OwnerAppDependencies.__post_init__` rejects any non-loopback boundary at
  `apps/core/src/tuntun_core/api/owner_app.py:23-51`.  It places the selected
  boundary mode into app state at lines 54-85.
- Owner authentication likewise only accepts loopback app state at
  `apps/core/src/tuntun_core/api/owner_auth.py:309-315`.  There is no configured
  LAN origin generation in `OwnerRequestContext` (`164-175`).

Thus the installed **code-level** configuration authority supports a truthful
`access_mode="loopback"` and `lan_https=None` for an already-composed owner
application.  It does not contain a configuration version, persisted record,
or update timestamp.

### Exact projection gap

`AccessConfigView.updated_at` is required (`apps/core/src/tuntun_core/api/operational_dtos.py:281-294`), but neither `OwnerApiBoundaryConfig`, app state, nor the principal
has a config change time.  `authenticated_at` is a session fact (and is used as
such by the capabilities response at
`apps/core/src/tuntun_core/api/routes/owner_reads.py:145-158`); it must not be
relabeled as config update time.

The remaining read-only requirement is therefore an authoritative configuration
snapshot/version timestamp owned by the installed owner-app composition.  Until
then this port must remain unavailable rather than emit loopback with a freshly
sampled clock time.  No new LAN configuration authority, mutation handler, or
default timestamp is authorized by this DTO read.

### Existing seams

- Boundary validation is isolated in
  `tests/security/test_owner_api_boundary.py:26-58` and unsafe config values are
  rejected at `1435-1446`.
- `tests/contract/test_owner_operational_dtos.py:702-754` covers the exact
  loopback/LAN DTO-shape validation, but it supplies a synthetic timestamp and
  does not establish configuration authority.
- `tests/integration/storage/test_owner_read_runtime.py:537-555` constructs an
  in-memory ASGI owner app with a test `OwnerApiBoundaryConfig`; it is a route
  integration seam, not installed-listener or config-history evidence.

## Composition and scope boundary

The current owner runtime shares one real passkey authority and passes its exact
sources into the already-supported owner-read adapters
(`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:100-123`).  Extending
these three readers must preserve that owner authority and the existing route
post-await revalidation; it must not create a second authentication service or
borrow mutation internals.

No source found here installs a production owner ASGI listener from
`ProductionContainer`; `OwnerApiApplication` is a closed ASGI facade whose
construction requires an already supplied boundary, auth, and read ports
(`apps/core/src/tuntun_core/api/owner_app.py:54-88`).  The application-level
paths found in this inventory are test composition paths.  Consequently, the
following remain distinct and out of scope for these reader projections:

- starting/binding an owner listener or implementing LAN access;
- Reachy connection/recommission/recovery, live gesture execution, or biometric
  and device capability work;
- offline model installation/download, microphone/wake readiness, real-ASR
  invocation, or guest runtime recovery.

## Questions requiring a major decision

1. What persisted or explicitly versioned runtime observation owns each
   operational `updated_at` (Reachy state, offline ASR capability, access
   configuration), and what event changes it?  A request-time clock read is not
   an answer.
2. What closed Reachy state table maps absent transport, unhealthy transport,
   absent/stale authenticated session, and privacy closure to `ReachyState`?
   In particular, is privacy closure intended to mask all other Reachy failures
   or only a confirmed otherwise-available capability?
3. Who owns the offline-ASR availability snapshot: the installed guest runtime,
   a startup capability supervisor, or another explicitly accepted component?
   It must prove exact model files/runtime usability without performing a
   listener, download, or audio turn during the owner read.
4. Is access configuration immutable per installed owner app, or must future
   configuration changes be persisted and versioned?  Either decision needs an
   authoritative `updated_at`; the present code has neither.

