# Owner search readers: bounded source-readiness audit

Date: 2026-09-20  
Scope: `owner_search_reader` and `search_status_reader` only; read-only audit

## Verdict

Keep both readers fail-closed as `owner_read_source_unavailable`.

Neither a route-only owner search nor a fabricated all-zero web-search status is an
accepted production projection. The owner-search contract requires a server-filtered
corpus spanning route names, device aliases, and owner-authorized records. A fixed
12-route catalogue exists in the React client, and active profile labels are available
through the accepted SQLCipher metadata reader, but there is no Phase 1 production
device-alias source and no accepted closed definition of the owner-record corpus,
visibility, localization, matching, ordering, or truncation. Returning only routes
would knowingly implement an easier subset of the accepted scope.

Controlled-search production services are much richer: current provider review,
pricing, consent, route authorization, capability-probe registration, citation
compliance, budget lifecycle, durable safe receipts, and circuit-breaker ownership all
exist. They do not presently expose one side-effect-free `SearchStatusV1` snapshot.
The retained production runtime exposes only the workflow and citation-inspection port;
controlled search is opt-in; durable receipts can be loaded only by exact turn ID; and
no accepted rule selects a current/latest lifecycle or maps it to cloud state, health,
mode, costs, citation status, tool version, or validity time.

Passing existing production authorities into the owner runtime, adding a deterministic
projection after its meaning is approved, and preserving same-UoW owner authorization
are ordinary integration/mechanical work. The genuine blockers are the missing device
alias/status snapshot facts and the externally visible product/privacy meanings listed
below.

## Accepted public boundary

| Surface | Exact contract and route |
|---|---|
| Owner search DTO | `owner_admin_dtos.py:80-102,145-168` fixes 12 route IDs, result kinds `owner_record|device|route`, query length 1..64, limit 1..20 (default 8), result cap 20, required label/target route, optional description, unique result IDs, and a required `truncated` fact. It does not define the corpus, ranking, locale, or identifier derivation. |
| Owner search route | `routes/owner_reads.py:351-366,504-510` canonicalizes the exact filter and delegates to the reader; `owner_reads.py:343-368` requires an exact DTO/tuple item family and revalidates the owner session after the await. |
| Search status DTO | `tuntun_contracts/search.py:318-350` fixes all mode/status fields and only two coherence rules: positive validity and `OFFLINE_ONLY => no_web`. `api/search_dtos.py:12-24` makes that content-minimal contract the exact owner API model. The DTO does not define how a lifecycle is selected or how source states reduce to its enums. |
| Search status route | `routes/search.py:15-35` is bodyless/queryless, delegates to `OwnerReadPorts.search_status`, requires an exact `SearchStatusV1`, and retains post-read session revalidation through `owner_reads.py:285-298`. |
| Current composition | `bootstrap/owner_read_views.py:17-55` receives household, SQLCipher UoW, clock, identity keys, and the one shared production owner-auth service; `:64-87` deliberately leaves these two readers unavailable. |

The normative global-shell scope is explicit: the UI/UX specification requires global
search limited to **route names, device aliases, and owner-authorized records**, with
server-side filtering before labels are returned, and forbids raw transcript,
cross-profile memory, face/person, camera-person, and unrestricted audit/body search
(`six-phase-ui-ux-design.md:177-190`). The UI execution plan repeats that it is limited
to safe navigation/configuration labels and forbids transcripts, another subject's
private memory, biometrics, camera media, document/audit bodies, secrets, and hidden
feature metadata (`six-phase-ui-execution.md:13-30`). Owner status is not a universal
read key; authorization must precede searching or counting bodies
(`six-phase-ui-ux-design.md:265`).

## `owner_search_reader` source audit

### Facts that exist now

1. **Routes:** the client has one fixed 12-route catalogue
   (`apps/admin/src/app.tsx:158-171`) and exact English/Hindi labels
   (`apps/admin/src/i18n.ts:231-242,564-575`). The backend has the same closed route-ID
   type (`owner_admin_dtos.py:80-93`), but it has no backend search catalogue or locale
   input. The client call sends only `query` and `limit`
   (`owner-console-client.ts:601-608`).
2. **One defensible owner-record candidate:** active household-scoped profile labels.
   `SqlOwnerMetadataReader` validates the exact context/household, authorizes on the
   same UoW, decrypts labels only after authorization, excludes inactive/revoked
   profiles, and rolls back (`owner_metadata_views.py:86-145,167-213`). The detached
   SQL snapshot is household-scoped, bounded, canonically ordered, and validates every
   selected row (`owner_metadata_snapshots.py:138-212`). This can support an eventual
   `owner_record` profile class; it does not define the complete record corpus.
3. **Presentation/client boundary:** the UI invokes the server only when the registered
   search surface is advertised, rejects a response whose echoed query differs, renders
   the server-provided label/description, and navigates only to the returned closed
   target route (`app.tsx:302-306,426-456,930-1002`). The low-level client validates the
   exact result fields, result kind, route ID, bounded result ID, and query
   (`owner-console-client.ts:2128-2165`).

### Facts that do not exist

- No implemented production schema/service contains a device alias. Repository-wide
  occurrences are only normative/future Phase 2 design and execution text. The future
  plan assigns aliases to `home_aliases` and requires owner-passkey mutations and
  generation invalidation (`phase2-home-automation-execution.md:2577,3810`); those
  tables/services are not present in current Phase 1 production code. The existing
  Phase 1 `devices` table stores household, kind, certificate/signing identity,
  sequence, pairing and revocation facts but no alias
  (`foundation_0001.py:89-110`). A Reachy device ID, health label, area, or endpoint
  name is not an accepted substitute for a household-configured alias.
- There is no closed owner-record taxonomy. The integration fixture uses a profile as
  an example (`test_owner_app_composition.py:434-453`), but fixtures do not decide
  whether profiles, enrollments, passkeys, approvals, backups, memories, or other
  records are searchable or which labels may be revealed.
- There is no accepted normalization/ranking policy: Unicode normalization and
  case-folding, prefix versus substring/token matching, bilingual alias matching,
  kind priority, stable tie-breaking, duplicate collapse, and `limit+1 -> truncated`
  behavior are unspecified. Most of these are small deterministic design choices once
  the visible corpus is fixed; corpus visibility is the privacy decision.
- There is no backend localization input. Returning English labels for a Hindi query,
  copying the client catalogue into Python, or returning a query-dependent language
  would each create new observable behavior. Route labels also need a single versioned
  source or a parity check so the server result cannot drift from rendered navigation.
- Result-ID derivation is unspecified. Route IDs can mechanically use a namespaced
  constant; profile UUIDs are already public owner-route identifiers, but deciding
  whether `result_id` contains that UUID, an opaque token, or a stable commitment is an
  externally visible identifier/privacy choice.

### Why the fixed route catalogue is not a bounded substitute

The fixed catalogue is suitable input to a future composite reader, not a complete
reader. The normative three-class scope and the UI's own copy (“owner records and
devices”) require more than navigation-only results (`i18n.ts:286-289,619-622`). The
DTO deliberately includes all three result kinds (`owner_admin_dtos.py:94`). A
route-only reader would return successful empty/no-match answers for existing active
owner records and would have no authoritative way to search configured devices.

## `search_status_reader` source audit

### Production authorities that can eventually feed it

| Status fact | Existing source | Current limitation |
|---|---|---|
| Provider review/version/currentness | `services/providers/review.py:148-185,220-260,521-538` validates the exact OpenAI web-search route, runtime identity, accepted review, expiry, and review version. | The returned contract omits `reviewed_at`; age currently requires a separate validated row timestamp projection. Missing/stale/drifted cases collapse to denial. |
| Pricing/version and reservation cost | `config/providers/search.yaml:1-12`; `budget/catalog.py:263-318`; `budget/pricing.py:233-265`; the route stores `pricing_version` and budget reservation ID (`mode_policy.py:192-249`). | The owner runtime is not given the catalog/pricer. A status snapshot must say whether cost is current reservation, latest completed turn, or zero when idle. |
| Controlled-mode authorization | `mode_policy.py:125-277` enforces cloud preflight, actor class, no-web request, self consent, provider/citation review, budget, and then persists a 30-second one-pass/eight-source route. | `decide` has side effects: it reserves budget and persists authority. It cannot be called to render status. A separate read-only readiness projection is required. |
| Technical capability | `search_capability_probe.py:74-108,587-726` binds exact provider/model/project, provider/citation reviews, request/response contracts, adapter shape, and a <=24-hour accepted probe before registration. | The registry's registration is private and is invalidated only through `get`; the retained production runtime does not expose a snapshot port. |
| Citation compliance | `citation_compliance.py:14-60` owns the current visible-local-inspection/copy-only review. | The default store is process-local and retained only inside composed collaborators; there is no owner-readable snapshot. |
| Safe completed evidence | `search/receipts.py:87-113,122-199,237-261` derives and stores a content-minimal controlled-search receipt with review version, source/citation counts, actual cost, decision, and occurrence time. | Public API supports only `load_for_turn(turn_id)` (`:151-164`). There is no bounded latest-by-owner/household/subject index or pointer. Scanning all `runtime_settings` keys is not an accepted bounded read. |
| Runtime composition | `container.py:1292-1301` retains only `workflow` and `citation_inspection`; `:2066-2102` makes `controlled_search` optional; `compose_controlled_search` is an explicit opt-in factory (`:2572-2585`). | Repository calls to the factory are test-only. Runtime absence is a real fact, but it does not by itself decide `cloud_state`, reason code, latest evidence, or TTL. |

### Missing projection semantics

The existing sources do not decide:

1. **Snapshot subject/lifecycle:** installation-wide readiness, current owner-profile
   eligibility, current conversation turn, most recent owner-subject search, or most
   recent household search. The route has no turn/profile parameter.
2. **Cloud/mode reduction:** whether an uncomposed runtime or missing probe is
   `ONLINE_ALLOWED + no_web`, `OFFLINE_ONLY`, `disabled`, or `unavailable`, and which
   content-safe reason code applies. A synthetic privacy test demonstrates that one
   DTO shape is valid (`test_search_console_minimization.py:23-48`); it is not a
   production policy/source mapping.
3. **Health:** which combination of runtime composition, current probe, provider
   identity/review, citation review, current pricing/FX, consent, privacy authority,
   circuit breaker, and budget produces `healthy`, `disabled`, or `unavailable`.
4. **Costs/latest receipt/citations:** whether values describe a live reservation or a
   selected completed receipt; how no-source/no-citation decisions map to
   `validated|rejected|partial|not_started`; and how a receipt is scoped and selected
   without leaking another subject's activity.
5. **Tool version and freshness:** whether `search_tool_version` is a configured
   application version, capability request/response contract pair, or adapter version;
   and what authoritative event determines `observed_at` and `valid_until`. The 30-second
   fixture TTL is not a normative status-snapshot rule.
6. **Experimental fields:** current optional feature schema/capability facts can
   eventually supply availability/expiry, but the exact relationship to controlled
   availability and absent-feature registration must be defined without advertising an
   uninstalled route.

These are product/security meanings, not constructor plumbing. In particular, a
zero-cost/null-receipt status can be truthful only after its selected lifecycle is
defined; zero must not mean “source unreadable” or silently erase prior completed cost.

## Registered capability is not live-source readiness

Do not change owner capabilities as part of these readers. The accepted capability DTO
only requires `owner_search_available` to match whether `/api/v1/search` is in
`read_paths` (`owner_admin_dtos.py:181-190`). The route publishes a fixed
`_COMPOSED_READ_PATHS` registered surface inventory (`routes/owner_reads.py:100-121,
143-159`), and contract/security tests explicitly bind the flag to the registered
route (`test_owner_admin_dtos.py:322-349`; `test_identity_negative_reachability.py:
152-181`). The UI separately turns a reader 503 into “search unavailable”
(`app.tsx:426-452,942-952`). No accepted contract says the capabilities response is a
current production-data-source health probe. Making it dynamic would be a separate
contract/product decision, not a bug fix inferred by this audit.

## Decisions required before implementation

### Major product/privacy decisions (approval-gated)

1. Approve the closed Phase 1 owner-search corpus: exact owner-record classes and
   per-class label/description/target visibility; identify the authoritative Phase 1
   device-alias source or explicitly defer the entire search reader until it exists.
   Adding a new device-alias authority/schema is not ordinary reader wiring.
2. Define the search-status subject/lifecycle and the total reduction rules for every
   field, including unavailable/corrupt/stale sources and subject privacy. Selecting
   “latest household search” versus “current owner subject” changes disclosure.
3. Define a bounded durable latest-status evidence strategy (for example, one
   transactionally updated household/subject summary pointer) and retention/scope. Do
   not derive “latest” by unbounded `runtime_settings` scanning. A new durable summary
   is a schema/retention decision before it is a mechanical repository task.

### Small deterministic design after the major decisions

- Fix label localization/query behavior, including whether both English/Hindi route
  aliases are searchable, which approved label is returned, Unicode normalization,
  deterministic ranking/tie-break, duplicate handling, and truncation.
- Fix stable namespaced result-ID derivation for each already-approved source class.
  This is mechanical if it reuses already-public owner identifiers; introducing a new
  opaque token/key/rotation scheme would instead be a separate privacy/key decision.

### Ordinary implementation after those decisions

- Add one composite owner-search reader that authorizes the exact owner context on a
  caller-owned UoW, searches only approved backend catalogue/SQL/device snapshots,
  decrypts no label before authorization, returns at most `limit`, and proves
  `truncated` with bounded `limit+1` work.
- Add an immutable status snapshot port retained by
  `ControlledSearchProductionRuntime`; expose validated source primitives or an exact
  already-reduced internal snapshot rather than reaching through private collaborators.
- Add/update the durable latest summary in the same successful receipt transaction if
  the approved semantics require completed-lifecycle status; parse and scope it inside
  the same owner-authorized rollback-only UoW.
- Thread these dependencies through `build_owner_profile_mutation_runtime` and
  `build_owner_read_ports`. Adding those constructor arguments is ordinary dependency
  wiring, not a major decision.
- Keep route canonicalization, exact DTO/type checks, no-store 503 behavior, and
  post-await owner-session revalidation unchanged.

## Test surfaces (not run)

Existing reusable coverage:

- `tests/contract/test_owner_admin_dtos.py` and
  `tests/contract/api/test_search_openapi.py`: exact DTO/route/OpenAPI bounds.
- `tests/integration/api/test_owner_app_composition.py`: canonical filter delegation,
  exact returned types, content-free 503, and post-read revalidation.
- `tests/unit/api/test_owner_read_composition.py` and
  `tests/integration/storage/test_owner_read_runtime.py`: shared auth identity,
  same-UoW/rollback production patterns, stale authority rejection, and the current two
  unavailable-reader assertions.
- `apps/admin/src/api/owner-console-client.test.ts`, `apps/admin/src/app.test.tsx`, and
  `tests/e2e/admin-api-fixtures.ts`: exact client validation, server-result navigation,
  status rendering, and unavailable UI behavior. Their search/status records are mock
  fixtures, not source semantics.
- `tests/integration/search/test_controlled_search_workflow_composition.py`,
  `test_search_receipts.py`, `test_search_capability_probe.py`,
  `test_search_budget.py`, `test_search_route_persistence.py`, and
  `tests/privacy/search/test_search_console_minimization.py`: production search
  authority/evidence/minimization primitives.

Focused tests required after decisions:

1. Exact active-profile/approved-record/device/route corpus with server-side visibility,
   bilingual normalization, deterministic ordering, duplicate/tie behavior, `limit+1`
   truncation, and no forbidden bodies or cross-subject labels.
2. Same-UoW authority plus snapshot search; revocation/session/generation drift before
   and after await returns content-free 503 with no label/result-ID leak.
3. Device alias missing/stale/malformed and label-decryption failure fail closed rather
   than returning a route-only success that implies complete search.
4. Status truth table across uncomposed runtime, expired/rejected probe, missing/stale
   provider or citation review, pricing/FX failure, privacy/cloud denial, budget stop,
   circuit-open state, no receipt, live reservation, completed receipt, corrupt latest
   pointer, and optional experimental absence/expiry.
5. Latest-summary atomicity/conflict/restart/retention tests proving exact household and
   approved subject scope, no unbounded scan, exact receipt/budget binding, and no query,
   URL, excerpt, answer, provider body, or citation-registry content.
6. Full signed owner HTTP tests for both routes preserving canonical requests, exact DTO
   type, `Cache-Control: no-store`, current-authority revalidation, and bounded 503.

## Bottom line

There is no honest bounded code slice for either reader today. The next safe work is an
approval-gated product/privacy contract for the composite global-search corpus and the
side-effect-free web-search status snapshot, plus an authoritative Phase 1 device-alias
source. Once those major points are fixed, normalization/ranking/ID choices can stay
small and the storage/auth/route/client adapter/composition work is mechanical. Until
then, preserve the current 503 behavior.

No tests, subprocesses, listeners, installed data, network, providers, Keychain,
hardware, SSH/VPN, dependencies, commits, or staging were used.
