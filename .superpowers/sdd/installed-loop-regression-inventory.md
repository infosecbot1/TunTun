# Installed loop regression inventory

Read-only source audit for the bounded persistent-loop/ASGI-lifespan repair. No tests were run. This inventory does not authorize real sockets/listeners, subprocess services or browsers, installed state, Keychain, providers, Reachy/robot, SSH, or VPN access.

## Safe existing pytest nodes

Run these as exact node IDs, not as whole files:

| Pytest node ID | Existing coverage | Safety basis | Compatibility value |
|---|---|---|---|
| `tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_bootstrap_container_exports_installed_phase1_application_factory` | The repository bootstrap module continues to export a callable `production_installed_phase1_application`. | Import/assert only; no fixtures, network, installed state, subprocess, or Keychain. | The loop repair must not orphan or rename the repository-owned installed application factory without updating its retained public composition seam. |
| `tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_installed_phase1_runtime_uses_repository_factory` | `InstalledPhase1Runtime.application()` resolves the repository factory and forwards the exact `ReleaseLayout`, settings object, and `ServiceRuntimeStatus`; the returned application is the factory result. | Monkeypatched in-memory factory plus `tmp_path`; no runtime start, socket, database, provider, hardware, or secret access. | Application construction may move onto the owned event-loop thread, but the adapter must still use this factory and preserve argument identity. |
| `tests/integration/test_operational_runtime_composition.py::test_production_container_composes_operational_views_without_widening_health_ready` | The installed Phase 1 factory still exposes `/health/ready` and does not accidentally expose operational usage, audit, or runtime views. The earlier assertions also exercise a synthetic `ProductionContainer` backed by private temporary SQLCipher data and fake dependencies. | The `production_container` fixture uses `tmp_path`, a synthetic SQLCipher UoW, static/fake identities, fake Reachy safety, and copied private provider defaults; it does not start the container or a listener and does not read Keychain/provider/installed data. | The limited loop repair must retain the current health-only application boundary and must not be reported as owner/Edge composition. |

No whole test file is recommended: each containing file has unrelated tests, and the deploy runtime files contain explicitly excluded live-socket/subprocess cases.

## Relevant nodes that are **not safe** under this run boundary

| Pytest node ID | Why excluded |
|---|---|
| `tests/integration/deploy/test_deploy_review_998e505_regressions.py::test_service_runtime_mounts_repository_phase1_composition_not_closed_workflow` | It injects `_ClosedSocket`, so it does not bind a real listener, but `ProductionServiceRuntime.start()` still calls `_storage_ready()`. Because this test passes neither `database_key` nor `audit_key` and does not patch the probe, `ProductionRuntimeControl.verify_audit_compatibility()` reaches `MacOSKeychainSecretProvider` (audit key first). It is therefore not Keychain-safe despite the fake sockets. It would otherwise cover supervisor construction, two `_ASGIHTTPListener` threads, application selection, status propagation, and stop. |
| `tests/integration/deploy/test_runtime_live_repair.py::test_protocol_verification_rejects_fabricated_status_without_live_endpoint` | Calls `ProductionRuntimeControl.verify_protocol()`, which performs an actual loopback HTTP connection attempt through `urllib.request`. No listener is created, but actual socket/network I/O is still part of the test. |
| `tests/integration/deploy/test_runtime_live_repair.py::test_production_service_runtime_serves_live_protocol_and_fails_after_stop` | Selects free TCP ports, binds two real loopback listeners, sends real HTTP requests, and exercises the live status/control path. It does use private temporary SQLCipher data and explicit synthetic keys, but violates the no-real-listener rule. |
| `tests/integration/deploy/test_runtime_live_repair.py::test_production_service_runtime_child_process_owns_live_protocol` | Starts a `multiprocessing.Process`, binds real listeners, and sends real HTTP requests. |

The remaining `test_runtime_live_repair.py` node is a budget/privacy database test, not coverage of `ProductionServiceRuntime`, `InstalledPhase1Runtime`, `_ASGIHTTPListener`, or the service health routes.

## Existing coverage gaps

Under the stated offline boundary, there is currently **no safe existing pytest node** that executes `ProductionServiceRuntime.start()/stop()`, `_ASGIHTTPListener._handle()`, `_invoke_asgi()`, `/health/protocol`, or `/health/probes/{probe_name}`. There is also no existing test of ASGI lifespan in this path because the implementation never emits lifespan events and calls `asyncio.run()` once per accepted request.

The safe nodes above prove only the factory seam and the installed application's current route boundary. They do not prove:

- one stable event-loop identity across requests or across both legacy listeners;
- one lifespan startup/shutdown for the shared application;
- request admission ordering relative to lifespan startup and status publication;
- request cancellation/drain before lifespan shutdown;
- startup rollback, unexpected lifespan death, repeated/concurrent stop, or loop/thread termination;
- service protocol/probe response bodies, codes, and headers without a live socket; or
- absence of leaked request/lifespan tasks.

A future regression should therefore patch storage and device probes at their existing boundaries, use only fake listener/connection objects, and drive the default `ProductionServiceRuntime` path rather than merely unit-testing a new helper.

## Compatibility contract for a persistent shared loop and one lifespan

The repair must preserve these observable contracts from `runtime_control.py` and `bootstrap/container.py` while changing ownership:

1. **Repository composition seam.** `InstalledPhase1Runtime.application()` continues to resolve `production_installed_phase1_application` and forwards the exact layout, settings, and already-built status. Constructing/invoking it on the owned loop is compatible; replacing it with a closed test workflow or bypass factory is not.

2. **One shared application, one loop, one lifespan.** The current supervisor passes the same application object to both legacy listener objects. All HTTP application calls from both listener threads must be submitted to one process-owned asyncio loop. Its ASGI lifespan startup runs exactly once before either listener admits requests and before `service-runtime-status.json` is published. Lifespan shutdown runs exactly once after admission closes and every accepted/queued application request has reached terminal cleanup. It must not run once per listener or once per connection.

3. **Synchronous supervisor semantics.** `ProductionServiceRuntime.start()` remains a synchronous boundary that returns the same `ServiceRuntimeStatus` shape only after successful startup. It continues to validate the selected loopback/RFC1918 address, derive the two listener inventory lines, compute the five required probes, register service routes, start both listener owners, and publish the private status file. `stop()` remains safe after partial startup and harmless when no listener is owned; `run_forever()` retains signal-driven stop/handler restoration.

4. **Start/stop failure ordering.** A lifespan startup failure, early lifespan return, application-loop failure, or listener-start failure must prevent status publication and close admission. Cleanup must retain and drain actual request tasks, stop/close all acquired fake or real transport resources, issue at most one valid lifespan shutdown when startup succeeded, join the loop/listener threads terminally, and preserve the primary failure while observing secondary cleanup failures. A later unexpected lifespan failure must make the service fail closed rather than continue serving static healthy status.

5. **Installed readiness route.** The current repository factory keeps docs, ReDoc, and OpenAPI disabled and registers `GET /health/ready` as `health.ready`. Every response has `Cache-Control: no-store`. It returns `200 {"status":"ok"}` only when `status.probes` is a mapping and every value is exactly `True`; otherwise it returns `503 {"status":"unavailable"}`. The loop repair must not add owner, usage, audit, or runtime-view routes to this limited application.

6. **Protocol route.** `GET /health/protocol` remains `health.protocol`, always `no-store`, and returns the current status snapshot: `pid`, `protocol_version`, listener list, exact admin and edge host/port objects, probe mapping, and `reachy_available`. `ProductionRuntimeControl.verify_protocol()` depends on HTTP 200 plus exact agreement of PID, protocol version, and ordered listener inventory with the private status file.

7. **Probe route.** `GET /health/probes/{probe_name}` remains `health.probe` and `no-store`. Unknown probes return HTTP 404 with `{"ok":false,"probe":...}`. Required boolean probes return HTTP 200 only when ready and 503 otherwise. `listener` continues to use the readiness report and include its bounded failure list. `reachy` continues to return `available` (`true`, `false`, or `null`) and is HTTP 200 only for exact `True`; otherwise it is 503. `ProductionRuntimeControl.probe_service()` relies on those codes and payloads.

8. **Loop-affine work stays owned.** The application factory/lifespan may create locks, tasks, SQL async resources, and registries that belong to the persistent loop. Request dispatch, request finalizers, lifespan shutdown, async-generator cleanup, and loop closure must all occur on that same owner. Cross-thread submission must reject new work atomically once shutdown begins and must not close the loop while accepted work remains live.

9. **Scope limit remains explicit.** This repair only supplies loop/lifespan ownership to the existing readiness/control application and legacy listeners. The current parser, buffered responses, serial per-listener accept path, and shared readiness app remain unsuitable proof for sensitive owner routes, streaming/SSE/downloads, or the real Reachy WSS Edge service. Passing this slice must not be described as installed owner/Edge transport completion.

## Minimal later offline regression shape

The smallest meaningful new regression should use one synthetic lifespan-aware ASGI app and a fake socket factory with two controllable listener sockets/connections; patch `_storage_ready()` and `_reachy_available()` to deterministic values; start the actual `ProductionServiceRuntime`; inject one request through each listener; and assert startup/request/request/shutdown all observe the same loop, lifespan counts are exactly one/one, routes remain present, status publication follows startup, and stop leaves no live owner/request task or thread. Separate cases should cover lifespan-start failure, a queued request racing stop, unexpected lifespan termination, and repeated stop. No real port, Keychain, installed path, provider, hardware, or subprocess is necessary.
