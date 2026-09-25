# Next bounded caller migration after script extraction

## Recommended next task: one existing suppression verifier positive

Migrate only `tests/security/test_persisted_suppression_receipts.py::test_persisted_suppression_reopens_exact_owner_passkey_execution_chain` (line 467) to the existing `lockout_case[action_evidence]` phase. Preserve all four original assertions: `PASSKEY_VERIFIED`, `assurance_source == "passkey"`, exact `security.finding.suppress` action, and `phase1-v1` binding policy. Keep the actual `PersistedSuppressionReceiptVerifier` and its full persisted authority-chain validation.

This is one existing case, not a new matrix or whole-module conversion. It is the nearest useful script-consumer proof now that the same real action evidence/authentication graph is available inside accepted custody. The next task should prepare/apply a one-case patch plus a scoped accepted suppression-evidence helper, then execute only that exact node through ROOT's existing bounded accepted harness.

## Audited files and counts

| Source | Current full identity-builder dependency |
| --- | --- |
| `tests/security/test_persisted_suppression_receipts.py` | One direct call at line 147 inside `_executed_production_suppression_database`; it serves the CLI positive that creates/closes a database and later reopens through the script. |
| Same module, `_executed_suppression` at line 302 | One indirect dependency through imported `_build_environment(engine)`; that helper's direct full-builder call is `tests/integration/actions/test_external_execution.py:535`. Five async test functions consume this helper: one positive, six caller-binding variants, five tamper/authority variants, one policy case, one candidate-replay case = fourteen existing async cases. |
| Requested `tests/integration/actions/test_action_proposal_repository.py` | Does not exist. Actual combined module is `tests/integration/actions/test_action_repository.py`. |
| Actual action repository module | Zero full identity-builder calls currently. Its two former auth-only builder sites now use `build_test_local_authentication` in `_claim_factory_with_authority` (line 615) and the recovery-assurance test (line 1020). It still has legacy native engine/factory/cleanup paths; absence of a whole-builder call is not accepted-custody migration. |

The repository module contains thirty test functions spanning codecs, proposal storage/scalar handoff, signed receipt repositories, and authenticated claim transitions. Its simple missing-ID or row-round-trip tests could be converted independently, but they would not exercise the newly narrowed suppression verifier chain. They are not the selected next slice.

## Exact adaptation boundary

Add the owner-lockout support plugin and a **test-local** indirect `action_evidence` mark to the selected positive. Do not set a module-wide accepted fixture mark: the neighboring legacy tests and CLI lifecycles are intentionally out of this slice.

Implement a new helper such as `_executed_accepted_suppression(case)` for this one case, leaving `_executed_suppression(engine)` and `_executed_production_suppression_database(tmp_path)` unchanged for their remaining callers. The helper should:

1. Borrow `case.evidence`, `case.authentication`, `case.factory`, `case.keys`, `case.clock`, household, and current owner. Do not call `_build_environment`, `_seed_owner_authority(engine)`, any builder, or any factory constructor. Seed only the required diagnostic device/session rows on that household through `owner_original` under `_canonical_await`, as the accepted action-evidence test already does.
2. Preserve the existing finding/candidate/policy values, complete `SecurityFindingActionDraft`, all suppression parameter fields, and one-day validity interval. Use `case.clock.now()` consistently for issue/verify time and `case.keys.action_parameters` for real parameter commitment/verification instead of assuming the legacy `_NOW` or hardcoded root describes the accepted composition.
3. Issue genuine local-source audit evidence, attach it, and stage with `case.evidence.action_proposals` on the same observed original. Use `LocalCredentialBootstrapService(case.authentication)` and the existing `_PASSKEY_SECRET` for explicit **offline/test-only local passkey-factor seeding**; then call the real `start`, `verify`, and `consume_in_uow` paths at `PASSKEY_VERIFIED`. This preserves the original test's local authentication semantics; it is not WebAuthn, native credential issuance, installed provenance, or a family-qualified grant.
4. Preserve the real pending-claim, sent, authenticated receipt, succeeded-claim, and executed-proposal sequence. The existing hand-constructed domain receipt in `_executed_suppression` may be retained with its exact reason code; signed storage and transition authority must remain the actual repositories/validators. Do not describe stored diagnostic evidence as physical provider execution.
5. Construct the actual `PersistedSuppressionReceiptVerifier` with the exact shared factory, real proposals/authentication and matching key-bound parameter verifier/receipt validator. Its `verify` method is async, opens one original on that factory, checks the whole chain, and rolls back; it needs no runtime owner or separate runner. Execute it within `_canonical_await` and retain all four original auth assertions. A before/after accepted relational snapshot and `require_owner_observation` may verify the read-only and release boundary without replacing those predicates.

Remove the selected test's `finally: await state.environment.factory.aclose()` only because the accepted fixture now owns that factory lifetime. Do not replace it with fake close, early close, a second cleanup owner, or manually disposed native resources.

## Deliberate exclusions and count honesty

The CLI positive still needs an accepted production-owned close/reopen route: its helper closes the writer and engine, returns a path/provider, and `main` subsequently constructs a new authority runtime. The corrupt-file CLI case also attempts an independent native open. Neither becomes eligible merely because the script now uses narrow composition. Do not include either or the whole module in the proposed native command.

The binding/tamper/policy/replay cases retain their current helper and unresolved lifecycle for now. This first one-case migration removes one test's **execution dependency** on the old `_build_environment`; it does not remove the textual full-builder call in that shared helper or the direct CLI helper call. Report that precisely, not as a reduction in outstanding builder-callsite count.

No production/fixture API change, new engine/factory/lifetime, family guard alteration, installed-state access, or broad test selection is needed for this selected case. This document is based on read-only source inspection; no Python/import/runtime/native/Git/network operation was performed.
