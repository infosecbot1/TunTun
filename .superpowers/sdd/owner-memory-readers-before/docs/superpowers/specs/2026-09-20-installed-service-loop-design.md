# Installed service loop and lifespan repair

## Decision and scope

Repair the existing readiness-only installed service in place. `ProductionServiceRuntime`
currently opens two listeners which invoke one FastAPI app with a fresh `asyncio.run`
per request and never run its ASGI lifespan. That prevents loop-affine startup resources
and background workers from having a coherent service lifetime. The repository's existing
isolation and user-authorized small internal design changes cover this repair.

The service will own one background thread and persistent asyncio loop, one strict ASGI
lifespan, and tracked HTTP request tasks. All application execution belongs to that loop.
The existing FastAPI factory signature, readiness/protocol routes, response formats and
listener inventory stay unchanged. No new owner routes or installed resource assembly.
Standalone Reachy WSS ownership remains unchanged; this is not full owner transport delivery.

The thread-acquisition check targets the retained CPython3.12 runtime. Its public thread
enumeration includes registered bootstrap-pending threads; production checks that
registry snapshot before persistent identity. Absence of identity alone is never proof
of failed acquisition. Ambiguous registered startup stays owned until actual termination.

## Global constraints

- Python 3.12 and existing dependencies only; no installs or downloads.
- One persistent event loop and one ASGI lifespan per installed service application.
- Startup completes before listener acquisition or service-status publication.
- Every admitted HTTP request and lifespan phase executes on that same event loop.
- Closed admission or failed/terminated lifespan rejects HTTP dispatch; no healthy response can be served after known application failure.
- Stop closes admission and sockets, cancels and drains actual owned request tasks, completes lifespan shutdown, finalizes the event loop, and joins owned threads before releasing ownership.
- Cooperative cleanup has no fabricated timeout-success condition; retain ownership and wait if application cleanup does not terminate.
- Preserve the original startup/run failure while attempting every acquired resource's cleanup. Release references only after terminal cleanup.
- Preserve the existing readiness-only factory, routes, status DTO and listener configuration. Do not mount owner routes or change Edge/WSS ownership.
- Tests use in-process loops/threads, fake sockets, fake storage/Reachy boundaries, and private temporary data only. No real listeners, service/browser subprocesses, hardware, SSH, VPN, installed data, Keychain, cloud calls, or credentials.
- No commits, staging, branch changes, installs, or unrelated edits; preserve all 191 pre-existing dirty paths.

## Internal API

New `deploy/service_application.py` exports `OwnedServiceApplication(app)` with synchronous
`start()`, generic `call(factory)`, `close_admission()`, and `stop()` methods; read-only
`healthy` and `closed` properties; and loop-only `scope_state()` returning a shallow
lifespan-state copy. `call` accepts a no-argument coroutine factory, never a coroutine
constructed on the caller thread. It returns the coroutine's result or propagates its
failure after its actual task has finalized. Start is single-use; stop is idempotent
and concurrent stops share cleanup. Synchronous blocking APIs reject invocation from
the owned loop thread. Calls rejected before admission never invoke the factory.

Admission and enqueueing share one synchronization boundary. The loop rechecks admission
and actual lifespan-task liveness before invoking factories. Queued submissions are
accounted for before drain can finish. Request tasks catch BaseException at their owned
boundary so SystemExit/KeyboardInterrupt cannot escape and strand the loop or callers.
Cancellation of a cross-thread Future alone never counts as task drainage.

Lifespan startup/shutdown uses ASGI 3.0 / lifespan 2.0 messages and a shared state dict.
Expected completion messages and actual task liveness/termination are both supervised.
Startup failed, early return, wrong/duplicate messages, exceptions or cancellation fail
closed. Unexpected exit after startup closes admission immediately. Shutdown succeeds
only after shutdown-complete and actual lifespan task termination. Errors do not leak
arbitrary app messages into HTTP responses. Final thread cleanup settles outstanding
waiters, cancels/drains residual tasks, finalizes async generators/default executor and
closes the loop. Detached arbitrary app child tasks are not promoted as a supported
resource-ownership model; richer composition must explicitly own its workers.

## Runtime and transport ownership

Runtime stores the application owner before starting it and stores each listener before
binding/starting it. Listener acquisition moves into `start()`; bind/timeout/thread-start
failures close acquired resources. `_bind_listener` closes an acquired socket on failure.
Listeners have nonjoining `request_stop()` plus joining `stop()`, and terminal `closed`.
Accepted sockets are registered under a lock shared with stop; a socket accepted while
stopping closes without dispatch. Shutdown unblocks accepted reads/sends. No thread join
timeout is treated as completion.

Runtime teardown first closes application admission, requests all listeners to stop,
drains/stops the application, then joins every listener. Cleanup failure does not skip
later cleanup. Primary errors retain precedence; secondary cleanup errors remain attached
as diagnostic notes or equivalent. Duplicate runtime start fails without destroying the
currently running service. `run_forever` watches application health as well as signals,
and protects signal-handler installation with cleanup. Unexpected app death causes
service exit through teardown; TCP admission may precede propagation but HTTP dispatch
always fails closed. No new persisted readiness/status format is introduced.

Successful request settlement rechecks failure state. HTTP emission performs another
current health check after response serialization, immediately before socket send. That
check is the emission authorization point; an already-authorized write cannot be
retroactively retracted if failure occurs afterward. No application lock is held across
socket I/O, so shutdown can still close a blocked connection. Tests cover failure during
admitted work, failure between completion and emission, and stopping a blocked send.

`_invoke_asgi` receives an optional state mapping and places a shallow copy in HTTP scope.
Production callers obtain that copy inside the owned loop. Current direct unit callers
remain compatible. Existing custom HTTP framing/streaming limitations are deliberately
unchanged: this server is not promoted as owner API or streaming transport.

## Verification

Use synchronization events rather than scheduling sleeps to prove lifecycle order,
same-loop identity, once-only startup/shutdown, failure cleanup, queued-call closure,
actual cancellation-finalizer drainage, concurrent stop and reentrancy rejection.
Production integration tests call the real supervisor and fake-socket request bridge,
not a parallel sample runner. Exercise partial bind/thread-start/status-write failures,
both configured listeners, lifespan state propagation, and health/protocol compatibility.
Read-only preflight details: `.superpowers/sdd/installed-loop-design-preflight.md`.
