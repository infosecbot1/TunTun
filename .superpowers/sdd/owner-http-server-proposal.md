# Owner HTTP server dependency proposal — 2026-09-20

Status: proposal only; user approval required before dependency changes, downloads,
installation or implementation. No package, source, lockfile, listener or installed
environment has been changed. This is broader console work, not a prerequisite for
the accepted direct-CLI first supervised guest PTT path.

## Decision requested

Approve a project-scoped dependency exception for minimal `uvicorn==0.53.0`, with
`click==8.5.0` locked transitively and the existing `h11==0.16.0` retained, to replace
the custom owner HTTP transport. Permit downloading these two pure-Python wheels
and using them only in this isolated worktree's development/build environment to
implement and test the offline local-only owner HTTP adapter. No global installation,
robot access, deployed service change,
real listener tests, Keychain access, provider call or git publication is included.

The exact proposed public question is: “May I adopt pinned Uvicorn and its Click
dependency for the local-only owner console, including project-only installation
and offline implementation/tests? No deployed service, robot, VPN, or credentials
will be touched.”

## Why this needs a decision

The persistent process loop and strict ASGI lifespan are already accepted offline
(89 tests, final integrated review Approved). Repeating that repair will not
complete HTTP framing, concurrent requests, streaming or disconnect handling.
The legacy readiness listener is not an adequate transport for the protected
owner facade, SSE or encrypted downloads. A new server changes packaging and the
maintained transport dependency; it exceeds the current no-new-packages rule.

Three approaches were considered:

1. **Recommended: minimal Uvicorn/h11, one process and the existing asyncio loop.**
   Use a maintained ASGI HTTP implementation; retain application authentication,
   ownership and privacy policy. This adds two packages to the current lock.
2. **Continue the custom socket server.** No added package, but TunTun would own
   complete request framing, flow control, streaming, disconnect and concurrency
   behavior. That is a larger transport implementation and maintenance decision,
   not a small parser patch. It has not been approved or implemented.
3. **Defer the full console transport.** Keep the readiness-only service and focus
   on the existing guest PTT commissioning path when the user grants real-system
   authority. This can enable an earlier first playtest but does not finish Phase 1.

## Verified package facts, not a compatibility claim

The publisher lists Uvicorn 0.53.0 released September 14, 2026. Its exact tag declares
Python >=3.10 and BSD-3-Clause, with minimal dependencies Click >=7 and h11 >=0.8
(typing-extensions only for Python <3.11). TunTun pins Python 3.12; its current lock
contains h11 0.16.0 but no Uvicorn or Click. Click 8.5.0 is a published pure-Python
wheel, requires Python >=3.10 and is BSD-3-Clause. Metadata compatibility does not
prove application compatibility. Lock resolution and retained regression tests
must prove that after approval; unexpected dependency/version changes stop work.

Sources inspected without downloading packages:

- [Uvicorn exact-tag metadata](https://github.com/Kludex/uvicorn/blob/0.53.0/pyproject.toml)
- [Uvicorn release history](https://uvicorn.dev/release-notes/)
- [Minimal versus optional installation](https://uvicorn.dev/installation/)
- [Click publisher metadata](https://pypi.org/project/click/8.5.0/)

## Proposed integration boundaries

- Keep one process, one owned asyncio loop, one ASGI lifespan and one set of the
  existing production container/auth/storage authorities. Do not create a second
  application lifetime. The server adapter must preserve actual request drainage,
  startup rollback, health withdrawal and terminal resource joining.
- Use explicit HTTP/1.1 h11 and ASGI3 configuration. No optional `standard` extras,
  uvloop, httptools, zttp, HTTP/2, reloader, worker processes, or environment-derived
  server configuration. The package's wider capabilities are not scope expansion.
- Keep owner HTTP on its accepted numeric loopback endpoint only; no wildcard,
  public or LAN listener. Disable proxy-header interpretation and access logging.
  Preserve direct peer/server/host/scheme/raw-path facts for existing middleware.
- Uvicorn does not become the Edge server: disable its WebSocket support. Keep
  Reachy WSS/mTLS owned solely by the existing `ProductionReachyLifecycle` and
  `ReachyWssServer`. Remove the legacy Edge HTTP bind only in the real WSS transfer
  integration, never start both owners on port 7443.
- Keep the owner facade intact; do not unwrap its security middleware to attach
  service-health routes. Define a closed top-level routing boundary in the later
  implementation plan. Preserve all fixed paths and authentication boundaries.
- Separate application and server lifespan ownership explicitly. If the existing
  owner continues to drive lifespan, disable Uvicorn's lifespan driver; its
  transport dispatch must still share copied lifespan state and the existing
  request/health ownership gates. This requires an async adapter: the current
  blocking `OwnedServiceApplication.call` must never run on its own event loop.
- Retain the existing 1 MiB owner request-body bound and endpoint-specific download
  bounds; do not apply the request cap to streamed responses. Exact resource and
  timeout limits must be specified and tested in the implementation plan before
  code changes. SSE cannot monopolize other requests or be buffered to completion.

Uvicorn documents explicit h11/ASGI/lifespan/proxy configuration, backpressure and
incremental HTTP response behavior. Those features support the recommendation;
they do not prove TunTun's integration or all required timeout semantics.
[Settings](https://uvicorn.dev/settings/),
[server behavior](https://uvicorn.dev/server-behavior/),
[lifespan](https://uvicorn.dev/concepts/lifespan/).

## Work authorized only after approval

1. Capture the current dirty-file baseline; preserve all accepted uncommitted work.
2. Resolve and inspect the exact scoped dependency/lock delta without broad upgrades;
   download only the approved pure-Python packages into the project environment.
3. Write a concrete transport spec/plan with explicit state, startup, request,
   streaming, shutdown and partial-acquisition ownership. Connect the adapter to
   the existing service entrypoint, not an uncalled optional helper. Test the real
   owner facade with synthetic authorities. Full installed household-authority
   assembly and the actual WSS ownership transfer remain a later concrete plan;
   this package approval does not supply missing installed resources or authority.
4. Implement test-first and verify with in-process ASGI/protocol transports and
   private synthetic storage. Cover incremental body/response delivery, disconnect,
   bounds, concurrent SSE, partial startup, app failure, current auth and cleanup.
   No live service, socket-listener or application subprocess test is authorized.
5. Run scoped regressions, packaging/static checks and independent reviews, then
   report precisely what is integrated. Actual installed/robot acceptance remains
   separately permission-gated; the fourteen unavailable read sources do not become
   truthful merely because a server is present.

Approval of the package proposal does not decide consent/audit visibility, child
retention, public recovery or CLI/browser authority handoff. Passing an existing
production authority into a constructor is ordinary integration, not a separate
major decision; missing authoritative facts and privacy semantics remain distinct.
