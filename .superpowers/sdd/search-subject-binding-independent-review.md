# Shared search subject binding: independent task review

Status: final independent review and verification-evidence sign-off complete at
the sixteen hashes below. Worker handback and ROOT's independent final gates are
terminal and match the reviewed source. No tests, imports, linters, native tools,
provider operations or other runtime were run by this reviewer. No source/test
file was changed. The requesting-code-review skill/template guided this review.

## Scope and evidence

Reviewed the adopted `2026-09-24-search-subject-binding-first.md` plan, complete
cleanup appendix, exact fifteen-path dispatch manifest and ROOT source checkpoint.
Compared all eleven existing paths against their saved task beforeimages under
`.superpowers/sdd/search-subject-binding-before/`, and read all four new files.
This is not a HEAD/branch diff or a review of unrelated dirty work. Focused adjacent
reads covered actual container constructor roots, SessionManager lease/handler
semantics, original status writer/claim/retry and the existing fixture cleanup.

The task is current-process capture and original start-writer validation only.
It does not implement or prove durable subject sidecars, target quiescence,
restart authority, deletion completion, provider completion or installed exposure.

## Strengths

- One production identity observation supplies persona and immutable subject facts;
  search preparation reuses those facts rather than selecting a second identity.
- The private bridge checks the original context/capture by object identity and
  atomically transfers only frozen facts into the genuine start permit. Preparation
  cleanup does not reset an existing original, operation slot or acknowledgment.
- The SQL adapter preserves strict stored type and exact deletion-scope checks.
  `start_in_uow` claims the original writer before reading the snapshot and checks
  expiry/current class/current generation/deletion before sequence/projection writes.
- Both runners perform synchronous preparation cleanup even before search begins;
  provider cleanup encompasses awaited session-lease exit. Stale capture cleanup
  uses the capture token and cannot erase a newer preparation.
- Tests use actual source/profile/session/SQL admission paths where claimed. The
  synthetic cleanup module explicitly limits its evidence. The intentional
  post-start failure retains the genuine negative cleanup fault, asserts terminal
  task ownership and does not fabricate successful quiescence.

## Issues

### Critical

None found in the reviewed snapshot.

### Important — resolved in current source

1. **A genuine foreign runtime with its prebound producer is accepted by install.**
   `apps/core/src/tuntun_core/bootstrap/container.py:3835` and `:3862` validate only
   that an exact production authority owns its own configured bridge and that the
   supplied producer is that authority's producer. The receiving container's
   constructor accepts `controlled_search` at `:2481`, but install never compares
   the authority/workflow roots to this container's `session_manager`, clock,
   SQL UoW factory, status bridge or status repository. A genuine runtime and its
   already-bound provider from another container therefore pass these checks;
   default provider construction rejects differing sessions, but supplying that
   genuine prebuilt provider bypasses the default-constructor comparison.

   This permits a cross-container installed composition instead of the specified
   foreign-runtime denial and exact shared production graph. It can bind an app's
   session lifecycle to another runtime's session/status/SQL owners. This finding
   does not depend on forging an opaque token or changing private fields: both
   runtime injection and prebuilt provider are constructor/install inputs.

   Reject root mismatch before allocating/binding any new producer, and add a
   negative composition regression using a genuinely composed second-container
   runtime together with its genuine prebound provider. Assert no installed app,
   handler publication or mutation/release of the foreign producer. The literal
   adopted plan snippet has the same omission, so this is a plan-level gap relative
   to its shared-graph/foreign-runtime requirement, not a departure from that code.

### Minor

None recorded; in-progress mechanical import/format/type adjustments are not
review findings.

## Assessment

**Spec Compliant: Yes. Quality: Approved.** The Important issue
above is resolved by the current receiver-root guard and genuine foreign-runtime
regression. No open Critical, Important or Minor issue remains in this bounded
task review. Final verification sign-off is based on the raw worker and ROOT
results below, not reviewer execution. No merge, commit or runtime authorization
is conveyed; the explicit current-process scope and exclusions above remain.

## Correction proposal checkpoint

Read the complete 117-line
`search-subject-binding-review-corrections-proposal.md` and checked actual root
names and constructor/fixture seams. Its proposed installer guard addresses the
Important finding before producer allocation: source, workflow and handoff are
compared to the receiving `core.sqlcipher_uow_factory`, status bridge/repository,
operation tracker, session manager, clock, privacy authority and consent evidence.
The negative test uses a genuinely composed foreign runtime and genuinely bound
provider through normal constructor/install inputs; it asserts the foreign
producer, capture, slot and both containers' handlers remain unchanged.

ROOT also authorized a sixteenth task path:
`tests/integration/search/test_controlled_search_workflow_composition.py`, limited
to the first-pass commitment test and its CoverageFaultCode import. The existing
`_RouteLifecycle` is explicitly a no-proof observer. The proposed exact
`search_status_pending_recovery` expectation preserves original behavioral
assertions and checks identical cleanup-owner/settlement error, released lease,
retained unretired deciding status and cleanup fault. It does not manufacture
successful cleanup. ROOT reports identical beforeimage-overlay failure; this
reviewer has not rerun or independently executed that overlay.

Implemented correction reread: `bootstrap/container.py:3855–3873` checks receiving
roots before `_binding_status`, producer allocation or rollback handling. The
genuine foreign/prebound test at `test_search_status_graph.py:669` uses normal
constructor inputs and preserves foreign producer/capture/slot/handlers. The
compatibility test's exact task diff contains only its import, tuple binding and
negative cleanup assertions (`test_controlled_search_workflow_composition.py:468`).
Both corrections match the approved proposal; the Important issue is closed.

## Final source freeze inspected

Independently recomputed SHA256 with read-only `shasum`. Reread all twelve current
existing-file task diffs against their beforeimages and all four new files after
formatting, not the large branch diff. The checked-in-progress review-diff artifact
was stale at the start of this reread; direct beforeimage comparisons, not that
artifact, are the final source evidence. Changes outside approved scope were not
observed in these sixteen comparisons.

```text
41fdd4f83f5492b00b42b397dc5d5d8fae2eaf0b5f61f72ff54012ba22f85748  apps/core/src/tuntun_core/services/search/subject_binding.py
371422bd7a7b431b7d0f3df064482917e5f04ef222cc4ae1b3a8053be0d67d91  apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_authority.py
6d5c016448227b4b7de741ab87dd67ae1a32ea9ea0dc1afd13d3e27b4232062c  apps/core/src/tuntun_core/services/personalized_turn_context.py
14fdd83e21a93197cb7ca191e1da8e726f1c22972263e83fdb57e3262c3465f8  apps/core/src/tuntun_core/services/search/status_writes.py
14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc  apps/core/src/tuntun_core/services/search/operation_handoff.py
7103be636da227086f05171251fa655b2ad4fea7940192e65212f630e64a75de  apps/core/src/tuntun_core/services/search/workflow.py
addf98a5c0c86a171fff4f2136fe4badcf07688ed6d5be69b4a33fd874a88db0  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
87db793baeb65cdacf4ea0ea660e532d2e0d176d1e96a84e4650279fc16c85d5  apps/core/src/tuntun_core/bootstrap/container.py
965b3c60f4d1be8f5bef2e8fe055de7dbc9444672688dce7861c2c66fa8d2855  apps/core/src/tuntun_core/workflows/conversation.py
2c2fdcac1f4b15f1c08dbc46016692260350865f858fc77ec185ac4c1ca24fd9  apps/core/src/tuntun_core/workflows/langgraph_adapter.py
5f4eb3be5f39c955dcecaae19e2b1c97a6d5be413b1173094d06321f8b130a1b  tests/integration/search/test_search_subject_binding_baseline.py
a20629ec21bfa39f513190b7333d5b6340406933960a21016054ee65208f91e1  tests/integration/search/test_search_subject_binding.py
6a801e2e7725a807248e378044b531feea6962d4f1db9c9b8fa2cf557c006c10  tests/integration/search/test_search_subject_preparation_cleanup.py
486706b7799075bd03328dd18016c727bd020e2a0c5995b4d5588567bef06e4b  tests/integration/search/test_search_status_graph.py
619ad52bf9aa417422b7d4859385b482754cd0b55538b405520bb19b95ec6dfb  tests/integration/api/test_guest_bootstrap.py
4d8807f0c00ec10841ddfb3e4b6b51dbb3af7650f0cde1962771a466b6a2771c  tests/integration/search/test_controlled_search_workflow_composition.py
```

## Final verification evidence

Read the completed implementation handback and final raw worker results in
`search-subject-binding-terminal.json`. The final finite suites passed 1 + 19 +
14 + 29 = 63 tests (`971526`, `d5375b`, `533094`, `ea4a5a`). Exact sixteen-path
Ruff (`4ff41b`) and format (`887a57`) and strict ten-production-path mypy
(`d572ae`) passed. Genuine foreign-runtime behavioral RED `b6ce22` and guard
GREEN `ec75ab` remain recorded; earlier failed gates were not erased. All thirteen
worker session IDs in the handback have terminal results, and the worker returned
all runtime ownership to ROOT with no queued jobs. Independently checked the
worker's final sixteen-file hash manifest: all match this source review. The
regenerated task diff contains the expected sixteen paths and corrections.

Read ROOT's complete independent final raw record
`search-subject-binding-root-terminal.json`: the same selected 63 tests passed in
22.08 seconds (`a47159`), Ruff sixteen paths passed (`9bcfca`), format sixteen
paths passed (`0ee321`), and strict ten-path mypy with no incremental cache passed
(`a1cfbb`). Both ROOT sessions, 30965 and 82152, have terminal exit-code-zero
results. The recorded commands are bounded to 180 seconds, with at most ten
seconds for killed-child settlement. A separate read-only hash check of
`search-subject-binding-root-final.sha256` returned all sixteen paths OK, identical
to the reviewed freeze. These are worker/ROOT executions; this reviewer executed
no runtime verification.

The LangChain pending-deprecation warning and unused `LocalAuthentication` mypy
configuration note are non-failing existing observations, not new task findings.
No passing branch suite, connected acceptance, installed behavior, deletion
completion or positive cleanup proof is inferred from these bounded gates.
