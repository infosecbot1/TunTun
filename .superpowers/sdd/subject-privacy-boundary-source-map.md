# Subject privacy API, contract, and frontend source map

Source-only readiness audit, 2026-09-21. No implementation, tests, generators, dependency installation, listener, network request, deployment, or Git mutation was performed. This report does not decide credential authority; that reconciliation belongs to the companion auth/consent audit.

## Normative boundary

Read `docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:136` (section 4.4) and `docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:70` and `:1004` (global closed contracts and U10).

- Separate local subject entry point, with no owner bearer session, owner navigation, or authority upgrade. An adult acts only for their own profile; the current primary guardian acts only within the current child relation/generation.
- A prepared grant/refusal names one subject, one purpose/disclosure/decision, one immutable summary/commitment, current generations, and expiry. Revocation does not require an owner invitation.
- Five-minute idle and ten-minute absolute session expiry; no browser persistence and `Cache-Control: no-store`. Decision, expiry, cancel, subject/guardian change, policy/disclosure change, and Privacy Shield end the session.
- The closed self-service operation list has six entries; the closed guardian list has twelve. This does not authorize placeholder implementations of the later-phase operations. A consent-only slice must deny unavailable operations and must not claim U10 complete.
- U10 assumes U01–U07/U09 scaffolding and canonical subject/guardian/passkey services. Those assumptions are not evidence that the corresponding files or authority seams already exist.

## Current application boundary

| Source | Current behavior | Subject implication |
| --- | --- | --- |
| `apps/core/src/tuntun_core/api/owner_app.py:25`, `OwnerAppDependencies` | Exact owner dependency types, loopback composition only | Not a subject dependency container. |
| `owner_app.py:59`, `OwnerApiApplication` | Unconditionally registers owner auth/read/profile/search/status/download routes; optionally admin static routes | Do not add subject routes to this constructor as the isolated surface. A separate ASGI facade/dependency set is needed. |
| `apps/core/src/tuntun_core/api/middleware.py:117`, `OwnerApiBoundaryConfig` | Exact configured host/origin; loopback or LAN modes | Transport mechanics have reusable value, but the subject configuration must be explicitly constrained to already-authorized local transport. No new host, port, origin, RP ID, or listener follows from reuse. |
| `middleware.py:160`, `OwnerApiSecurityMiddleware` | Direct-peer/host/scheme/origin checks, proxy rejection, canonical request checks, bounded bodies, response hardening | This middleware does not authenticate an owner. It can inform or back a separate restricted subject facade, after review of owner-specific configuration/cache branches; it cannot supply subject authorization. |
| `apps/core/src/tuntun_core/api/owner_auth.py:338`, `owner_context`; `revalidate_owner_request_context` | Requires owner auth ports, `Tuntun` authorization, DPoP, and exact `AdminSessionPrincipal` | Not reusable as subject session authority. No subject request may resolve through this dependency or accept owner tokens as subject authority. |
| `apps/core/src/tuntun_core/api/app.py:20`, `SimulatedGuestFastAPI` | Guest-specific peer/body/no-store wrapper | Neither a subject origin policy nor a subject authentication boundary; do not use Guest auth/session behavior. |
| `apps/core/src/tuntun_core/api/static.py:178`, `register_owner_static_routes` | Root plus catch-all SPA fallback; only `api`, `healthz`, `readyz` roots reserved | A subject URL on the owner static app would currently fall back to owner HTML. A separate subject bundle/route registration is necessary when deployment is later authorized. |

`OwnerApiSecurityMiddleware` forces no-store for `/api/v1` responses. Its other-path branch permits immutable hashed static assets, and `AdminStaticBundle` likewise marks hashed assets immutable. A subject no-store requirement must be checked independently instead of assuming the complete owner static policy is suitable. Response-header hardening strips CORS grants and rejects loopback Set-Cookie; these are useful existing invariants.

A separate subject ASGI factory can be source-authored and exercised later in process without opening a listener. It should expose only the selected subject routes, have its own request context and state/ports, and remain unmounted from production composition until existing authority questions are settled. Merely creating the factory does not choose deployment origin or passkey RP authority.

## DTO and generator readiness

`apps/core/src/tuntun_core/api/route_contract.py` defines only `OWNER_API_V1_ROUTES`, `OwnerApiRoute`, and `/api/v1` owner prefix handling. Its model permits any syntactically matching `/api/v1/...` path; that syntactic flexibility is not a separate surface manifest.

`apps/core/src/tuntun_core/api/owner_dto_registry.py` is owner-only: registry membership must subclass `OwnerApiModel`; the registry binds `OWNER_API_V1_ROUTES`, owner mutation envelopes, and owner download/event sentinels. There is no subject route registry, DTO registry, route implementation, projector directory, or subject generated OpenAPI/TypeScript artifact in the inspected tree.

`scripts/generate_openapi.py` currently has these fixed owner assumptions:

- `OUTPUT_PATH` is `packages/contracts/openapi/admin-v1.yaml` (line 37).
- `_SECURITY_REQUIREMENT` is owner `TuntunAuthorization` plus `TuntunDPoP`; only owner login routes are unauthenticated (lines 38–47).
- `_path_parameter_schemas` derives parameters from owner DTOs and lacks `ceremony_id` (line 109).
- `_operation_id` prefixes every operation with `owner_` (line 140).
- `_operation` rejects request union targets, although it supports response unions; it adds owner Idempotency-Key and 428 step-up responses (line 206).
- `_paths` iterates only `OWNER_API_ROUTE_BINDINGS` (line 274).
- `render` includes *all* registered foundation contracts plus owner concrete DTOs and owner security schemes (line 286). Reusing that whole schema inventory would defeat a minimal subject contract.
- `main` delegates to `run_generator`; the shared CLI accepts check/write modes, not a surface selector. `scripts/generate_openapi_client.sh` accepts zero arguments and runs only the admin generation script.

Required seams are a subject prefix/closed route inventory, subject DTO bindings, explicit subject-only schema roots, subject auth/error/session contracts, path parameter bindings, and a separate output target. For the normative persona routes, request union support also needs an explicit implementation. A consent-only slice need not implement persona routes, but must not suggest that those routes already work.

Generic pieces suitable for reuse after isolation review:

- `packages/contracts/src/tuntun_contracts/base.py:85`, `ContractModel`: strict/frozen/extra-forbid base, canonicalization, safe integer/Unicode rules. `OwnerApiModel` is currently only a named subclass, but subject wire models should have a neutral/subject base rather than inherit the owner registry identity.
- `scripts/contract_generator_common.py:148`, `build_model_schemas`, and `:532`, `run_generator`: schema construction and checked deterministic output mechanisms take supplied models/output/renderer. These can serve a separate subject generator without broadening the owner schema.
- `api/auth_dtos.py` base64 bounds and `PasskeyAssertionApi` / `PasskeyRegistrationApi` / `PasskeyOptionsView`: their wire mechanics are useful; their module/base/registry are owner-coupled. Any reuse must not include owner login/session or credential capability semantics.
- Sanitized JSON error-envelope and validation-handler patterns are generic. Owner-specific status codes/messages, `OwnerRequestContext`, `LoopbackProofVerification` (exact `AdminSessionPrincipal`), `BoundMutationRequest`, and `LoopbackOrLanSessionView` are not a subject authority contract.

Existing consent DTOs in `api/profile_consent_dtos.py` are owner presentation/mutation contracts. `ConsentGrantRequest` and `ConsentRevokeRequest` carry the owner bound mutation envelope. An owner consent listing or its browser validator cannot substitute for a subject projector that derives its subject from authenticated authority.

## Frontend isolation and reusable mechanics

`apps/admin/src/main.tsx` renders `AdminRoot`; `admin-root.tsx` creates `createAdminApiClient`, presents owner passkey sign-in, and renders the complete owner `App`. There is no subject frontend entry point.

| Existing frontend code | Reuse classification |
| --- | --- |
| `src/api/client.ts`, `TuntunClient` | Owner-bound: generated admin route types, explicit owner read/mutation/protocol allowlists, owner session token/DPoP or LAN cookies/CSRF, and owner step-up behavior. Do not import into subject runtime. |
| `src/api/owner-console-client.ts`, `createAdminApiClient` | Owner-bound: login endpoints, owner schema validators, owner views, authority leases, status stream, and owner session lifecycle. Its memory-only state is an implementation pattern, not a subject session implementation. |
| `src/api/client.ts`, `classifyOwnerBaseOrigin` | Owner-bound policy: falls back from loopback to approved LAN HTTPS. A subject app must not inherit this fallback or select a new origin. |
| `src/api/client.ts`, private `requireLoopbackOrigin` | Useful exact-origin algorithm: canonical `http://127.0.0.1:<explicit port>` with no URL credentials. It is private to owner code and does not decide subject deployment authority. |
| `src/api/bounded-json.ts`, `parseCanonicalJson` / `readBoundedJson` / `BoundedJsonError` | Dependency-free parsing/bounds mechanics; best neutral extraction candidate. No owner DTO import in this file. Avoid direct subject-to-admin source imports; extract the minimal primitive to neutral source or implement the small subject-specific subset. |
| `src/api/passkeys.ts` | Browser base64/WebAuthn codecs and non-extractable proof-key mechanics are generic patterns. Current type imports are generated admin contracts, and proof format is existing owner protocol. Do not equate this with authorized subject login/DPoP semantics. |
| `src/api/client.ts`, `TuntunClientProtocolError` / `TuntunHttpError` | Simple generic error shapes trapped in a large owner module. Extract or independently define subject errors instead of importing the owner client for a class. |
| `src/api/consent-contract.ts`, `requireConsentListView` | Owner generated DTO, caller-supplied profile ID, and owner error import; useful strict-validation pattern but not a subject-safe contract. |

A minimal isolated browser source tree can use React/ReactDOM, browser WebAuthn, fetch, AbortController, and in-memory state only. It does not need React Router, React Query, a new state library, IndexedDB, local/session storage, a service worker, or a copied owner UI. Fetch should enforce the approved exact subject route allowlist, credentials omission, no-store, redirect errors, no-referrer, bounded response parsing, and terminal session clearing. Session revision/abort handling must prevent late responses repopulating terminated state; server clocks and authority checks remain authoritative.

## Workspace and offline toolchain inventory

- Root `package.json` pins `pnpm@10.15.0` and already declares React/ReactDOM 19.1.1, TypeScript 5.9.2, Vite 7.1.3, Vitest 3.2.4, jsdom 26.1.0, React types, Testing Library, and Playwright.
- `pnpm-workspace.yaml` already includes `apps/*` and `packages/*`; a new subject package would be discovered without changing that glob.
- `pnpm-lock.yaml` currently has only the root and `apps/admin` importers. No subject importer or design-system package exists. U10's instruction to add `@tuntun/design-system` assumes earlier work that is absent here.
- Admin dependencies add React Router, React Query, and react-intl; root does not declare them. Admin dev dependencies add React Vite plugin, ESLint packages, and openapi-typescript 7.9.1.
- `apps/admin/vite.config.ts`, tsconfig includes, ESLint globs, and Playwright configuration are admin/test-tree specific. Playwright explicitly excludes subject tests. These configs are not drop-in subject validation configs.
- Current root/admin `node_modules` package entries are symlinks to the installed store in `.worktrees/guest-cloud-consent-production-gap`. Both root and admin `.bin` directories are absent. Do not assume normal pnpm scripts work in this checkout.

Read-only file inventory confirmed these existing entrypoints resolve to present files:

```text
node_modules/typescript/bin/tsc
node_modules/vite/bin/vite.js
node_modules/vitest/vitest.mjs
apps/admin/node_modules/eslint/bin/eslint.js
apps/admin/node_modules/openapi-typescript/bin/cli.js
apps/admin/node_modules/@playwright/test/cli.js
```

Root React, ReactDOM, React types and admin Vite-plugin/ESLint/Testing-Library package manifests also resolve. `/opt/homebrew/bin/node` and `/opt/homebrew/bin/pnpm` are on PATH. No CLI was executed and no application validation is claimed; transitive/native runtime readiness remains unverified.

Once separately authorized, direct existing Node CLI entrypoints can support offline typechecking, linting, contract generation, Vitest, and a production Vite build without install or listener creation. A dedicated subject config can resolve root React/TS/Vite/Vitest; Vite can compile the small TSX app without adding a React plugin. ESLint/OpenAPI tools can be invoked from their already-installed admin tool paths without importing owner runtime code. Browser end-to-end execution is a separate concern: the existing Playwright default starts a server, so it is outside the present no-listener audit.

Source authoring, adding a workspace dependency/importer, modifying lockfile metadata, generating artifacts, and executing a build are distinct actions. Source can be authored now without installation, but this inventory does not authorize any of those later actions or assert that an uncreated package has passed a build. Adding the missing design-system dependency is not necessary for a narrowly scoped source proposal and is not justified by the current installed inventory.

## Feasible scope after authority reconciliation

1. A separate, unmounted subject ASGI app with closed injected ports, local transport enforcement, owner-token rejection, sanitized errors, and unconditional API no-store.
2. A subject-only DTO/route registry and deterministic OpenAPI artifact, plus generated TypeScript whose reachable schema set contains only the selected consent/session/ceremony contracts.
3. An isolated `apps/subject-privacy` source tree with its own main/client/session/consent views, memory-only state, no owner imports/navigation, and no new runtime library requirement.
4. Later offline checks of route/type parity, cross-surface imports and route absence, session destruction/stale response handling, generated artifact consistency, and build output. These checks must be run under separately authorized execution scope; this audit ran none.

Not included: credential/RP authority decisions, new listeners or origin selection, production composition, passkey authority reuse assumptions, full U10 completion, or later-phase guardian/persona/memory operations. The principal blockers are missing subject boundary/contracts/scaffold and the authority reconciliation identified by the companion audit, not lack of a JavaScript framework.
