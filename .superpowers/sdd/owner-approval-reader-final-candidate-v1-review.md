# Owner approval reader — Task 6 final-candidate independent review

Date: 2026-09-22

Review basis:

- controlling implementation brief SHA-256
  `790931b7f6b98634b56fe56fef6e140f2181731ef07d9e31e2e5157f4ac3c33b`;
- full release SHA-256
  `3c52d0353dab96adcbcfbd5179017743c18b4a1ddc5331b272ee0ee7b2d903f9`;
- correction handoff SHA-256
  `b95d76bada1a0276bb7ff75d0c137c82f1b2b5198110e21ae6b841e9ceef87ad`;
- prior production-v2 review SHA-256
  `a2e5bb756393bd3d9a4dfcebde0f83ff283926b922380ca80b2a69298542087d`;
- immutable final-candidate packet SHA-256
  `d417d83fd8ddc1e5901a67380eb37c1f5808eec0cdb8cc3b0dde5fa6bbcad898`;
- final author report SHA-256
  `062aafe48b50184dbe805e23dbe617a8fc9f5d34c7c7dcffb7af5c2bd29ffab0`.

The packet's twelve embedded after-copy hashes were independently recomputed and
all matched. This review was read-only: no import, test, SQL, mypy, Git, network,
installation, source edit, or test edit was performed.

## Spec Compliance

- ✅ **Spec compliant.** The complete Task 6 candidate implements the required
  rollback-only approval reader, exact installed-key identity boundary, two-stage
  authenticated history pipeline, body-free/non-authorizing guardian hint, complete
  mapping/filter/cursor semantics, required composition and caller fallout, and the
  storage/HTTP/runtime verification matrix. No Critical or Important gap remains.
- ✅ **All five production-v1 correction findings are resolved.** Exact consulted
  facts are retained and repeated (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py:103-110,448-477,603-761`); every clock sample is chained to its
  predecessor and every minted expiry is checked at the final sample (`:478-543`);
  immutable captured contradictions fail while supported current drift remains
  ordinary history (`:645-753`); and raw profile generations retain their actual
  storage contracts (`:212-263`).
- ✅ **The production-v2 guardian-generation finding is resolved at the correct
  boundary.** Raw `guardian_generation` now accepts every non-negative storage
  integer (`owner_approval_views.py:229-263`), while a child generation above the
  consent contract's JSON-safe bound produces ordinary history before calling the
  consent service (`:655-687`). The signed child-authority and consent contracts are
  unchanged (`:687-760`). The focused real-storage oracle verifies unavailable
  consent/no guardian hint for `2**53 + 1`
  (`tests/integration/storage/test_owner_approval_views.py:832-847`).
- ✅ **The exact publication algorithm is present.** The reader copies and
  fingerprints exact inputs before entering one UoW, performs real initial owner
  admission, authenticates the cursor, loads and verifies both history stages,
  assesses and repeats current facts, reauthenticates, explicitly rolls back, waits
  for real async exit, and only then seals handles/cursors and constructs the final
  strict view (`owner_approval_views.py:390-544`). Full-set pending and applicable
  consent deadlines are computed before cursor/filter/limit (`:447-463`), and pending
  handle expiry alone includes the request deadline (`:546-590`).
- ✅ **The hint remains body-free and non-authorizing.** The reader consults only
  proposal admission metadata, scalar profile facts, the real consent assessment,
  and captured child-authority metadata; it does not import or invoke the private
  proposal-body/commitment resolver (`owner_approval_views.py:603-761`). The positive
  test traces no content column or write and separately proves that the real memory
  resolver accepts the still-current handle
  (`test_owner_approval_views.py:307-360`). Stale status, guardian/generation, and
  consent cases preserve ordinary history while the actual resolver denies the
  previously issued handle (`:743-795,912-944`).
- ✅ **Mapping, ordering, filtering, bounds, and integrity are discriminating.** The
  tests use actual signed producers for all five current kinds and preserve their
  real count/risk/sensitivity/storage/assurance facts; the broader count vocabulary
  is isolated to the mandated helper test (`test_owner_approval_views.py:282-304,
  363-523`). Pagination compares decoded logical keys rather than randomized
  ciphertext (`:436-483`), version 2 is rejected without disabling relational
  constraints (`:850-910`), and the final candidate proves exact 4,097 candidate and
  cumulative-support boundaries through the real loading/producer paths
  (`:1567-1716`).
- ✅ **Composition is exact and complete.** The mandatory history-key argument is
  exact-typed and identity-bound before reader construction; only approvals are
  bound while search/status/audit remain unavailable
  (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:36-87,160-201`). The
  mutation runtime constructs history keys from the installed action-parameter
  object and leaves the locator token codec separate
  (`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:120-165`). Unit/runtime
  tests prove dependency identity, foreign equal-byte rejection, separate ciphers,
  healthy empty direct/HTTP reads, and preservation of the neighboring read surface
  (`tests/unit/api/test_owner_read_composition.py:335-622`;
  `tests/integration/storage/test_owner_read_runtime.py:423-439,549-564,712-729`).
- ✅ **Caller fallout is closed.** The four released direct callers each construct
  `ApprovalHistoryVerificationKeys(keys.action_parameters)`; the preserved fake-port
  app-composition after-copy remains byte-identical at
  `b72f507840c5e064680081990f83a0de0ee1b3fa86569620fe1339ea3d64a50b`.
- ⚠️ **Acceptance boundary.** This recommendation covers Task 6 source and offline
  tests only. It does not establish whole-Phase-1, installed-artifact, browser,
  listener, provider, hardware, Home, or live-system acceptance. Root's broader
  aggregate/static/OpenAPI gates were still live when this review was written.

## Strengths

- The correction keeps unsupported history finite and useful without feeding an
  out-of-contract guardian generation into consent verification or weakening the
  stronger mutation resolver (`owner_approval_views.py:655-760`).
- The reader's transaction/publication boundary is unusually auditable: token
  construction is visibly after explicit rollback and actual UoW exit, and the
  immediate-predecessor time chain plus full-set boundary remains explicit rather
  than hidden in a helper (`owner_approval_views.py:454-543`).
- Test fixtures use real passkey/DPoP authentication and carry the verifier-rotated
  nonce; query-bearing requests sign the exact final URL
  (`tests/integration/test_owner_approval_http.py:185-236,239-368,451-475`). The HTTP
  matrix separately attributes reader rollback/exit and route-auth commits
  (`:607-715`).
- Overflow tests now establish their own exact preconditions and stage witnesses;
  they do not infer the intended boundary merely from a `ValueError`
  (`test_owner_approval_views.py:1567-1716`).
- The report candidly marks three lost intermediate selector strings as diagnostic
  history rather than reconstructing them, and retains complete-module and final
  nine-module commands over the corrected frozen bytes
  (`.superpowers/sdd/owner-approval-reader-report.md:520-547,615-637`).

## Issues

### Critical (Must Fix)

None.

### Important (Should Fix)

None.

### Minor (Nice to Have)

1. `tests/unit/api/test_owner_read_composition.py:181,186` constructs `_keys()` twice
   consecutively and discards the first bundle before the exact-identity assertions.
   This does not invalidate the test—the second bundle is the one passed and
   asserted throughout—but the redundant assignment obscures an identity-sensitive
   setup. Remove either assignment in a later cleanup; no Task 6 behavioral rerun is
   needed solely for this edit unless the accepted frozen packet is intentionally
   reopened.
2. The final nine-module gate is green but not pristine: it reports one external
   `LangChainPendingDeprecationWarning` from
   `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
   (`owner-approval-reader-report.md:615-626`). It is not emitted by a Task 6 path and
   does not undermine this approval, but dependency/configuration ownership should
   track it rather than allowing the warning to become invisible baseline noise.

## Runtime and evidence reconciliation

- The author's literal final nine-module command is recorded terminal at session
  `45109`, chunk `2df41d`, exit 0: `265 passed, 1 warning in 318.57s`; post-gate
  hashes reproduced all twelve frozen digests
  (`owner-approval-reader-report.md:615-637`). Root independently confirmed that
  terminal result. I did not rerun it.
- Final exact-12 Ruff check and format check, and strict mypy on the three production
  modules, are recorded green at `owner-approval-reader-report.md:639-655`. The mypy
  output also contains the existing unused-section note for `LocalAuthentication`.
- The early interrupted storage handle and missing intermediate HTTP selector
  strings are diagnostic-history limitations only. They are superseded as
  acceptance evidence by the retained final complete HTTP module and literal final
  nine-module gate; no result is fabricated (`owner-approval-reader-report.md:520-547`).
- Root's fresh aggregate 66-path gate and companion Ruff/format/mypy/OpenAPI checks
  were still running at review completion. Their outcomes remain for root to
  reconcile and are not implied by this Task 6 review.

## Code Quality

**Verdict: Approved with two non-blocking Minor observations.** The production code
is cohesive, fail-closed, typed, and deliberately separates authenticated history,
current presentation facts, and mutation authority. The tests are broad but remain
source-backed and discriminating, with explicit cleanup ownership and exact boundary
witnesses.

## Assessment

**Task quality: Approved for Task 6 source/offline acceptance.**

**Reasoning:** The full twelve-file candidate closes every prior Important finding
and satisfies the required producer-to-history-to-reader-to-composition-to-signed-HTTP
chain. The two Minor observations neither change public behavior nor weaken the
authority, transaction, crypto, or freshness boundaries; broader Phase 1 acceptance
remains root-owned.
