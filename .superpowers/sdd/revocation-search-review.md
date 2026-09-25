# Controlled-search revocation proposal — independent source review

## Verdict

**Original-oracle/custody preservation: PASS. Current-production applicability: BLOCKED.** The complete proposed definition faithfully retains the original behavioral sequence and assertions, with appropriately broader task-finalization coverage. It nevertheless preserves obsolete budget-reservation and route-issuance calls that cannot execute against current production. The newly observed search-status coverage failure is another integration dependency, not evidence that this test has passed.

This review used read-only source inspection and wrote only this Markdown artifact. No Python, imports, tests, native operations, production changes, factory allocation or cleanup were performed by the reviewer. ROOT remains the sole runtime owner.

## Concrete blockers

1. **The preserved ordinary reservation is denied even earlier.** Current `BudgetGuard.reserve` in `apps/core/src/tuntun_core/services/budget/guard.py:744` immediately rejects a `web_search` request with `PermissionError("owned_search_reservation_required")`. The proposed actual `case.budget_guard.reserve(...)` therefore cannot reach route issuance. The supported real path is `SearchBudgetService.reserve_one_call` (or its exact owned primitive), which seals a prepared reservation into a genuine handoff permit and calls `_reserve_search` with the matching status/repository. This requires actual operation ownership, not a different spelling of the old unowned call. This additional finding came from ROOT's requested follow-up source inventory; no runtime was performed.

2. **The preserved route issue call is incompatible with the actual API.** The proposal calls `await routes.persist_issued_in_uow(uow, route)`. Current `SqlSearchRouteAuthorizations.persist_issued_in_uow` in `apps/core/src/tuntun_core/services/search/route_authorization.py:1807` requires keyword-only `key`, `expected_revision`, `ownership`, `status` and `status_repository`. Its body claims the real status permit, checks the route input and binds the route into the status repository in the same transaction. Both the legacy original and this proposed call omit all five. If the earlier reservation blocker were resolved, source predicts a `TypeError` before route consumption, `mark_sent`, live task creation or any cascade/settlement assertion; this is not a native failure observed by this reviewer.

   The correction must obtain and use the actual compatible status/route write authority in the existing accepted factory/custody and preserve the separately committed issue and consume operations. Supplying arbitrary keyword placeholders, constructing counterfeit permits, bypassing the method with raw route insertion, or removing the route/settlement assertions is not an assertion-preserving migration. An exact real-authority composition proposal needs review before claiming this singleton ready.

3. **Current route invalidation requires genuine complete search-status coverage.** `SubjectAuthorityRevocationCascade.apply_in_uow` calls all transactional families; `ProviderRouteSubjectAuthorityRevocationHandler` calls the real search-route invalidator. Its `_require_unowned_route_removal_preflight` checks the exact coverage tuple `(1, 1, 1, "complete", 0)` before selecting/filtering routes. A route being sent is therefore not sufficient to bypass incomplete coverage. The proposal contains no real coverage installation step.

   ROOT's saved `.superpowers/sdd/revocation-five-biometric-transaction-red.json` records terminal `1b43c9`, exit 1: the transaction singleton fails at that exact preflight with `PermissionError: search_route_cleanup_integrity`; the biometric singleton passes (1 failed, 1 passed, 2.50 seconds). This result is from ROOT's separate two-node selection, **not** a search singleton run. It demonstrates that the shared accepted fixture does not presently supply this precondition automatically. Once route issuance is corrected, search acceptance must also establish the real coverage/route-index relationship; no direct “complete” flag update or weakened preflight is justified. The actual repository's installation path validates source/index relationships before marking coverage complete.

These are current-production integration gaps, not reasons to weaken the original expected cancellation/settlement behavior or replace it with a denial test. Other migrated cases' success does not resolve them.

## Preserved behavior and quality checks

- All original fixed IDs, household payload/timezone, foreign-key assertion, budget request and usage ceilings, returned reservation/pricing/amount, and route constructor arguments are retained. The actual budget guard comes from the accepted full identity container; no replacement budget/receipt authority is introduced.
- Intended sequencing is unchanged: real reserve; real route issue with commit; separate real consume with route equality and commit; actual `mark_sent`; register both live tasks; insert the generation-2 revoked profile and invoke the actual cascade; prove both tasks still live before commit and immediately after exit; explicitly drain the actual worker. The direct `cast(AuthContext, object())` remains the original low-level cascade input, not a fabricated family authentication grant.
- Every original outcome assertion survives: first drain 1, target raises `CancelledError` within the original one-second wait, other remains live, target/other cancellation counts 0/1, exact ambiguous/finished provider tuple, exact settled/finished reservation tuple including full charged amount and timestamps, exactly one cost-ledger row, second drain 0 and final target cancellation count 0. Nothing substitutes a manually settled row or a fake cancellation handler.
- One `_canonical_await` surrounds the complete exercise. Setup/read callbacks use the existing `_canonical_sql`; direct async repository operations use `owner_original`. No raw engine access, new factory or local factory close remains. Fixture aliases and identity assertions outside the exercise are in-memory checks only. The fixture's unrelated accepted owner/credential is untouched.
- Both SQLAlchemy rows are converted to builtin tuples inside `read_provider_revocation`; seed/cost callbacks return `None`. Only closed scalar/nested-tuple data crosses the synchronous boundary. Real route/reservation objects stay in the async exercise and do not escape a new `run_sync` callback.
- `try/finally` now covers both `create_task` calls and both startup waits. Each successfully created task is recorded immediately; every recorded unfinished task is cancelled and every recorded task gathered before the exercise exits, including second-task startup failure. The unchanged parked-task helper performs no SQL and retains `finally: tracked.close()`.
- Current commit signaling only sets the worker event. No background periodic loop is started, so the before/after-commit no-cancellation assertions remain meaningful. The actual `run_one_periodic_drain`, provider reconciliation and `LeaseHeartbeatRunner` remain intact; production heartbeat operation/tick tasks retain their own cancel/gather paths. Source review does not establish timely completion inside the canonical ten-second supervision bound.
- Import spelling uses the delayed `lockout_support` module alias and retains `require_owner_observation`; the plugin declaration and legacy shared helpers remain unchanged. No mixed legacy-module execution is authorized by this proposal.

## Reviewed source pins

- Complete proposal: `c9dd2ccfe98c7b8e389d14bfc03c3ad97e293173f16beaaaafa3bc3ee040a578`.
- Original target-module baseline recorded by the plan: `fc0a6614b01a5563f51ea3b553f82800e326d0529bbfdfcb90d1e3415318ded7`; full original controlled-search body and its helper were read. Concurrent unrelated ROOT applications advanced the module to `afdc7ee031a05cc1af4b748cb92fb4df5de6dda5ea81413c82accb6fa91306db` during review; the target remained the original definition when inspected.
- Accepted support: `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`.
- Current route authority source: `18f2e2fbf61252405435e76674abdb3aafe6a7674c38e70b0fe55c95f182bb35`.
- Current transactional cascade source: `0808f2e0cae35c3ae6284fc32729b2f9f9e3a81e904032bd35cafbffd92dcc01`.
- Current budget guard source: `382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1`.
- ROOT's separate two-node RED artifact: `4269cd09241c212daefbff3e9aa50168e72932b36240af1ec41552b82f44a417`.

No search GREEN, final cleanup, native timing, whole-module/suite, home/installed-state, provider-network or full-goal completion claim follows from this review.

ROOT's requested supported-path follow-up is recorded separately in `revocation-search-next-seam.md`; it does not authorize application of the blocked proposal.
