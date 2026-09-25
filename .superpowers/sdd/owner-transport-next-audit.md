# Next owner transport/application slice — 2026-09-20

## Current status override

The loop/lifespan prerequisite proposed below is now ACCEPTED OFFLINE (89 tests,
final integrated review Approved). Do not repeat it or treat the historical
per-request-loop finding as current. The readiness-only route boundary and full
owner HTTP/WSS composition gaps remain. See `installed-loop-checkpoint.md`.
`owner-http-server-proposal.md` now supplies a concrete Uvicorn/Click package and
local-only integration proposal; approval is pending. No package was installed
and no listener, installed setup, robot or VPN was touched.

## Original source assessment

Focused source audit; no implementation, listener, application subprocess,
installed database, Keychain, provider, hardware, SSH/VPN, installation, or commit.
Historical entrypoint/readiness audits were read first. Their absent-reader finding
is superseded by the current accepted internal bundle: five real read sources and
fourteen explicitly unavailable sources after the accepted backup-list work.

## Verdict

Persistent process-loop ownership, lifespan startup/shutdown, and separate owner
and Edge exposure are already required by the accepted architecture. They do not
require another product-design approval. A bounded offline implementation of the
existing service's loop/lifespan boundary can proceed using the retained Python/ASGI stack.
It must be reported as prerequisite integration, not an installed usable console
or completed production HTTP transport.

Correction after focused Edge ownership follow-up: an Edge ASGI application slot
would misrepresent the retained architecture. `ReachyWssServer` is a standalone
websockets server already owned by `ProductionReachyLifecycle`. A new two-ASGI-app
bundle alone would be scaffolding, and starting it alongside the legacy 7443 bind
would conflict with the real WSS owner. The initial bundle recommendation is
withdrawn.

The minimum concrete production-connected slice is persistent loop and ASGI
lifespan ownership in the existing `ProductionServiceRuntime` call path, with
`_ASGIHTTPListener` dispatching its existing readiness/control requests to that
loop. This is a useful limited prerequisite; it does not connect the installed
owner runtime or repair the Edge exposure. No sensitive owner route is added.
The higher-impact full installed composition is not implementation-ready merely
because the five reader ports now exist: its fixed installed resources, WSS
ownership transfer, and production HTTP transport must be concretely composed.

## Evidence and concrete constraints

- Accepted anchor `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:229`
  assigns dedicated numeric-address WSS/mTLS Edge service to 7443. Lines 240–242
  specify exact loopback owner HTTP/proof authentication and separately commissioned
  HTTPS/passkey LAN 8443. `docs/superpowers/plans/2026-08-27-tuntun-phase1-control-console-execution.md:27`
  independently fixes the listener distinction. This is an existing boundary,
  not an unresolved choice about public or LAN exposure.
- The same accepted plan at line 5835 requires supervised startup, fail-closed
  LAN admission and periodic verification; the anchor at line 359 requires the
  shared asynchronous SQLCipher UoW lifetime. Optional LAN implementation is not
  required to deliver the first loopback-only composition.
- `apps/core/src/tuntun_core/deploy/runtime_control.py:416` still owns a synchronous
  supervisor. At line 495 onward it builds one app and passes that same object to
  both listeners, then publishes the status file. `_ASGIHTTPListener` at line 592
  creates a thread per listener, serially handles connections, calls `asyncio.run`
  per request, and never runs ASGI lifespan. `_invoke_asgi` at line 705 buffers
  the entire response; `_read_http_request` at line 785 does not frame a complete
  request body. These observations are source findings, not live exploit tests.
- `apps/core/src/tuntun_core/bootstrap/container.py:3291` returns only readiness
  FastAPI routes and ignores layout/settings. It does not construct the real
  production owner composition. `ProductionContainer.start` at line 2922 and
  `stop` at line 2999 already own worker/lease/storage ordering. Reuse this
  lifecycle rather than starting the same container once per listener/app.
- `apps/core/src/tuntun_core/bootstrap/container.py:2441` constructs the standalone
  `ReachyWssServer`; line 2460 installs it in `ProductionReachyLifecycle`.
  `apps/core/src/tuntun_core/bootstrap/lifecycle.py:681` owns that lifecycle;
  its startup starts WSS, waits for an authenticated session, then starts the
  budget lifecycle. `apps/core/src/tuntun_core/adapters/reachy/wss_server.py:385`
  binds the commissioned address/port with its TLS context using the retained
  `websockets.asyncio.server.serve` adapter at line 1062. This is not an ASGI app.
  `ProductionServiceRuntime.start` currently also binds the Edge port, so its
  legacy Edge HTTP listener must be removed in the same integration that transfers
  ownership to the real WSS lifecycle. Do not let both bind, substitute HTTP for
  WSS, or invent an ASGI Edge adapter.
- The actual installed call chain is `deploy/lifecycle.py:1509` `service_main`
  → `deploy/runtime_control.py:839` `run_production_service_runtime`
  → `ProductionServiceRuntime.run_forever/start`
  → `InstalledPhase1Runtime.application` → the readiness factory. This chain
  currently never calls `ProductionContainer.build` or the owner-runtime builder.
  A production-source search for `build_owner_profile_mutation_runtime(` finds
  its definition only. `ProductionContainer.build` at line 2167 needs fixed
  storage, identity keys, clock, prompts, budget/catalog, and (for WSS) complete
  commissioned endpoint/TLS/device/pairing/session/handler/time dependencies.
  Merely adding an injected optional container cannot satisfy that missing chain.
- `bootstrap/installed_live_cloud_production.py:628` provides an installed POC
  assembly precedent, but it constructs an unavailable prompt sink and passes no
  WSS dependencies to `ProductionContainer.build`. It cannot be silently promoted
  into the complete household service or treated as the missing Edge assembly.
- `apps/core/src/tuntun_core/api/owner_app.py:54` supplies the actual protected
  ASGI facade; `OwnerAppDependencies` explicitly permits loopback only. Its inner
  FastAPI object is private and the facade has no `add_api_route`. Consequently,
  replacing the readiness factory with the owner facade is not sufficient:
  `_register_service_protocol_routes` currently assumes a mutable FastAPI app.
  Define a closed routing/composition boundary for existing service health routes
  without unwrapping or bypassing owner middleware for `/api/v1` or static content.
- `apps/core/src/tuntun_core/api/middleware.py:178` already forwards lifespan;
  it validates direct transport facts and rejects proxy headers. Preserve exact
  peer/server/host/scheme/raw-path facts and the direct-listener model. The owner
  body limit is 1 MiB (line 14), larger than the old listener's 64 KiB whole-request
  cap. Existing encrypted profile download support also exceeds that request cap;
  do not reuse a request cap as a response cap.
- `apps/core/src/tuntun_core/api/routes/status.py:33` explicitly relies on one
  process-local event loop for the connection registry; its SSE responses require
  incremental delivery and disconnect cleanup. A long-running request cannot
  monopolize the listener or be accumulated indefinitely.
- `apps/core/src/tuntun_core/bootstrap/owner_mutations.py` already constructs
  auth, reads, mutation coordinator and one-time downloads from the same household,
  UoW factory, keys, clock and action runtime. Do not create a second authority,
  independently loaded key bundle, or successful empty read ports.
- `apps/core/pyproject.toml` retains FastAPI, HTTPX and websockets. `uv.lock:270`
  contains h11 transitively, but neither uvicorn nor hypercorn is in the lock.
  A transitively present HTTP parser is not an accepted production server or a
  reason to silently assume packaging support for a new direct dependency.

## Bounded implementation contract

1. Keep the existing production entrypoint, application factory and route inventory.
   In `ProductionServiceRuntime.start`, create one process-owned persistent event
   loop, construct the installed ASGI application on that loop, register its current
   protocol routes, and complete one ASGI startup handshake before starting request
   admission or publishing runtime status. This is required behavior in the default
   call path, not an optional constructor argument unused by production.
2. Replace `_ASGIHTTPListener._handle`'s per-request `asyncio.run` with submission
   to that same owned loop. Both legacy listeners currently share this one app;
   run its lifespan once. Do not add owner routes, new Edge application slots,
   real-container startup, or a second 7443 owner in this limited slice.
3. `ProductionServiceRuntime.stop` closes admission/listeners, observes or cancels
   submitted requests with a finite shutdown bound, runs the matching ASGI shutdown
   handshake once, and closes/joins the loop. Cover startup failure after each
   acquired resource and repeated/concurrent stop. Preserve primary failures and
   observe all cleanup. A startup timeout/failure must not leave a status claiming
   a running service or a surviving loop/listener.
4. Preserve explicit limitations: current parser/response buffering/serial accept
   remain unsuitable for the sensitive owner app; the legacy 7443 HTTP readiness
   listener remains an existing unfinished Edge integration, not a proper gateway.
   This slice delivers process-loop/lifespan plumbing for the installed readiness
   service only. It cannot be reported as installed owner or Edge completion.
5. A subsequent real household composition must assemble existing owner ports from
   the same installed identity/action/UoW authorities, run the container once,
   transfer 7443 exclusively to its existing WSS lifecycle, derive inventory from
   actual bound endpoints, and attach owner HTTP only after its transport is ready.
   Use loopback-only owner mode initially. No optional uncalled factory counts.

## What still needs a larger decision

No unresolved product choice blocks the limited existing-service loop/lifespan
repair above. Full installed composition additionally needs a concrete fixed
resource/authority assembly plan and the legacy-to-WSS ownership transfer. These
are missing integration work, not permission to redesign the accepted Edge stack.
The separate full HTTP-server implementation needs an explicit bounded plan:
adopt a packaged maintained ASGI server versus substantially expanding the
repository-owned socket server. The existing architecture does not select one.
With the present no-new-dependencies constraint, installing/promoting a new
server is outside scope; do not request broad approval until there is a concrete
reviewable dependency/packaging proposal. A complete custom HTTP/ASGI server is
substantially larger than a minor framing patch and should not be smuggled into
this slice. Its maintenance and protocol scope need explicit review.

Adding a proxy/TLS terminator, multiple processes/workers, new public/LAN exposure,
or new commissioning semantics would change accepted trust or runtime boundaries
and require a major design decision. Single-loop ownership, distinct app routing,
startup rollback, and loopback-only composition do not themselves make those changes.

## Offline evidence strategy

- Exercise `ProductionServiceRuntime.start/stop` itself with synthetic installed
  application and fake socket factories, replacing storage/device probes at their
  existing boundaries. Assert identical loop identity at lifespan startup, requests
  submitted through both legacy listeners, a lifespan-owned task, and shutdown.
  Assert one lifespan start/stop despite two listeners. Do not merely test a new
  helper in isolation; prove the default supervisor dispatch uses it.
- Assert no request admission or ready publication before startup completion;
  fail startup at each component, cancel startup/stop, fail a worker after startup,
  and verify fail-closed readiness and complete bounded cleanup.
- Assert the limited slice retains readiness/protocol routes and introduces no
  owner route on either legacy listener. For future actual owner/WSS integration,
  verify the WSS serve factory receives exactly one commissioned bind and that
  the HTTP socket factory is never asked for that address/port. Retain WSS path,
  TLS and signed device admission tests rather than creating an Edge ASGI fixture.
- Future owner composition tests must reuse the actual facade and existing
  auth/read/profile/download tests; preserve five real/fourteen-unavailable ports.
  Streaming/disconnect tests belong to the future complete HTTP transport; passing
  direct ASGI streaming tests cannot prove the current buffering listener streams.
- Future framing work should use fake byte streams for fragmented headers/bodies,
  complete-message boundaries, bounded bodies and slow clients, incremental
  responses and failed sends. Do not add or run live listener or subprocess tests
  under current authorization.
- Existing `tests/integration/deploy/test_runtime_live_repair.py` starts sockets
  and has a multiprocessing test; it is useful source context but is excluded
  from this offline verification run. This audit ran no tests.

The earlier read-readiness audit's advice to settle transport design before
activation remains correct. It does not imply all prerequisite application and
lifecycle work must wait for user approval.
