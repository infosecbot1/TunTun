# Child-memory approval rollback — bounded same-owner design

**Design only; no implementation or execution authorization.** Scope is exactly `test_actual_child_authority_insert_rolls_back_with_failed_evidence`, one definition / two original cases (`k2`, `n1`). Ordinary 27+2 work proceeds independently. This follows inventory successor `89637d1c` and supersedes its rejected default-False identity view: preserve the actual full identity builder with **`action_authorities_installed=True`** on the proposed empty `guest_identity_services_only_inputs` view, not `guest_identity_base`, `child_memory_consumer`, a fake provider graph or qualified-family setup.

## Feasibility and boundary

The inspected original needs real signed subject consent, real production response-receipt signing/verification, real current-profile mapping, and real child-authority/request staging on one factory. It does not need a passkey grant, current-owner pointer, installed enrollment closure, child decision/approval, actual provider dispatch or provider usage success. A source-supported owned synchronous receipt window can preserve the original intentionally orphaned historical receipt without inventing those authorities.

The new base-view composition boundary is necessary but not sufficient: this child design adds the specifically reviewed **committed orphan receipt** window. Prior owned constraint tests prove a useful connection pattern but roll their corrupt rows back; they are not execution evidence for this new committed-row adaptation. ROOT must review the exact future helper and restoration/error handling before application. If this deliberate original fixture boundary is not accepted, stop this singleton for a genuine provider-call design; do not replace it with local-action provenance or fabricated dependency rows.

## 1. Constructor and database ownership constraints

Use the existing issued-install owner record, its observed main engine and the one exact base factory/authority from `guest_identity_services_only_inputs`. Keep that view's six fields and common finalizer unchanged. It has base identity/owner-auth facades, no accounting/richer-owner-lockout/action additions, no commit signals and zero originals. No second factory, engine, migration, process lease, installation lease, registry reopening, manual cleanup or provider lifecycle may be added.

Before the first original, construct the actual collaborators in the same order as the original child fixture:

1. Original child helper's actual `_Clock()`.
2. `build_test_budget_guard(case.factory, child_clock, case.keys)` and only the existing `task1_revocation_accounting_repository_facades(child_clock.now, guard)` registration. Do not call the allocation-owning accounting factory helper or reinstall the base facades.
3. Actual `build_task1_identity_container` on this factory/clock/keys, `owner_lockout_authority=case.scope_authority`, the exact guard and `action_authorities_installed=True`.
4. Actual `build_sqlcipher_action_memory_runtime` using that real identity's services and original `BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", child_clock)`.

Retain original builder defaults otherwise. Assert actual factory/guard/service/mutation-scope identities, required four action facade additions, both real identity signals, still-open registration and still-zero originals before seeding. Constructors allocate ordinary graph collaborators, not a new native authority or running worker. Partial construction propagates on the original factory under existing custody; never delete registrations/retry/reallocate or call worker start/stop to normalize a failure.

Do **not** reuse `_accepted_action_memory_production` unchanged: its original ordinary seed inserts a generation-seven owner/device/session and consumes its first original. This child setup must instead begin with its original six UUIDs and no unrelated owner/session rows. A narrow child composition wrapper may invoke the same real construction APIs; do not copy the production builder's implementation or broaden the ordinary helper with an unreviewed alternate-seed mode.

An accepted child harness can be an ordinary namespace containing the real factory/runtime/consents, six original identifiers, child clock and custody, with no engine or raw-connection proxy. The shared legacy `_Harness`, `child_runtime`, `_actual_provider_output` and `_actual_mapped_draft` remain unchanged for their other consumers. Accepted-only counterparts replace their ownership entry points, not their cryptographic or mapper bodies.

## 2. Exact six-ID, clock, key and consent seed

Preserve the actual legacy child `_Clock` semantics: `now()` is `2026-09-20T05:00:00Z`; its monotonic result is the original `_NOW.timestamp()`. No selected operation advances it. Pass this clock consistently to the new accounting/identity/action/memory graph, route/receipt and mapper. Do not modify, rewind or replace `case.clock`; it remains the base fixture's unused clock.

This separate downstream clock is source-supported at the **pre-identity** boundary: `task1_identity_repository_facades(clock.now, ...)` explicitly discards that callback (`identity_repositories.py:138–143`), and base owner-auth facade construction takes no clock. Every newly composed operational time-dependent collaborator receives the child clock. This is unlike reusing an already-built guest identity graph with a different clock. Preserve the original fixed-time helper rather than silently substituting the ordinary batch's Sep5 epoch adaptation. ROOT should explicitly confirm this child-specific choice in the later exact proposal.

Use `case.keys`, whose values are exactly the original deterministic `task1_test_identity_keys()` bundle. Preserve real `HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)` and original `_subject_consent_receipt_fields` order. Do not substitute the local test `ReceiptSigner`, a fake consent verifier, preaccepted AuthContext or grant.

Allocate exactly the original six seed UUIDs in order:

1. household, guardian, child;
2. current consent, session, turn.

One canonical committed setup original must preserve all original five SQL operations (two subject INSERT executions): household with `b"household"` and Asia/Singapore; adult guardian; class-parameterized child; signed consent row; child's current-consent pointer. The profiles remain active, authority generation 1 / version 1, no traits/reminder/revocation, original `b"p" * 28` labels and empty consent lists until the child pointer update. Guardian has no parent and generation 0; child points to guardian with generation 1. Do not change the opaque labels to AEAD or add an owner/current-owner/device/session/provider-call row.

Consent remains `CHILD_DURABLE_MEMORY`, actor and guardian both the actual adult guardian, guardian generation 1, granted True, policy `phase1-v1`, disclosure `phase1-disclosure-v1`, created exactly child `_NOW`, expiry exactly +365 days, real computed key-id/HMAC, and original ASCII JSON current-pointer bytes. Preserve seed commit before receipt production. This is genuine signed **historical test input**, not an authenticated `ConsentService.grant` execution.

## 3. Preserve the real signed orphan-receipt producer

Keep the complete `_actual_provider_output` construction semantics:

- exact typed `RouteAuthorization`, original UUID creation order, cloud_reasoning / openai / gpt-5.6-sol, household-child-session-turn scope;
- real request commitment purpose `test.request` over `b"request"`, original limits 32,000 bytes / 8,000 units, synthetic privacy/reservation IDs, one current-consent ID, PERSONAL sensitivity, route expiry child `_NOW` + five minutes;
- exact validated AssistantTurn: “Okay”, language en, the one remember_preference subject:current / voice / detail / brief intent, 900,000 confidence, “asked” reason, no action proposals, uncertainty 100,000;
- actual canonical turn bytes, real `provider.response.assistant-turn.v1` response commitment, and the actual composed receipt service's `_build_receipt(..., child_NOW)` with its real receipt HMAC;
- exact original 16-column persisted row and `ValidatedAssistantOutput` / `OutputContext` return values.

The receipt deliberately has no real `sessions` target or seven-column exact `provider_calls` target (`foundation_0001.py:597–640`). Preserve this omission; do not claim `record`, succeeded-usage verification, provider execution, actual privacy authorization or reservation admission occurred. Merely wrapping a receipt is not sufficient: the subsequent real persisted receipt verification/mapper chain remains mandatory.

## 4. Exact owned synchronous FK window

Use **`owner_sync_connection(case.custody)` with its default `commit=False`**, only after the seed canonical worker has returned and its actual original/native release has been proved. It uses the accepted recorded engine and normal qualified opener; no new engine/factory/native ownership model is involved. It must be a synchronous interval in the test flow: no `await`, task creation, executor submission, generator/coroutine yield or returned connection/Row while held. Do not use `commit=True`, which executes `BEGIN IMMEDIATE` before the body and would make `PRAGMA foreign_keys=OFF` ineffective.

Required finite sequence on this **same physical connection**:

1. Read `PRAGMA foreign_keys` and require exact 1; materialize the scalar immediately. End any SQLAlchemy autobegin bookkeeping with `connection.commit()` before changing enforcement. This is not a seed/receipt write.
2. Execute `PRAGMA foreign_keys=OFF`, `connection.commit()`, read back exact 0, and clear the read's transaction bookkeeping with `connection.commit()`. No INSERT occurs before this actual proof.
3. Execute explicit `BEGIN IMMEDIATE`, then the exact original signed receipt INSERT once, then real `connection.commit()`. No row rewrite, fake related rows or retry after uncertain commit. This retains the original durable receipt before mapping; it is **not** rolled back on the successful path.
4. An enclosing `finally` begins before the OFF attempt. Always end any still-open receipt transaction using real rollback before restoring enforcement. After a successful commit that rollback is only clearing an empty transaction; do not issue unconditional textual `ROLLBACK` that would fail with “no transaction is active.”
5. Execute `PRAGMA foreign_keys=ON`, commit bookkeeping, read back exact 1 on this exact connection, and clear that read transaction. Only then may the owned context release the connection. Its real close and `require_owner_observation` afterward prove the qualified native/path/SQLAlchemy records are terminal.

The underlying opener uses DBAPI `isolation_level=None` and sets FK ON for every actual connection (`connection.py:495–519`); explicit BEGIN is required for the one transactional INSERT, and the PRAGMA must occur outside it. The engine is `NullPool`; no separate pooled connection is substituted. FK ON is connection enforcement for subsequent operations, **not** retroactive validation of the deliberately committed orphan. Do not add a “clean foreign_key_check” oracle or claim the database has no referential violation.

Error handling is part of the design, not an optional best effort. Preserve an INSERT/body error as primary when rollback/restoration/close succeeds. A rollback, ON-write, ON-readback or native-close/proof failure must be retained diagnostically and propagate; never swallow it because the body already failed. An inability to prove ON restoration is a sticky `case.custody["errors"]` failure, preserving the exact error identity/secondary context under existing owner diagnostics, so a caught exception cannot authorize physical teardown. `owner_sync_connection` already retains native-release failures, but it does **not** automatically make every body exception sticky; the accepted-only receipt helper must explicitly distinguish restoration/proof failure from an ordinary body error. No no-op closer, second close retry or manual unlink is authorized.

This can be implemented as one small synchronous accepted receipt-persistence wrapper, with one original body-error slot and one restoration/proof-error path. It should not change `owner_sync_connection` or its default behavior for other callers.

## 5. Real mapper, genuine poison and exact rollback

After the synchronous receipt context has closed and owner observation is proved, start a second tracked canonical exercise (not nested in the first). An accepted mapper counterpart opens `owner_original` on the same factory and preserves the entire original body:

1. Actual `provider_response_receipts.require_exact_turn_in_uow` reloads the row, verifies real receipt HMAC, household/subject/session/turn, produced time and exact route/response commitment.
2. Actual `proposal_stager._mapper_factory.create` checks scope and reads the actual current profile; `mapper.map_memory(..., index=0)` chooses the original guardian-child audience and receipt-derived proposal/idempotency IDs, commitment and +15-minute expiry.
3. Roll back that read original explicitly, then return the detached actual draft and ProposalContext with actor=child. No hand-built draft or fake mapper.

Next commit the exact original poison trigger in its own `_canonical_sql(..., commit=True)` window, **after** the valid mapping. Preserve public `runtime.memory_proposals.stage(draft, context)` under the original `pytest.raises(IntegrityError, match="poison child evidence")`. Its real public method owns commit/rollback. The actual service loads child and active adult guardian, verifies the signed current consent, inserts the proposal and signed child authority, then reaches poisoned `memory_approval_request_evidence` insertion (`local_memory.py:158–315`). An earlier profile/consent/provenance denial is a failing setup, not a substituted passing oracle.

After that actual exception and original closure, open one owned read original and retain the original three global unfiltered scalar `COUNT(*) == 0` assertions, in order: `memory_proposals`, `memory_proposal_child_authorities`, `memory_approval_request_evidence`. Explicitly roll back the reader. Never change to per-proposal counts, delete preexisting fixture rows, or use a prior child-consumer state with adjusted zero baselines.

`run_sync` callbacks return only exact scalar/tuple/None data; no Row, Result, connection, original or service escapes native callbacks. Actual async mapper/draft values may remain in the canonical async exercise, as in the original path. The sole existing fixture closes the factory/engine and owns file removal after both sequential canonical workers and the synchronous window have settled.

## 6. Finite next review and claim limits

Before a complete patch, ROOT should confirm the child-specific original-clock choice and committed orphan-restoration boundary. Then a bounded proposal needs only local accepted composition/seed, receipt persistence and mapper wrappers plus the single two-class decorated replacement; no new matrix or child-consumer/family phase. Keep the shared original child module/helper bodies and every ordinary/accepted neighbor unchanged.

Independent source review must check six-ID order, exact seed/signature fields, fixed clock/key mapping, True handler, zero originals before registrations, exact 16 receipt values, FK OFF-before-BEGIN / durable commit / unconditional proved ON restoration with no await, primary/secondary failure retention, actual verifier/mapper/public stage and all three global-zero oracles. A finite non-native control for restoration-after-body-failure and sticky restoration failure may validate wrapper flow, but cannot claim real signed/native success. ROOT alone may execute the two real accepted cases after coherent review; no legacy native run, missing-helper RED, provider-call fake positive or runtime estimate is warranted.

This design establishes no installed enrollment/qualified family/passkey/provider execution/child approval/home deployment proof. It preserves a genuine cryptographic memory-producer rollback test under explicit historical signed-fixture boundaries. Ordinary batch delivery is not blocked on this follow-on design.

## Source evidence

Read-only source/hash review only; no Python/import/statics/runtime/native/Git/network or source edits. Markdown is the sole output.

- Inventory successor: `89637d1c1ade84bf96c214151c7a615ed59edf76db80e32eafa9eb56e038d66b`.
- Original child fixture/helpers: `ae043d51c95ce1f4cf751a80547d6c54e12fc82673d4435de95f35d5952fc01a`.
- Parent producer baseline for the original child definition: `e033346f60bd761632d523a793e001430c6972bc2bafc8d617dab0d66c8668c0`; concurrent ordinary work may produce a later parent hash without changing this definition.
- Actual full builder: `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d`.
- Existing custody: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`, especially `owner_sync_connection:376–413` and `require_owner_observation:178–211`.
- Proposed base selection: `approval-action-memory-base-proposal.md`, `621227ebbf69becbafeaf23c5002a2a00aa4330de9069f88d1d90bae68449a01`; separate base design review `ac456b02` accepts source feasibility, not these child semantics.
