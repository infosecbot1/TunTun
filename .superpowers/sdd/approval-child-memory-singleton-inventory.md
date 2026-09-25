# Child-memory approval singleton: same-owner feasibility inventory

**Source-only verdict:** a bounded migration appears feasible using existing `lockout_case[guest_identity_base]`, the same factory and actual production action-memory composition **before its first original**. Neither `child_memory_consumer` nor `qualified_family` is a drop-in replacement. No new authority policy, fixture phase, native owner or qualification is needed by the original exercised path. The remaining concrete design work is an accepted-only composition/seed/receipt/mapping wrapper, especially the original intentionally orphaned signed-receipt insertion. This is not a runnable proposal or runtime acceptance.

Scope is only `test_actual_child_authority_insert_rolls_back_with_failed_evidence` in the producer module. Its fixture parametrization expands **one definition to two cases: `k2`, `n1`**. No ordinary-production batch or HTTP design was changed. No Python/import/static/runtime/native/Git operation was performed.

## Original chain and irreducible oracle

1. `child_runtime` allocates six UUIDs in order: household, guardian, child; current consent, session, turn. Its fixed real `_Clock` uses `2026-09-20T05:00:00Z`.
2. In one committed seed transaction it inserts the household, an adult guardian, the parametrized child with guardian generation 1, an actual HMAC-signed `CHILD_DURABLE_MEMORY` receipt (guardian is actor, granted, original policy/disclosure strings, expiry +365 days), then the child's exact current-receipt pointer. Profile labels are original `b"p" * 28`, valid for model reconstruction; no display-label decryption is exercised.
3. `_actual_provider_output` builds the exact typed `RouteAuthorization` and real validated `AssistantTurn`: cloud_reasoning, openai / gpt-5.6-sol, the child/session/turn binding, original five-minute route expiry, original preference intent. It calculates actual request/response commitments and calls the real service's `_build_receipt`, producing the real receipt HMAC.
4. **Original boundary limitation:** the helper persists that signed receipt using a raw connection with foreign keys OFF and intentionally omits the provider-call graph. It does not call provider dispatch, usage verification or `ProviderResponseReceiptService.record`; the route's privacy and reservation IDs are synthetic. The consent is genuine signed historical seed data, not the output of an authenticated consent grant. No authentication grant is involved in this original singleton. These limits must stay explicit; calling this whole setup an attended/provider-execution/family positive would be false.
5. `_actual_mapped_draft` opens a read original, calls real `require_exact_turn_in_uow`, then real `CurrentTurnProposalMapperFactory.create` and `mapper.map_memory(..., index=0)`, and rolls back. The receipt is actually reloaded, its HMAC/scope/time/response commitment and route binding checked; the mapper reads the real current profile. It chooses child audience and creates receipt-derived proposal/idempotency IDs and a 15-minute draft expiry. Do not replace this with a manually constructed draft or merely wrap an unverified receipt.
6. Only after that mapping, commit the exact poison trigger:
   `CREATE TRIGGER poison BEFORE INSERT ON memory_approval_request_evidence BEGIN SELECT RAISE(ABORT,'poison child evidence'); END`.
7. Preserve public `runtime.memory_proposals.stage(draft, context)` under `pytest.raises(IntegrityError, match="poison child evidence")`. Actual staging reads the child and active adult guardian, uses the real consent verifier, constructs and inserts the signed child authority, then reaches the poisoned request-evidence insert. The exception and rollback are the intended negative oracle—not an earlier denial.
8. In a later read original retain all three **unfiltered, global** `COUNT(*) == 0` checks in original order: `memory_proposals`, `memory_proposal_child_authorities`, `memory_approval_request_evidence`; explicitly roll back that reader. Replacing global counts with a selected proposal count would weaken the original test.

## Existing phase fit

| Existing resource | Fit / conflict |
| --- | --- |
| `child_memory_consumer` | Not suitable unchanged. It seeds only `k2`, uses a committed local audit source rather than the provider-receipt mapper, and commits a pending memory proposal, child authority and request evidence before yield. It therefore violates all three original global-zero preconditions. It additionally sets up approval/action/grant history unrelated to this test. Do not delete those rows, reinterpret zero as delta-zero, substitute its direct-write positive, or call its local source the original provider chain. |
| `qualified_family` | Actual recovery/login/qualification helper, but neither invoked nor required by original memory staging. It operates on an enrolled/recovery case and would change owner/history/time before the target. Do not add qualification or a fabricated passkey result just to obtain a runtime. Its sequential canonical workers also cannot be nested within a new exercise worker. |
| `identity_base` | Real services and scope are available, but its originals have already run; rebuilding the general action-memory graph afterward would hit closed facade registration. It also supplies unrelated identity rows instead of the original empty seed. |
| `action_evidence` | The real receipt service exists, but this view intentionally lacks full identity services/current consent and the exact installation mutation scope required by the full builder. Replacing those with a model/dummy is not acceptable. |
| **`guest_identity_base`** | Closest existing fit: actual full identity services and same-factory `InstallationOwnedMutationScope`, zero originals, registration still open and no household/subject seed at yield (`owner_lockout_support.py:2056–2078`). Its name does not constrain the later test seed to guest subjects. The existing phase and finalizer need no modification. |

The guest phase's full identity container uses the default absent-action revocation handler, unlike the old child fixture's `action_authorities_installed=True`. That handler is not invoked by receipt verification, mapping or memory staging, so this does not block the specific oracle. It is nevertheless a declared composition difference, not proof of equivalent whole-runtime revocation readiness.

## Next bounded design requirements

**A. Precomposition before any original.** At the guest phase yield, require the same factory/identity binding and open registration, then call the existing real `build_sqlcipher_action_memory_runtime` with `case.factory`, `case.keys`, `case.services`, the original child `_Clock()` and original `BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock)`. The full builder checks the exact installed scope type and same factory before registering action proposal/receipt/claim/result facades. It constructs the actual receipt service, shared approval signers/repository, child-consent memory service and mapper. It need not enter a family scope or authenticate a grant. Do not call it after seed SQL or reuse a registration-closed child-consumer factory. No worker/startup/native acquisition is caused merely by these inspected constructors.

**B. Preserve exact seed and time.** Rehost the original one household/two profile/one signed-consent/pointer transaction through `_canonical_sql(..., commit=True)` under a tracked canonical worker; keep all SQL/values/UUID order and both class values. Use the original fixed child clock for this runtime, route, receipt and mapper. Do not rewind `case.clock` or silently mix its fixture timestamp into the original `_NOW` chain. The existing consent reader accepts explicit runtime `now`, verifies the actual receipt HMAC with the same deterministic test receipt keys, and matches the current guardian/generation; it does not require a current-owner pointer, installed-scope lease or family qualification on this path.

**C. Resolve the receipt persistence seam explicitly; do not call the old raw helper unchanged.** The original row lacks both the real session FK target and the seven-column exact provider-call FK target (`foundation_0001.py:597–640`). A plain canonical INSERT with foreign keys ON is therefore not an equivalent viable replacement. No fake provider call, usage record, privacy receipt, reservation or successful route issue may be fabricated to make it pass.

The source-supported minimal candidate is to preserve the original signed historical-row boundary on the existing `owner_sync_connection(case.custody)`, on one physical connection, after all seed originals/workers settle: disable FK before a transaction, insert/commit the exact 16-column original receipt, restore FK in a finally and prove it is ON before release. There must be **no await while that connection is held**, no raw connection exposed outside the context, no second engine/factory, and restoration/close failure must fail under existing custody rather than be cleared. `owner_sync_connection(commit=True)` is not the correct entry for this purpose because it begins before the PRAGMA; the exact proposal must handle ordering with the existing non-auto-commit context.

This durable intentionally dangling receipt is an explicit original test boundary, not a real provider-call positive. Existing overview constraint tests demonstrate the same physical owned connection / OFF-before-BEGIN / ON-restoration mechanics, but their corrupt rows are rolled back; they do **not** already prove this new committed receipt adaptation. ROOT must review that exact finite adaptation before application. If preserving this original historical signed-receipt boundary is not permitted, the alternative is a genuine full provider-call/usage setup design—not fake rows or a narrowed local-source test.

**D. Restore the exact mapper and failure sequence.** After receipt connection closure and release proof, run real receipt validation and mapping in `owner_original`, preserving explicit rollback. Then commit the poison trigger through a separate owned setup original. Keep public service `stage` in a tracked worker so its internally allocated original is observed; let its real exception unwind and close before the reader starts. Read only scalar counts in callbacks and preserve the three global-zero assertions plus reader rollback. Sequential workers around the synchronous receipt seam are acceptable; do not nest canonical workers, return Rows/connections, or change public stage to `stage_in_uow` as an easier rollback test.

**E. No shared-helper surgery.** The old `child_runtime`, `_actual_provider_output` and `_actual_mapped_draft` serve many other legacy tests. A future exact accepted-only wrapper should preserve their relevant bodies and cryptographic producers while replacing only their ownership/connection entry points. Keep the shared originals unchanged. No phase, production policy, source-result allowance or teardown change is justified by this inventory.

Source expectation: these adaptations can preserve the original two-case rollback proof without any new family authority. Runtime feasibility, actual reached poison, factory release and final custody remain unproved until ROOT applies a reviewed complete proposal and runs it. No new positive control/matrix is required here; an earlier denial is a failed setup, never a replacement passing gate.

## ROOT decision correction — composition flag must remain exact

ROOT reviewed this inventory and **rejected** treating the existing `guest_identity_base` container's default `action_authorities_installed=False` as a substitute for the original full composition. The original `True` value must be preserved for the ordinary-production batch and for any future child migration, even though this singleton does not call that revocation handler. The table and feasibility discussion above describe source mechanics, not authorization to accept that whole-composition difference; the earlier proposed guest-base/full-runtime route is therefore not approved as written.

Both original child cases (`k2` and `n1`) remain required. The child-specific original fixed clock and committed intentionally orphaned signed provider receipt require a separate later exact design; no child code, fixture change, receipt adaptation or runtime is authorized by this inventory. A separately reviewed empty precomposition input view may provide the correct base for retaining the real full identity builder with `action_authorities_installed=True`, but the ordinary batch's proposed view does not by itself resolve or authorize the child setup.

## Source pins

All paths below were read from the worktree; hashes are SHA-256. The producer remained unchanged at the final source read.

| Path | Hash |
| --- | --- |
| `tests/integration/storage/test_owner_approval_evidence_producers.py` | `e033346f60bd761632d523a793e001430c6972bc2bafc8d617dab0d66c8668c0` |
| `tests/integration/memory/test_child_memory_proposal_authority.py` | `ae043d51c95ce1f4cf751a80547d6c54e12fc82673d4435de95f35d5952fc01a` |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| `tests/fixtures/owner_lockout_family.py` | `45577301289682653239a2ffb2aa8c3c938420ad6f66bc2c39546488309b4a14` |
| `tests/fixtures/owner_lockout_custody.py` | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| `apps/core/src/tuntun_core/bootstrap/action_memory.py` | `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d` |
| `apps/core/src/tuntun_core/bootstrap/container.py` | `820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py` | `e946a276dc1d9f75253684e28c775342aa66fdff2f7c4701b5f01549583d9395` |
| `apps/core/src/tuntun_core/services/providers/proposal_staging.py` | `41550ecfc304e8d23c3a47ff455329aa7b7322a2136a800391bd3016352bb686` |
| `apps/core/src/tuntun_core/services/providers/output_validator.py` | `f04c531d5d51d3cec049dc0a4e0144484a9bb844aef850fd464c87782705f1ec` |
| `apps/core/src/tuntun_core/services/providers/response_receipts.py` | `72b81f4c02080f29080d71ecd5af003f6b9e8325d02fb0657042e3ccf4853f1e` |
| `apps/core/src/tuntun_core/services/identity/consent.py` | `4f70cc7d34031d2df6ee6c0574a2da971961a42e4a4749b3000b31eef28e8786` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/foundation_0001.py` | `b4c347bd640321d014b9b16d916a9010e872aaed4cde44fc3782fad1a55fecb1` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| Existing physical-connection pattern `tests/integration/storage/test_owner_overview_snapshots.py` | `84cbc548c83346f933adf71114be7b37eaae9ea748106a1072490e535cba15a8` |
