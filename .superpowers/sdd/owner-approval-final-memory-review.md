# Final owner-approval review — memory, closure, and dependency group

2026-09-22. Independent source/offline review. Authoritative checkout:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
All source references below are exact paths relative to that checkout.

## Verdict

- **Spec Compliance: Approved within this group's scope.** Actual memory staging,
  child/direct decisions, revocation closures, retained first-event semantics,
  locator admission, and dependency guard changes match the controlling requirements.
- **Quality: Approved within this group's scope.** Critical **0**, Important **0**,
  Minor **0**. No source correction or additional diagnostic run is requested.
- **Recommendation:** accept this group's frozen source/offline work, conditional
  on completion/adjudication of the parallel reader/UI and writer/evidence reviews
  and verification of any resulting repairs.
  This is not whole-increment, installed/home, or full Phase 1 completion.

## Review basis and coverage

Read the complete final review brief and its controlling design, read plan,
display plan, root technical adjudication, and reader implementation brief. Applied
the senior code-review checklist from the requesting-code-review skill; the
using-superpowers skill expressly exempts dispatched subagents from its workflow.

Read **all 25 before-relative file diffs** in
`owner-approval-final-review-packets/memory.diff`, including every production and
test hunk. The packet has 9,058 physical lines including headings/separators;
its SHA-256 is exactly
`321dd94278218b125106a30e3fb37e66f165c08e7f3928d9c8a11bfbbc659dea`.
The original dirty baseline is not HEAD. Used the packet's named beforecopies and
the original-base map, whose SHA-256 is
`1f101e95fe50eea4a9694ff45d942702deef50ef6ed8c23ec08702514ab7b875`.
The final candidate manifest SHA-256 is
`d4597324fa4ecfb52bcb41ebb6626291648b054410c6ba83ce6423ad681c626e`;
an independent `shasum -a 256 -c` check returned **OK for all 95 paths**.

Complete assigned packet coverage:

1. `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py`
2. `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`
3. `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`
4. `apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py`
5. `apps/core/src/tuntun_core/services/actions/approval_closure_port.py`
6. `apps/core/src/tuntun_core/services/actions/approval_closures.py`
7. `apps/core/src/tuntun_core/services/auth/owner_passkeys.py`
8. `apps/core/src/tuntun_core/services/identity/revocation_handlers.py`
9. `apps/core/src/tuntun_core/services/identity/subject_revocation.py`
10. `apps/core/src/tuntun_core/services/memory/approval_history.py`
11. `apps/core/src/tuntun_core/services/memory/direct_approval_history.py`
12. `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py`
13. `tests/integration/data_lifecycle/test_export_delete.py`
14. `tests/integration/identity/test_subject_revocation_handlers.py`
15. `tests/integration/memory/test_child_memory_consent_revocation.py`
16. `tests/integration/memory/test_child_memory_decisions.py`
17. `tests/integration/memory/test_direct_memory_approval_history.py`
18. `tests/integration/memory/test_sql_memory.py`
19. `tests/integration/storage/test_action_approval_revocation_history.py`
20. `tests/integration/storage/test_production_owner_passkeys.py`
21. `tests/unit/actions/test_approval_closures.py`
22. `tests/unit/identity/test_subject_revocation.py`
23. `tests/unit/memory/test_approval_history.py`
24. `tests/unit/memory/test_direct_approval_history.py`
25. `tests/unit/privacy/test_reconciliation_boundary.py`

## Evidence-backed traces

### Actual staging and direct/child decisions

`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:164` retains exact
household/subject/actor/session/turn admission. Its existing child consent and
captured-authority path precedes insertion. At `:247`, a staging retry verifies
existing request evidence against the original stored draft, context, and creation
time. At `:262`, an already-expired unstaged draft returns without evidence;
`:306` writes evidence only after actual source and child-authority insertion in
the same transaction. `:313` records explicit unavailable risk/storage, exact raw
sensitivity and descriptive band, direct count 1, exact target version, and the
full draft commitment. It invents no initiating action or current policy history.

The direct decision path at `local_memory.py:365` strictly reconstructs caller
models; `:374` retains active nonchild/self/binding/version/state checks. It uses
the real consumed-context verifier at `:418`, requires exact returned equality at
`:429`, authenticates the initial evidence state at `:431`, and repeats admission
and source equality at `:438` before any transition. Event writes at `:451` and
`:466` share the mutation transaction. The direct helper at
`apps/core/src/tuntun_core/services/memory/direct_approval_history.py:87` requires
the decision actor to equal the signed target and records
`direct_memory_decision` with no fabricated deciding action. Review time is the
actual transition time; grant consumption remains a separate signed value.

Child decisions at
`apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py:188` retain
the fresh passkey floor, real consumed grant, current pending action, exact
proposal/version, child/guardian generations, and current captured consent. The
private body is reached only after those checks (`:278`) and its existing full
draft MAC is still required (`:289`). The new callback at `:314` signs the actual
guardian actor and distinct deciding action; `:350` and `:439` write the underlying
memory event with the real reject/approve transition. No read hint enters this
admission. The composed real dependencies share the existing action-parameter
material at `apps/core/src/tuntun_core/bootstrap/action_memory.py:687`.

Tests read include real create/replace/approve/edit/reject decisions and separate
action/memory events (`tests/integration/memory/test_child_memory_decisions.py:366`),
distinct consumption/review instants (`:457`), event-write fault rollback and
cancellation (`:705`), direct real grants without action rows
(`tests/integration/memory/test_direct_memory_approval_history.py:296`), direct
transition matrix (`:376`), source changes across the actual verifier await
(`:661`), and eventless deadline equality/elapsed expiry (`:753`). Credential-seeded
child unit integration is accurately labelled; it is not substituted for the
separate real WebAuthn/HTTP gate.

### Closures, first events, and profile retries

The subject-memory hook at
`apps/core/src/tuntun_core/services/identity/subject_revocation.py:456` captures
exact pending request/version identities and writes source expiration plus closure
in the existing worker transaction. Its closure actor is absent rather than
fabricated from the target. Consent revocation at
`apps/core/src/tuntun_core/services/identity/revocation_handlers.py:49` selects the
same household/child/version/captured receipt/guardian cohort as the existing
mutation. Action selection at `:106` preserves claim/receipt exclusions. Exact
action and underlying-memory closures are recorded independently at `:147` and
`:183`; accepted terminal sources remain untouched.

`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:1895` captures the
real existing profile-deletion inventory and adds closures without changing its
source deletion policy. The initiating deletion proposal remains excluded from
this selector. The actual cascade path at `:2897` can independently close that
proposal through actor revocation. Both tombstone retry paths (`:2845`, `:2971`)
retain the same receipt and rerun the existing pending inventory safely. The real
tests at `tests/integration/data_lifecycle/test_export_delete.py:5912` and `:6395`
check cascade retry and post-provider-crash replay, including unchanged first
closure bytes. The deadline-boundary test at `:5719` retains an earlier accepted
decision while adding closure; fault/cancellation tests at `:5984` and `:6079`
observe in-transaction writes and then compare complete inventory snapshots.

The actor-generation hook was independently traced through
`apps/core/src/tuntun_core/services/auth/local.py:226` and
`apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py:53`.
It closes only selected format-1 pending action requests through the revoked
generation, authenticates actor and captured generation, and leaves source status
unchanged. Existing credential/session/challenge/grant revocations and evidence
share one worker transaction. Tests cover newer/foreign/actorless/legacy exclusion,
large valid generation bounds, and real authority rollback.

The closure helper at
`apps/core/src/tuntun_core/services/actions/approval_closures.py:65` authenticates
the existing request and signs only the supplied actual closure facts. The
repository at `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:313`
preserves identical first decisions, rejects a new decision after closure, and
preserves the first authenticated closure across later cause/actor/time at `:323`.
Existing event/request integrity and chronology are checked before those returns.

### Historical reader compatibility and mutation admission

The pure consumer at
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py:361` selects
verified decisions before closures. At `:643` it reconciles the exact memory
source decision fields; `:650` distinguishes direct self decisions from child
action-backed decisions and checks retained deciding-action/grant agreement.
`apps/core/src/tuntun_core/api/owner_approval_projection.py:138` preserves approved
or rejected history, uses closed only for a first closure strictly before the
signed original deadline, and otherwise derives expiry without a review time.
The pure verifier does not call current authentication to prove historical facts.

Resolved a concrete cross-group question about expiry grant actor attribution:
`owner_approval_history.py:834` reaches source-only grant metadata by the original
memory actor. This is compatible with actual writers: the sole expiry transition
that retains a grant is direct nonchild self-memory at `local_memory.py:446`;
child expiry is denied at `child_memory_decisions.py:219`; subject/consent/profile
closures set `decision_grant_id=NULL`. Signed child decisions instead take the
signed guardian actor branch at `owner_approval_history.py:825`.

The read-handle branch at
`apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py:145`
requires memory namespace, version 1, pending-at-issuance, and a nonnull exact
authenticated target. Its target comparison occurs at `:253` before profile,
guardian, or body access. The unchanged current child/guardian/consent/generation
and full-draft admission remains at `:267` through `:313`; post-await token/session
expiry is checked at `:162`. The legacy digest path remains at `:177`, with no
fallback from malformed new handles. The actual preparation tests at
`tests/integration/storage/test_owner_approval_locator_compatibility.py:98`, `:117`,
`:128`, `:271`, `:339`, and `:464` cover positive new/old handles, early target
denial, stale authority/state, non-guardian denial, and post-await expiry.

The snapshot memory columns at
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py:31` contain
only the required scalar historical metadata, not claim/content/reason/audience or
ciphertext length. Complete format-1 matching and whole-page format-0 failure are
enforced at `owner_approval_history.py:512`. No inspected path uses a prior read or
presentation hint as mutation authority.

### Retention and neighboring dependency behavior

Read migration 0022 for the named retention/FK risk. Its request/event ownership
FKs cascade only from their source request, with no restrictive grant, claim,
receipt, actor, or target support FK. Immutable update triggers allow deletion.
Existing memory validity/retention calls and profile soft-closure are unchanged;
no archive, backfill, purge worker, or retention extension was added here.

`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:358` removes only the
adapter type annotation from the factory identity check; its exact `is` guard
remains. At
`apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:188`, a
nonvirtual call to `CoreContainer.require_sqlcipher_factory_binding` preserves
exact core/factory validation while eliminating the service's adapter import.
The method at `apps/core/src/tuntun_core/bootstrap/container.py:1208` checks exact
types and identity. The boundary still checks every neighboring owner identity
(`reconciliation_boundary.py:191`) and the proof still rechecks the boundary
(`:366`). Tests at `tests/unit/privacy/test_reconciliation_boundary.py:38` and
`:80` exercise substituted cores, duck factories, subclasses, and individual
component identity changes. The existing dependency contract was read, not run.

For the identity-scope test changes, inspected
`apps/core/src/tuntun_core/services/identity/runtime.py:185` and the shared
`apps/core/src/tuntun_core/services/transactions/mutation_scope.py`: the same task
and exact factory can access its existing UoW through either scope; copied child
task authority, nested opens, and different factories are rejected before opening
another transaction. Rejected activation still exits its already-opened context
and preserves the primary failure with cleanup notes (`runtime.py:224`).

## Named interface checks outside the assigned diff

Outside the packet, reads were limited to the concrete risks above: real memory
repository self/nonchild/binding admission; real consumed-grant verification;
composition identity/key injection; actor-generation closure; evidence repository
first-event semantics; historical verifier and projection precedence; metadata-only
snapshot columns; schema retention ownership; new/legacy locator compatibility
tests; identity transaction scopes; and the dependency-direction contract. These
were interface checks, not a claim to have independently reviewed the complete
parallel packets. Cross-group questions were sent directly to both reviewers;
none remains a memory-group blocker.

## Verification limits and remaining root obligations

No Python, imports, collection, tests, SQL execution, mypy, browser, network,
installation, credentials, Git writes, or source edits were performed by this
reviewer. Only this named review artifact was written.

Read `owner-approval-root-final-verification.md`; root subsequently supplied its
terminal update (report SHA prefix `11b89e1a`). Aggregate session 13880 ended with
exit 0, **2,808 passed, 2 warnings in 1,245.23s**; the standalone colliding memory
unit module adds **36 passed**, giving **2,844 cases across the 66-module scope**.
Ruff/format 87, strict mypy 36, and OpenAPI parity are also terminal passes. Root
reports post-run matching hashes for all 113 gate inputs, all 95 candidate inputs,
and all 49 frontend inputs. These are root-run results, not reviewer reruns.
The 65-plus-1 partition retains the complete gate after the basename collision;
no test was omitted. Warnings are the inherited LangGraph deprecation and the
explicit forged-UUID adversarial direct-memory test's serialization warning; the
existing unused mypy section remains disclosed in the root record.

Root also supplied **two Important writer-group findings**: a direct
`EnrollmentMutationCoordinator` staged-format-1 bypass (I1), and prepared receipt
replay missing original-event verification (I2). Those are outside this packet's
review ownership and have not been independently reproduced here. This clean
memory-group verdict neither dismisses them nor authorizes whole-increment
acceptance before their repair/adjudication and appropriate verification.

The full signed HTTP/reader publication matrix, all-five-kind/display parity,
complete action/enrollment producer graph, and frontend final-input reuse require
the other assigned reviews and root evidence. Acceptance of this memory group
does not discharge those obligations or verification after the writer repairs.
