# Action-stage evidence singleton: independent proposal review

Verdict: **SOURCE ACCEPT** for this one singleton and its three import-entry changes. No concrete specification, API, ownership or quality blocker found. Acceptance relies on ROOT's explicit authorization of the existing production evidence composition and the five-minute relative-expiry translation; it does not assert byte-identical legacy provenance, ciphertext or audit output.

## Reviewed pins and scope

| Source | SHA-256 |
|---|---|
| `overview-next-action-evidence-singleton-proposal.md` | `cf195d4a7135817cb60c49e221feef0800e1ed31875fbbd3a9a58f19d5d0c195` |
| `overview-next-action-evidence-singleton-design.md` | `f803d57c30216806f65b886aeffdef476a713f24265984f95242828595e6f1b1` |
| Original `test_owner_approval_evidence_producers.py` | `ea5aa100436cbdd0d5350f63882721158e62be98da002779de1f0b760862a1c6` |
| Gesture/external helper | `23995b0a93da9416f1fbf1940d3c3d6282cf1a203eda529f1e93562bb1a8a73e` |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| `bootstrap/action_memory.py` | `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d` |
| Actual `services/actions/proposals.py` | `6c8ac85ae4cc7dcd2ee5f1e37fa15048ccd3d78c482752387ca45019ed0023d9` |

The complete proposal/design, original singleton and gesture helper, accepted setup/attachment helpers, relevant fixture branch, actual evidence builder, source verifier, public stage implementation and current-subject lookup were inspected. No Python source was edited/imported/executed or statically checked. Shell reads and JavaScript string comparisons only; this review makes no passing/native claim.

## Specification review

- **Draft/context preserved.** After only the approved household/owner/session role mapping and `_NOW` → existing clock mapping, independent text comparison found the complete original gesture-construction block exact. The four diagnostic UUID calls retain resource → idempotency → turn → proposal relative order. Schema, action/resource types, `_commitment()`, zero uncertainty, asset, subject-equals-actor and five-minute lifetime are unchanged. The old unused environment/provider construction is intentionally absent; this is not a claim of identical absolute UUID sequence across all setup.
- **Actual generation-seven setup.** `_accepted_action_production` asserts the selected action-evidence phase, exact custody factory and authentication identity; updates both the existing subject and current-owner pointer to 7; reads both values back; and commits the device/active-session rows through `_canonical_sql`. It creates neither a second owner/household nor an authentication grant. The actual stage service still loads the active profile and reads its positive stored authority generation (`proposals.py:597–615`); the current-owner-pointer readback is supplied by setup, not falsely attributed to an extra staging check.
- **Real committed local source.** `_accepted_action_attach` issues the real keyed local audit source using origin `local`, commits its own owned original, checks the committed/exit/release outcome, then attaches real provenance to the same draft/context/source. This precedes staging exactly as in the old helper. The production source verifier checks exact context/attestation scope and actor equality and calls the actual local receipt verifier; the proposed owner-equals-actor context satisfies that stronger real path.
- **Public service-owned commit retained.** The candidate calls `harness.runtime.action_proposals.stage(draft, context)`, not `stage_in_uow`. Actual `stage` opens the registered factory original, delegates the actual validation/insertion, commits, and exits before returning. Actual `stage_in_uow` preserves source validation, profile-generation lookup, expiry check, proposal insertion, signed approval-request insertion and audit append in that same transaction (`proposals.py:384–465`). No pre-seeded proposal/request or test-owned substitute commit is introduced.
- **Original persistence oracle retained.** Both original SQL callbacks, parameters based on the returned `staged.proposal_id`, `result == (1,)`, `count == 1`, and explicit rollback stay together in one separate owned read original. The readback block compared exactly (692 characters including its final newline). It was not split into two independent transactions or replaced by an easier shape/denial assertion.

## Quality and custody review

The `action_evidence` fixture creates the real authentication/evidence composition on the sole accounting factory before any original, proves exact authentication identity, and registers the actual proposal/receipt/claim descriptors before registration closes (`owner_lockout_support.py:2000–2043`). Therefore the public staging service's internally opened original receives its actual proposal repository without a new scope adapter, a factory wrapper or late registration. The candidate neither calls the allocation-oriented external helper nor constructs unused policy/external execution/memory services.

One outer `_canonical_await(case.factory, exercise())` tracks the actual test body. Existing `_accepted_action_production` calls `_canonical_sql` directly, and `_accepted_action_attach` uses `owner_original`; neither creates a nested worker. Setup, source, service-owned stage and read originals are sequential and observed by the same custody. The exercise returns no native data. The first read callback materializes a tuple inside `run_sync`, the second returns a scalar, and neither returns a Row, cursor, connection or UOW. Existing worker settlement and sole fixture finalization remain unchanged; no local `aclose`, engine access, manual cleanup or new native lifetime is added.

Production composition differences are explicit and within the authority supplied to this review: provenance and stored-draft encryption use the actual key bundle, source verification uses `ActionSourceEvidenceService`, and staging appends through the actual audit ledger/mapper. Source audit keys and approval-request signing keys retain the deterministic task-key-bundle mapping. The original synthetic `_commitment()` is preserved only as the draft's parameter input; this singleton does not establish a user approval ceremony, passkey authentication, family qualification, action execution or provider dispatch.

Import removal is appropriately narrow. Source references show `_build_environment` and `_stage_reachy_gesture_test` are used only by this singleton in the target module. `_seed_owner_authority`, `_NOW`, `_ActionClock`, `head_sqlcipher_engine` and the mixed `production` fixture remain needed and remain untouched. `DiagnosticActionDraft` is the only new symbol. The support module alias/plugin and canonical helpers already exist; the proposal adds no import cycle or fixture alias switch.

## Exactness and remaining verification

JavaScript text reconstruction found each of the three proposed diff hunks matches exactly once in the frozen 42,259-character module and produces a 43,082-character candidate. This is source applicability evidence, not a Python parser or execution result. The adjacent memory singleton, mixed legacy fixture, shared helpers and all other code remain outside scope.

The only intended focused case is `tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_action_stage_persists_request_evidence` with the existing `action_evidence` phase. ROOT must still apply the coherent import/definition change, verify exact boundaries and run its selected accepted checks. No legacy failure run, whole mixed-module selection, additional matrix, production change or new approval question is needed by this review.
