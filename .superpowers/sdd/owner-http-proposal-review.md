# Owner HTTP package proposal review — 2026-09-20

Verdict: architecturally compatible; clarify the approval wording before presenting it.
This reviews the dependency proposal only, not implementation or package compatibility.

The proposal correctly treats the installed loop/lifespan prerequisite as accepted.
Its single-loop/single-lifespan requirement, async dispatch adapter, copied lifespan
state and retained admission/health/drain gates fit `OwnedServiceApplication`.
The current `call()` is synchronous and rejects loop reentry, so the explicit async
adapter requirement is necessary. Preserving the owner facade and introducing a
closed service-route boundary fits `OwnerApiApplication`, which exposes ASGI dispatch
but no public route-registration API. Keeping Uvicorn WebSockets disabled and leaving
7443 exclusively to the existing WSS lifecycle during a later transfer respects the
accepted Edge architecture. No additional authority or dependency expansion is
required by those choices.

## Actionable wording correction

The quoted public question authorizes adding packages and offline tests, while
“Work authorized only after approval” also includes implementing the transport in
the production call path and using “real owner composition.” Make the intended
offline source implementation explicit in the question, or limit that section to
dependency evaluation until it is separately authorized. Suggested question:

“May I add pinned Uvicorn 0.53.0 and Click 8.5.0 to the project, implement the local
owner HTTP transport adapter, and verify it offline in this isolated worktree?
The owner console stays local-only; no deployed service, robot connection or VPN
will be changed.”

Also distinguish testing the actual protected owner facade with synthetic authorities
from completing the full installed household/container/WSS assembly. The former is
appropriate transport verification. The latter still needs the concrete fixed-resource
and ownership-transfer plan identified in the supporting audit; this package approval
alone should not be presented as deciding that integration or its unresolved policies.

## Implementation-plan requirements already correctly deferred

The later plan must account for actual Uvicorn request/connection tasks in shutdown,
server startup failure and health withdrawal, preserve emission gating during streams,
and specify exact request/header/concurrency/time limits. Existing request ownership
cannot be assumed to include tasks created directly by the server. The proposal
already calls for this adapter and its tests, so this is not a new design finding.

Evidence inspected: the proposal, the accepted final section of
`installed-loop-checkpoint.md`, `owner-transport-next-audit.md` with its historical
no-loop finding superseded, and current signatures/control flow in
`deploy/service_application.py`, `deploy/runtime_control.py`, and `api/owner_app.py`.
Publisher facts were accepted as the root's verified inputs. No tests, package
downloads, web access, source changes, git mutation or real-system actions were run.

## Resolution

Re-read the revised decision/public question and step 3 only. Both wording concerns
are resolved: project-only installation and offline adapter implementation/testing
are explicit, and actual owner-facade tests use synthetic authorities while installed
household assembly and WSS ownership transfer remain a later concrete plan.
Final verdict: Approved for presentation as a proposal; no remaining findings.
This review is not user approval to add dependencies or implement the adapter.
