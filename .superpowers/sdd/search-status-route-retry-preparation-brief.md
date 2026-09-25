# Route source writer — bounded continuation preparation

Prepare the next route-writer group's exact immutable retry/committed recovery
contract while the budget group implements in separate files. This is SOURCE
ANALYSIS ONLY, not implementation release or a whole-search audit.

Read the adopted `search-status-source-writer-interface-report.md` sections1/3/4
and its root adjudication, blueprint sections4/6/10, and the current
`search-status-budget-retry-root-amendment.md` for the already-adopted budget
logical-continuation/original-owner semantics. Do not change that active budget
scope. Its sources are concurrently edited by the sole runtime writer; use the
frozen accepted bridge before-images in
`search-status-budget-writer-implementation-before/` where needed, or explicitly
record the inspected source hash. Main targets are actual mode_policy.py route
issuance/failure handling, route_authorization.py insertion, and
bootstrap/container.py's _SqlSearchRoutePersistence. Inspect only directly
relevant actual handoff/token paths, not a broad call-site crawl.

Concrete question: after a real route-write rollback or committed-but-undelivered
result, where do original canonical route bytes and their exact authentic permit
survive, and which actual same-body-owner callable selects unchanged retry or
read-only committed verification? Determine whether the current adopted route
interfaces enforce unchanged full route input, not just route/reservation UUIDs,
and how a fresh independently valid route under the same IDs is rejected before
INSERT. Check lost-delivery handling cannot enter generic unsent-budget release
when the original route actually committed. Compare the proposed route behavior
to the existing source-writer contract, not invented public retry policy.

Deliver a concise concrete source-backed diagnosis and minimal interface decision
proposal for this route-only group: exact signatures, fields/lifetimes, required
production/test files, and genuine test cases. Consider existing-slot immutable
bytes versus literal live-call-only retention; avoid a second owner, bound/shared
service state, replay archive, generic transaction broker, or optional bypass.
Explain whether receipt retry has the same class of issue as a forward dependency,
but do not design or implement the receipt group. No extra policy, schema or
user-facing feature is authorized. Separate confirmed facts from open choices.

Own ONLY `.superpowers/sdd/search-status-route-retry-preparation-report.md` and,
if truly needed, an adjacent source-evidence text artifact with the same prefix.
Use apply_patch. All production/tests/other artifacts read-only. No Python, test
collection/import/runtime, Node/SQL, dependencies/install, network/browser/listener,
SSH/VPN/robot/provider/native capture, installed DB/Keychain/credentials, Git
writes/stage/commit/merge/push/PR/new worktree/cleanup, process discovery/kill or
children. Existing worktree only. Runtime exclusively belongs to
/root/search_status_budget_writer_execution. Return compact report/path/hash,
confirmed gap or consistency verdict, and exact unresolved decisions if any.
