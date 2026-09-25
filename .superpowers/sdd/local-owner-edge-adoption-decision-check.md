# Local owner / Edge adoption decision check — 2026-09-23

Source-only review of ROOT's pending question: adopt installed-service owner,
first-owner setup and lockout-recovery routes only on the Mac local listener;
separate the robot/Edge application boundary; retain shared managed lifecycle
and storage. This report records no approval and selects no additional option.
Core paths below are relative to `apps/core/src/tuntun_core/`.

## Conclusion

**If the user approves that choice, it is sufficient to plan the actual connected
first-owner/recovery composition.** No additional inseparable major authority
decision was found. Dependency wiring, listener-specific dispatch, shared resource
ownership, readiness separation and registration of the already-approved narrow
ceremonies are ordinary implementation decisions within that choice.

It does not authorize installation, live listeners/network, native authentication,
real credentials/installed data, robot access or VPN changes. It neither completes
the source implementation nor establishes installed capability. All current holds
remain; `local_presence_async_implementation` owns runtime work, not this report.

## What the source actually provides

1. `bootstrap/container.py:3828–3846` implements
   `production_installed_phase1_application` as only `/health/ready` on FastAPI.
   It ignores layout/settings and constructs no owner services or owner application.
2. `deploy/runtime_control.py:387–402,469–519` chooses that factory and constructs
   the existing admin and private-LAN Edge listener records. Both receive **the same
   app object**, with one `OwnedServiceApplication`. Appending owner routes to this
   app alone would not implement the selected per-listener application boundary.
3. `deploy/runtime_control.py:804–835` additionally registers `/health/protocol`
   and `/health/probes/{probe_name}` on that same app. They expose runtime/listener
   metadata. The new composition must deliberately place diagnostics; it must not
   accidentally publish local owner/setup/recovery routes through a catch-all.
4. `api/owner_app.py:23–53,56–111` already supplies the exact loopback-only
   `OwnerAppDependencies` and `create_owner_app`. Its ASGI facade wraps all ordinary
   auth/read/profile/search/status/download/static routes in owner middleware.
   It does not currently register setup/recovery routes or expose `add_api_route`.
   Consequently the installed factory/protocol registrar contract needs explicit
   composition adaptation, not access to the facade's private inner application.
5. `api/middleware.py:117–157,176–225` fixes canonical HTTP origin/Host to exact
   `127.0.0.1` for loopback mode, rejects proxy-header trust and non-HTTP/WebSocket
   owner traffic, and enforces Origin. `api/owner_auth.py:309–395` keeps ordinary
   proof/session authentication distinct. No guard needs weakening for adoption.
6. `config/settings.py:54–79` defaults local admin to `127.0.0.1:8787`, Edge to
   port `7443`, reserves LAN-admin `8443`, and requires distinct ports. The broader
   settings acceptance of loopback IPs is not permission to relax the owner's
   exact `127.0.0.1`/RP/origin contract; unsupported combinations must fail closed.
7. `deploy/service_application.py:28–32,101–152` owns one loop, strict lifespan,
   admission and cooperative teardown. `deploy/runtime_control.py:530–545` closes
   admission, requests listener stop, drains the application and joins listeners.
   Preserve that ownership model; separate route surfaces do not mean duplicate
   storage writers, process leases, native helpers or independent Core processes.
8. Current `_storage_ready` is an audit compatibility check, not shared repository
   composition (`deploy/runtime_control.py:551–560`). Actual ports/repositories
   still need lifecycle-owned construction from approved installation storage.

## Exact meaning of the Edge side

There is no interchangeable production robot ASGI app demonstrated by this source.
`api/app.py:21,184` is explicitly the simulated-guest application. Robot-side
`apps/edge/src/tuntun_edge/bootstrap/managed.py:32–98,128–166` builds the managed
WebSocket **client**, with commissioning, secure-time, release, firewall, boot and
controller gates. Missing production dependencies fail closed; it is not a Core
HTTP server to mount next to the owner app.

Core's actual commissioned transport is `ReachyWssServer`:

- `adapters/reachy/wss_server.py:385–405` itself binds the endpoint using TLS and
  fixed time/application subprotocols. The installed `_ASGIHTTPListener` currently
  binds a plain HTTP socket (`deploy/runtime_control.py:634–675,857–895`). Neither
  may concurrently own the same Edge address/port, and HTTP is not a substitute
  for the commissioned WebSocket protocol.
- `adapters/reachy/wss_server.py:576–604` verifies TLS 1.3, exact pinned client
  certificate and current device generation before time/application sessions.
  This security contract remains intact under the proposed separation.
- `bootstrap/container.py:2629–2648,2883–2933` requires a process lease and a
  complete Reachy transport dependency set, then constructs the WSS server and
  managed transport lifecycle. Partial transport composition raises an error.
- `bootstrap/lifecycle.py:713–733` starts WSS and waits for an authenticated robot
  before its budget lifecycle. It must not be blindly reused as the prerequisite
  for local first-owner setup, which precedes commissioning.

Thus “separate Edge app” means a listener-specific robot-facing boundary in the
same managed service, not a second service, a new socket, a bypassed device identity,
or an assertion that a production Edge ASGI app already exists. Source planning
must settle explicit transport ownership and fail-closed unavailable behavior;
it need not change the robot protocol or manufacture commissioning credentials.

## In-scope planning consequences; no further major question required

1. Construct one installed composition with local-owner entrypoint, separately
   selected Edge entrypoint/transport and one resource/lifecycle owner. Select the
   entrypoint from trusted listener configuration, never HTTP Host/proxy headers.
2. Build storage/clock/audit/identity/auth dependencies once, then the approved
   setup/recovery coordinators and local route ports. Keep ordinary session-backed
   routes unchanged; session-free ceremonies get their own narrow authority ports.
3. Keep owner static assets and every setup/recovery route exclusively inside the
   direct local owner boundary. Preserve exact RP/origin, current-owner and fresh
   never-owned eligibility, all factors, atomic closure/replacement and retirement.
4. Separate local ceremony availability from robot readiness without reporting
   unavailable robot/global capabilities as ready. Current startup unconditionally
   discovers LAN (`runtime_control.py:469–478`), and installed health requires all
   probe values true (`container.py:3837–3843`); the connected plan must account for
   precommissioning ordering rather than silently inherit these dependencies.
5. Plan negative source tests for cross-listener route absence, unchanged owner
   transport checks, no identity fallback, exactly-once shared startup/teardown,
   admission/cancellation draining and no duplicate Edge bind. Test execution
   remains with the runtime owner under existing approvals.

LAN owner access, a different RP/origin, weaker setup/recovery factors, a separate
daemon/storage authority, robot TLS/commissioning policy changes or live rollout
would exceed the pending option. None is needed merely to plan this local split.
The first-owner and lockout authority proposals already decide those ceremonies;
the pending application-boundary decision fills the remaining composition hold.
