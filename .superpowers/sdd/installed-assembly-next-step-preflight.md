# Installed assembly next-step preflight

Date: 2026-09-22

## Verdict

There is no remaining offline production-code slice on the critical path to the
first supervised guest PTT home play. That path is already source-connected and its
full offline rehearsal is accepted. The next evidence for that milestone must come
from the separately authorized installed/live checks; another synthetic assembly
would repeat accepted work rather than retire a source gap.

The long-running installed daemon is a different milestone. Its event-loop/lifespan
owner is accepted, but its default application factory is still health-only and
does not compose `ProductionContainer`, installed storage, the owner runtime, or the
owner ASGI facade. That broader installed owner assembly is unfinished. It cannot be
safely activated as an isolated “small wiring” change on the current supervisor,
because the supervisor passes one mutable FastAPI application to both the loopback
admin socket and the legacy Edge socket. Adding owner routes there would violate the
already-fixed loopback-only owner boundary.

Therefore:

1. **First supervised home play:** the existing final installed-PTT plan and accepted
   implementation are sufficient; no new offline plan or code increment is warranted.
2. **Installed owner daemon:** retain the exact post-hold implementation handoff below,
   but do not release it until the already-recorded transport/package boundary and the
   current owner-approval correction increment are accepted and frozen. This document
   does not restate, amend, or infer an answer to that pending question.

This is a static source preflight only. No production or test file was changed, and
no execution, import, Python, SQL, network, browser, listener, installation, Reachy,
VPN, real database, credential, or Git action was performed.

## Accepted contracts that must not be rebuilt

### Installed service loop

The accepted installed-loop plan intentionally retained the readiness-only factory,
route inventory, and listener configuration and prohibited owner-route or Edge/WSS
changes (`docs/superpowers/plans/2026-09-20-installed-service-loop.md:15-24`). Its
Task 2 fixed the default `ProductionServiceRuntime` call path while preserving the
factory signature `(layout, settings, status) -> FastAPI`
(`docs/superpowers/plans/2026-09-20-installed-service-loop.md:66-103`). The final
checkpoint records 89 passing cases and independent approval, limited to that
readiness-only service (`.superpowers/sdd/installed-loop-checkpoint.md:1-30`). Do
not redispatch the loop/lifespan owner or add a second event-loop abstraction.

The concrete accepted runtime owner is `OwnedServiceApplication`: startup completes
before listener acquisition/status publication; admitted requests run on the same
loop; stop closes admission, drains owned tasks, performs lifespan shutdown, and
joins the listener owners. The current service should continue to consume that
owner rather than introduce a parallel supervisor.

### Installed guest PTT composition

The final installed-PTT plan exercises the exact production entry seam:

```text
live_cloud_talk_gate_available()
production_live_cloud_dependencies()
run_live_cloud_reachy_managed(..., runtime=ReachyA05TalkRuntime(...), turns=1)
```

That is the checked Task 2 contract at
`docs/superpowers/plans/2026-09-20-installed-ptt-rehearsal.md:74-125`. The accepted
checkpoint says the resulting offline turn used real SQLCipher/head, runtime
identity, activation, three consent grants, SDK/adapters, routes, budget/receipts,
core/edge framing, playback, safety ACK, durable context close, and owned cleanup
(`.superpowers/sdd/installed-ptt-rehearsal-checkpoint.md:10-35`). It is not a fake
readiness or fabricated whole-turn result.

The earlier readiness report's proposed offline rehearsal is historical: its latest
block explicitly says that rehearsal is complete and must not be repeated
(`.superpowers/sdd/first-home-playtest-readiness.md:10-23`).

### Owner mutation/read/application composition

`build_owner_profile_mutation_runtime` is already the closed production assembly
boundary. It consumes the exact household, installed UoW factory, clock, key bundle,
`ActionMemoryRuntime`, identity authentication, WebAuthn RP, and four production
read-source bundles (`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:75-95`).
It enforces exact concrete types, common source boundary/privacy authority, the
installed lifecycle action provider, one production auth service, and one shared
UoW factory (`owner_mutations.py:96-148`). It returns one
`OwnerProfileMutationRuntime` containing auth, reads, mutation coordinator,
profile-mutation ports, one-time download ports, and memory-approval locator
(`owner_mutations.py:47-54,183-217`).

Do not separately call `build_owner_read_ports` in installed assembly. The mutation
builder already calls it with `action_memory.memory_queries`,
`action_memory.action_proposals`, `action_memory.child_memory_consents`, and the
same auth/keys/source bundles (`owner_mutations.py:120-148`). The read builder
requires exact type and identity relationships, including one
`ProductionOwnerPasskeyAuthService`, one UoW factory, one boundary, one privacy
authority, and approval-history material identical to `keys.action_parameters`
(`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:36-92`).

The accepted full application construction is:

```text
owner = build_owner_profile_mutation_runtime(...)
app = create_owner_app(
    OwnerAppDependencies(
        boundary=owner.reads.bound_boundary,
        auth=owner.auth,
        reads=owner.reads,
        profile_mutations=owner.profile_mutations,
        downloads=owner.downloads,
    )
)
```

The connected storage/runtime witness uses exactly that identity
(`tests/integration/storage/test_owner_read_runtime.py:347-363,573-581`).
`OwnerAppDependencies` rejects a boundary object different from the one bound into
the reads and accepts only exact auth/read/mutation/download/status/static types
(`apps/core/src/tuntun_core/api/owner_app.py:24-53`). `create_owner_app` then
registers auth, reads, profile mutations, search/status/download routes and wraps
the inner FastAPI object in `OwnerApiSecurityMiddleware`
(`owner_app.py:56-90,110-111`). No installed assembler should reach into its private
inner app or reconstruct its dependency state.

The currently explicit unavailable owner readers are search, search status, and
audit (`bootstrap/owner_read_views.py:177-201`; connected witness
`tests/integration/storage/test_owner_read_runtime.py:550-564`). They must remain
ordinary fail-closed ports until their separately accepted increments bind them;
installed assembly must not return empty successful substitutes.

## Actual current entrypoints and call graphs

### Long-running installed daemon

The packaged script is
`tuntun-core-service = tuntun_core.deploy.lifecycle:service_main`
(`apps/core/pyproject.toml:32-36`). Its exact source call chain is:

```text
service_main(config argv)
  -> run_production_service_runtime(config)
  -> load_settings(config, {})
  -> ReleaseLayout.for_home(owner_home())
  -> ProductionServiceRuntime(layout, settings).run_forever()
  -> ProductionServiceRuntime.start/_start()
  -> InstalledPhase1Runtime(layout, settings, status).application()
  -> _installed_phase1_application_factory()
  -> bootstrap.container.production_installed_phase1_application(...)
```

Evidence: `deploy/lifecycle.py:1499-1518`,
`deploy/runtime_control.py:995-1001,1173-1184`, and
`deploy/runtime_control.py:387-402,445-469`.

Inside `_start`, the runtime still creates two listeners—configured admin and the
LAN Edge port—then constructs one application, mutates it with protocol/probe
routes, wraps it once in `OwnedServiceApplication`, and hands that same application
to both listener objects (`deploy/runtime_control.py:469-522`). The route injector
requires `app.add_api_route` (`runtime_control.py:804-823`).

The selected production factory is still only:

```text
FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
GET /health/ready
```

It discards `layout` and `settings` and never constructs storage, a container, an
owner runtime, static assets, or status subscription
(`apps/core/src/tuntun_core/bootstrap/container.py:3458-3476`). This is the exact
remaining installed-app gap; the class name is not evidence of installed household
composition.

### First supervised guest PTT

The shortest source path remains separate from the service daemon:

```text
tuntunctl talk --mode live-cloud --transport ssh --activation ptt --turns 1
  -> hardware opt-in and Reachy runtime readiness
  -> live_cloud_talk_gate_available()
  -> production_live_cloud_dependencies()
  -> run_live_cloud_reachy_managed(...)
```

The CLI branch is at `apps/core/src/tuntun_core/cli/commands/talk.py:422-465`.
The gate/dependency bridge is at
`apps/core/src/tuntun_core/bootstrap/live_cloud_poc.py:109-133`.

The production dependency builder loads the packaged resource bundle and creates
the installed composer (`bootstrap/installed_live_cloud_production.py:863-872`).
Its provider-free runtime qualifies the existing installation, obtains installed
keys/UoW/clock, builds exactly one `ProductionContainer`, starts it, and on stop
closes the container before installed storage
(`installed_live_cloud_production.py:503-619`). Admission resolves the sole current
household/device from SQL, then creates the real guest session and disclosure
ceremony (`installed_live_cloud_production.py:662-706`; resolver
`bootstrap/installed_live_cloud.py:134-185,684-717`).

Nothing in this call graph invokes `ProductionServiceRuntime`,
`production_installed_phase1_application`, `build_owner_profile_mutation_runtime`,
or `create_owner_app`. Therefore installed owner-daemon completion is not a source
prerequisite for the first supervised guest PTT.

## Precise unfinished installed-owner wiring

These are the concrete missing links; they are not a generic readiness inventory:

1. **Installed access is private to the one-shot PTT composer.**
   `_InstalledAccess` owns paths, engine, UoW factory, clock, Task 1 keys, runtime
   identity and activation services, and closes factory before engine
   (`installed_live_cloud_production.py:126-144,198-218`). The daemon factory does
   not call it, and its module exports nothing (`installed_live_cloud_production.py:875`).
   The long-running app needs an accepted public installed-resource owner rather
   than importing these private PTT classes.
2. **No daemon-owned `ProductionContainer`.** The health-only factory does not use
   `layout` or `settings`; consequently there is no `task1_identity`,
   `action_memory`, production provider/read sources, process lease, or lifecycle
   for the owner builder to consume.
3. **No owner household selection at daemon startup.** The owner builder requires a
   concrete `household_id`. The existing public
   `InstalledGuestLiveContextResolver` also requires exactly one non-revoked Reachy
   device (`installed_live_cloud.py:684-717`), so reusing it would make owner-console
   availability incorrectly depend on a Reachy row. A daemon owner scope resolver
   must derive the sole current owner household without caller-authored scope or a
   device requirement, using the same UoW/rollback/cancellation discipline. This is
   an implementation requirement already implied by one owner-managed household,
   not permission to choose an arbitrary row.
4. **No installed owner boundary construction.** `NetworkSettings` already restricts
   `admin_host` to loopback and keeps listener ports distinct
   (`apps/core/src/tuntun_core/config/settings.py:54-79`). Assembly must derive one
   exact boundary/RP from that configured host and port and pass the same boundary
   object to all source bundles, the owner runtime, and `OwnerAppDependencies`.
5. **No installed static/status binding.** `OwnerAppDependencies` permits an exact
   `AdminStaticBundle` and `OwnerStatusPorts`, but the daemon factory supplies
   neither. `ReleaseLayout` defines the installed root/current/data/model paths but
   no admin-dist member (`deploy/lifecycle.py:259-299`); the artifact location must
   come from the already-approved package layout, not a guessed path. Likewise, no
   production status-event subscriber builder currently exists. Default-unavailable
   status is honest for an API-only first slice; claiming the complete console is not.
6. **The current supervisor has no safe owner application slot.** The owner facade is
   callable but intentionally has no `add_api_route`; the runtime's health-route
   injector assumes a mutable FastAPI. More importantly, the same app is passed to
   both sockets. Unwrapping the facade, mutating its private inner app, or exposing
   it on the Edge listener would bypass or widen the direct-listener boundary.
7. **No single-core migration.** The one-shot PTT path and a future daemon-owned
   container would both acquire the process lease if run independently. The current
   first-play path remains intentionally disposable; a daemon promotion must not
   create a second container owner or silently redirect the accepted CLI path.

## Smallest next offline slice and its hold boundary

### What can proceed offline after the held prerequisites are released

The smallest defensible source increment is one **connected installed owner
application assembly slice**, not a standalone resolver or unused factory. It must
be implemented only after the current owner builder bytes are accepted/frozen and
the existing transport hold is released.

**Production responsibility**

- Add one focused installed application-composition module rather than extending
  the one-shot PTT module or reconstructing owner internals.
- In the real service factory path, acquire one installed resource owner, build one
  `ProductionContainer`, resolve the sole current owner household, derive one exact
  loopback boundary/RP, obtain all four read-source bundles from that same container
  and boundary, call `build_owner_profile_mutation_runtime`, and call
  `create_owner_app` with that runtime's exact auth/reads/profile-mutations/downloads.
- Start/stop order is installed resources -> container -> owner app lifespan/request
  admission, then reverse cleanup. Preserve primary and secondary failures and never
  detach cleanup.
- Keep search/search-status/audit unavailable unless their own accepted increments
  are present at the frozen implementation baseline. Do not add static/status success
  claims in this slice without their real installed suppliers.
- The resulting owner app must be called by the production service path and bound
  only to the loopback admin endpoint. An optional constructor parameter or helper
  used only by its own unit test does not satisfy this slice.

**Connected offline test boundary**

- Add one focused integration test that invokes the repository-selected installed
  factory through `InstalledPhase1Runtime.application`, with private temporary
  SQLCipher/head, synthetic Task 1 keys/current owner, packaged-resource substitutes,
  fake external/OS boundaries, and no socket opening.
- Assert object identity: one factory/clock/key bundle/container action runtime,
  one auth service in all auth slots, source bundles sharing the exact boundary and
  privacy authority, and `OwnerAppDependencies` receiving the exact owner runtime
  auth/reads/profile-mutation/download objects.
- Drive real ASGI passkey login plus at least one accepted read and one accepted
  prepared-mutation/one-time-download path. Assert the explicitly unavailable read
  remains a no-store 503, not an empty 200.
- Assert construction failure at each acquired layer and cancellation during startup
  still close the container/process lease, UoW factory, and engine exactly once, with
  primary/secondary failure visibility.
- Assert the Edge-side application/state has no owner dependency attributes or
  `/api/v1` route, and assert owner application construction is not published before
  installed scope and container readiness succeed.

This slice is intentionally coupled: a test-only owner factory would repeat existing
owner composition tests, while service wiring without the connected identity and
cleanup assertions could expose a second authority graph.

### What is blocked rather than offline work

- Any edit that activates owner routes in the current shared listener arrangement or
  depends on the already-pending transport/package decision remains held. This report
  neither restates nor answers that decision.
- Dependency installation/lock resolution, service installation, real listener
  startup, and packaged release mutation are operational steps and were not authorized
  here.
- Promoting the daemon to the sole container owner and changing the accepted direct
  first-play CLI ownership is outside this small slice; do not infer that migration.

## Exact next action

For the first supervised home play, do not open another offline implementation task.
Retain the accepted PTT plan as the final offline source proof. The next action is the
already-gated, attended read-only installed/Reachy/provider preflight followed—only
under its own explicit authority—by the existing one-turn CLI ceremony. Until that
authority exists, the milestone is blocked by external state/permission, not missing
offline application code.

For the broader installed owner daemon, freeze this handoff and release the connected
assembly slice above only after both prerequisites named in its hold boundary are
satisfied. There is not yet an existing final executable plan for that daemon slice;
the installed-loop plan is complete but deliberately readiness-only, and the PTT plan
is complete but deliberately uses the separate direct CLI/container path.
