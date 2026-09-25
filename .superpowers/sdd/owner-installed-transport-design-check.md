# Installed owner transport/composition design check

2026-09-20. Bounded read-only design check at HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`. This report does not activate a
listener or process, open an installed database or Keychain, contact Reachy or a
provider, install a dependency, use the network, or change production code.

## Decision

Replace the private `_ASGIHTTPListener` with one explicitly packaged production
ASGI server (recommend **Uvicorn with its h11 HTTP implementation**) and expose an
exact two-application installed bundle:

- `owner`: `OwnerApiApplication`, bound only to the configured exact IPv4
  loopback admin socket;
- `edge`: a separately constructed Edge/health application, bound only to the
  selected RFC1918 Edge socket, with no owner routes or owner dependency state.

Run both server instances as tasks on **one process-owned persistent asyncio event
loop**, pass already-bound sockets to them, and give the shared installed
composition a single start/stop owner on that same loop. Let each server drive its
ASGI application's lifespan. Stop admission first, request graceful server
shutdown, bound the drain, cancel residual connection tasks, then stop the shared
composition and close storage/sockets even when startup, serving, or cleanup
fails. Do not retain `_read_http_request`, `_scope_from_request`, `_invoke_asgi`, or
`_http_response` as an alternate production path.

The recommended eventual ownership model is that this long-running installed
service becomes the **sole `ProductionContainer`/`CoreProcessLease` owner** and
hosts owner, Edge, and supervised runtime capabilities on its one loop. The
current `tuntunctl talk` direct disposable-container path must not be silently
left as a second core owner after that promotion. That process-boundary migration
is a major choice requiring approval and is not needed before first home play.

Uvicorn is not presently a declared or locked dependency and is not installed in
the inspected environment. `h11==0.16.0` is present only transitively through the
HTTP client stack; Hypercorn is also absent. Depending directly on h11 and growing
a repository-owned HTTP/ASGI server is substantially more code and protocol risk
than declaring and pinning a mature ASGI server. The implementation therefore
must add Uvicorn as a direct production dependency and update the lock/build
artifacts; it must not import an accidentally installed optional package or
silently fall back to the old listener.

## First supervised home play is not gated by this HTTP work

The current first-play path does not call `ProductionServiceRuntime` or its HTTP
application factory. `tuntunctl talk --mode live-cloud --transport ssh` builds
`LiveCloudPocDependencies` through
`bootstrap/live_cloud_poc.py:production_live_cloud_dependencies()`, which delegates
to `bootstrap/installed_live_cloud_production.py`. Its
`_InstalledProviderFreeRuntime.start()` opens the installed access, builds and
starts `ProductionContainer`, then the managed runner invokes the Reachy runtime
directly. No `_ASGIHTTPListener`, `/health/protocol`, owner route, or owner-read
port occurs on that call graph.

Therefore the owner transport, the fifteen still-unavailable owner readers, and
owner backup/browser delivery are **not prerequisites for the first supervised
guest/Reachy home play** under the current CLI architecture. They can follow that
playtest. Making the play path depend on the installed HTTP daemon would be a new
process/product architecture choice and is not recommended as part of this slice.

There is also a forward conflict to preserve explicitly:
`ProductionContainer.build()` acquires the lifetime-held owner-only
`core-process.lock`, and the current direct live-cloud run builds that container.
A fully composed owner service needs the same identity/action/container lifetime.
Running both as independent installed cores is not an acceptable shortcut, even
though SQLCipher uses WAL and unpooled connections. Before owner activation,
choose one core owner. The recommendation is the daemon as sole owner plus an
authenticated bounded local control seam for future talk invocations; keeping the
disposable CLI path for the first supervised play is the lower-risk interim state.

## Why the current listener is not repairable by a small patch

`apps/core/src/tuntun_core/deploy/runtime_control.py` currently:

- constructs one app and hands that same object to both admin and Edge sockets;
- accepts and handles connections serially in a socket thread;
- calls `asyncio.run()` once per request, so process-local async locks, task
  registries, status leases, SQL async resources, and cancellation cannot have one
  stable owning loop;
- never sends ASGI lifespan startup/shutdown;
- stops reading as soon as `\r\n\r\n` appears in one received chunk, without
  framing `Content-Length` or chunked bodies;
- joins every response into memory, defeating the accepted 512 MiB/600 s bounded
  download iterator and the status-event stream;
- cannot provide `http.disconnect` or cancel a producer when a client leaves; and
- translates every parser/application/stream failure into one generic buffered
  500, including failures after a response has started.

Fixing only the header-marker bug would still leave lifecycle, loop affinity,
streaming, disconnect, concurrency, cleanup, and exposure unsound. A direct h11
rewrite would need to implement all of those plus request smuggling defenses,
keep-alive state, flow control, partial writes, trailers/upgrades policy, and
graceful shutdown. That is not the smallest complete correction.

## Exact composition shape

Introduce a closed bundle rather than returning a bare `FastAPI` instance:

```python
@dataclass(frozen=True, slots=True)
class InstalledServiceApplications:
    owner: ASGIApp
    edge: ASGIApp
    lifecycle: InstalledServiceLifecycle
```

The exact name is flexible; the ownership is not. After sole-core promotion is
approved, the factory must build the bundle from explicit installed dependencies
and fail before either server accepts traffic if owner auth/identity/action
composition is incomplete. The owner app is constructed with:

- `OwnerApiBoundaryConfig(access_mode="loopback", allowed_host=f"127.0.0.1:{admin_port}", allowed_origin=...)`;
- the exact `OwnerAuthPorts`, `OwnerProfileMutationPorts`, and `OwnerDownloadPorts`
  from one `build_owner_profile_mutation_runtime(...)` result; and
- that same result's accepted `reads` object, which currently supplies passkeys,
  profile detail/list, and enrollment and deliberately raises unavailable for the
  other fifteen sources.

Do not fabricate those fifteen sources and do not require all nineteen to become
available before mounting the owner app. The accepted route contract already maps
an unavailable source to 503. Conversely, do not describe the four accepted
readers as installed until the sole installed bundle actually passes the existing
household ID, UoW factory, clock, key bundle, action runtime, authentication
service, and canonical loopback WebAuthn relying-party settings into the builder.
Do not open a second owner UoW/auth/action graph beside the direct live-cloud core
just to make the routes appear installed.

The Edge application gets only Edge/health dependencies. Register service
protocol/probe routes independently on the intended app(s); do not mutate a shared
app after construction. At minimum the admin protocol remains on owner/loopback
for `ProductionRuntimeControl.verify_protocol()`. If an Edge probe is needed for
existing readiness, register the closed probe route explicitly on the Edge app,
not by sharing the owner app.

Bind both sockets before starting either ASGI server. A bind/composition/lifespan
failure closes both sockets and all already-opened resources without publishing
runtime status. Publish `service-runtime-status.json` only after the composition is
started, both ASGI lifespans have succeeded, and both server tasks report started.
If either server exits unexpectedly, clear readiness, stop its peer, and unwind
the whole bundle.

## Framing, streaming, cancellation, and bounds

The server configuration and application boundary jointly own the limits:

- use HTTP/1.1 h11 only; disable WebSocket support and proxy-header trust;
- pass already-bound owner and Edge sockets; never infer application identity from
  `Host`, forwarded headers, or a public route prefix;
- set a fixed h11 incomplete-event/header ceiling, bounded concurrency/backlog,
  short keep-alive/header progress timeouts, and a bounded graceful-shutdown
  timeout;
- retain the owner middleware's exact request-target/header validation, maximum
  1 MiB JSON body, maximum 1,024 request messages, and declared-length checks;
- give the Edge app an equally explicit request policy (health/probe GETs with no
  body is sufficient for the currently installed Edge surface); and
- stream each ASGI `http.response.body` message immediately with backpressure.
  Never calculate or replace `Content-Length` by buffering the response.

Uvicorn/h11 must deliver client loss as `http.disconnect` and cancel/finish the
response task. Existing application cleanup then remains authoritative:
`bounded_download_chunks()` enforces the exact artifact length, 512 MiB ceiling,
600 s non-renewable deadline, per-chunk authority revalidation, and iterator
`aclose()`; the status stream owns its source close and session lease release.
Transport tests must prove these finally blocks run on a real socket disconnect
and on runtime shutdown, not merely assert ASGI test-client behavior.

## Exact production files

Smallest complete implementation surface:

Sequence it in two checkpoints: (A) package the server and replace the transport
using two synthetic/health apps, preserving the current direct first-play owner;
(B) only after approval of daemon sole-core ownership, move the production
container lifecycle into the daemon, construct `OwnerApiApplication` from that
same runtime, and replace the CLI's disposable core with the bounded local control
seam. Checkpoint A is useful and complete as a transport correction, but must not
be called installed owner activation.

1. `apps/core/pyproject.toml` and `uv.lock`: add and lock Uvicorn as a direct
   runtime dependency (h11 implementation selected; no standard extras needed).
2. `apps/core/src/tuntun_core/deploy/runtime_control.py`: replace
   `_ASGIHTTPListener` and its four hand-written HTTP helpers with the persistent
   loop/server supervisor; build distinct listener/application pairs; make
   start/readiness/failure/stop ordering explicit.
3. `apps/core/src/tuntun_core/bootstrap/container.py`: replace
   `production_installed_phase1_application(...) -> FastAPI` with the closed
   installed application-bundle factory, or keep the old symbol only as a
   fail-closed compatibility shim while callers migrate. Do not broaden the bare
   health app.
4. Prefer a new focused
   `apps/core/src/tuntun_core/bootstrap/installed_service_applications.py` for
   installed access, lifecycle, household resolution, owner runtime construction,
   owner app construction, and the minimal Edge app. This avoids coupling the
   long-running service to the one-shot
   `installed_live_cloud_production.py` POC assembly or reaching into its private
   `_InstalledAccess` fields.
5. Reuse unchanged
   `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`,
   `bootstrap/owner_read_views.py`, `api/owner_app.py`, `api/middleware.py`,
   `api/downloads.py`, and `api/routes/status.py` unless a failing real-transport
   test demonstrates a contract defect.

## Exact tests and acceptance cases

Extend `tests/integration/deploy/test_runtime_live_repair.py` or add the more
focused `tests/integration/deploy/test_installed_asgi_transport.py` with real
loopback sockets and synthetic dependencies only:

1. owner route succeeds on admin loopback; the identical path is 404 on Edge;
   Edge route is absent or rejected on owner unless explicitly registered;
2. protocol verification remains live only on the intended admin socket, runtime
   status is not published before both servers are ready, and one-server failure
   tears down both;
3. application lifespan starts once before requests and shuts down once after
   connections drain; partial startup failure runs cleanup once in reverse order;
4. a JSON body split across arbitrary TCP packets is framed exactly; declared
   length mismatch, conflicting length/transfer encoding, oversized headers,
   oversized body, malformed chunking, and pipelined/smuggled surplus fail closed
   without invoking the owner handler;
5. two slow requests make progress concurrently on the persistent loop, and an
   event/lock created during startup is usable from request handlers;
6. a multi-chunk response reaches the client before the producer completes and is
   never accumulated into one server-side byte string;
7. closing a client during an SSE/status response releases the sole session lease
   and closes/cancels the source; a second connection can then reserve it;
8. closing a client during a download invokes the artifact iterator's `aclose()`;
   exact-length completion works, while overrun, underrun, deadline, and authority
   failure terminate the stream without a second response start; and
9. `stop()` refuses new connections, bounds graceful drain, cancels a deliberately
   stuck stream, awaits cleanup, closes sockets, and leaves no server/stream task.

Add `tests/integration/test_installed_owner_application_composition.py`:

- exact owner auth/read/mutation/download object identity comes from one owner
  runtime;
- the four accepted readers use the installed household/UoW/clock/keys while an
  unavailable reader returns 503 rather than an empty success;
- the boundary host/origin uses the actual configured admin port and remains exact
  loopback;
- the Edge application has no `owner_*` state and no `/api/v1` route; and
- lifecycle start/stop owns storage/container cleanup once under success,
  cancellation, and construction/start failure.

Preserve `tests/integration/api/test_owner_app_composition.py`,
`tests/integration/storage/test_owner_read_runtime.py`,
`tests/integration/storage/test_owner_profile_mutations.py`, and
`tests/integration/storage/test_owner_profile_results.py` as contract baselines.
Update the existing repository-composition assertion in
`tests/integration/deploy/test_deploy_review_998e505_regressions.py` and the bare
health-only assertion in `tests/integration/test_operational_runtime_composition.py`
to assert the new two-app closed bundle rather than one shared app.

## Binding requirements versus approval-worthy choices

Already binding/currently authorized internal corrections:

- exact loopback-only owner exposure and physically separate Edge application;
- one persistent loop, ASGI lifespan, bounded framing/concurrency/shutdown,
  streaming/backpressure, disconnect delivery, and cancellation-safe cleanup;
- direct declaration of the chosen ASGI server and fail-closed absence;
- preserve one exact owner runtime identity when the accepted four readers are
  installed, while keeping the other fifteen explicitly unavailable; and
- preserve current CLI first-play independence from the HTTP daemon.

These are implementation/security corrections within accepted contracts, not new
product policy. The transport supervisor and two closed health/application slots
can be implemented and tested with synthetic applications without changing the
current core owner. Dependency installation or lock resolution still needs the
normal explicit operational authorization because this audit forbids
network/install actions.

Genuinely major choices that should return to the user before implementation:

- exposing the owner API on LAN, adding TLS/home.arpa discovery, cookies, remote
  owner login, or relaxing the current exact loopback/WebAuthn boundary;
- merging owner and Edge routes into one app/server or trusting a reverse proxy to
  separate them;
- promoting the installed daemon to sole `ProductionContainer`/process-lease
  owner and replacing the current direct `talk` container with a bounded local
  control/client seam (recommended eventually, but only after first play); keeping
  two concurrent core owners is not an alternative;
- moving supervised first play behind the installed HTTP daemon or making it wait
  for owner UI/read/backup completion now;
- adding multi-process workers (the status lease registry and runtime resources
  currently assume one process/loop), HTTP/2, WebSockets, or an external proxy; or
- changing download size/deadline, owner-read DTO/policy, or the fifteen source
  availability decisions to make transport integration appear complete.

No such major choice is needed for the transport replacement in isolation or for
the first supervised home play. Activating the fully composed owner application
inside the long-running service does require the sole-core ownership decision.
