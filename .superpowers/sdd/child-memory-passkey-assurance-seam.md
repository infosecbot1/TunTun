# Child-memory per-proposal passkey assurance seam

## Decision

Use the already-persisted `ValidatedActionProposal.required_assurance` as an immutable per-proposal floor. A closed child memory decision is identified only by an exact `MemoryActionDraft` for `memory.approve`, `memory.edit_approve`, or `memory.reject` whose typed `child_decision_evidence` is non-null. That marker can only raise the registry rule's PIN floor to `PASSKEY_VERIFIED`; it never selects a weaker value and it is not a profile-class or lifecycle transition rule. The future child mapper must emit the evidence, while `LocalMemoryProposalService.decide_in_uow` must still load the subject class and reject a real K2/N1 decision with absent/forged evidence.

Adult-self memory drafts retain `child_decision_evidence=None`, so the packaged `memory.*` rules remain `pin_verified` and no YAML/global-policy change is made.

## Exact typed source changes

1. Add `services/actions/assurance.py` with one closed function:

   ```python
   _CHILD_MEMORY_DECISIONS = frozenset({
       "memory.approve", "memory.edit_approve", "memory.reject",
   })

   def proposal_assurance(
       rule: ActionRule,
       draft: ActionProposalDraft,
   ) -> AssuranceLevel:
       configured = rule.assurance
       if (
           type(draft) is MemoryActionDraft
           and draft.action_name in _CHILD_MEMORY_DECISIONS
           and draft.child_decision_evidence is not None
       ):
           return required_assurance_floor(
               configured,
               AssuranceLevel.PASSKEY_VERIFIED,
           )
       return configured
   ```

   Call it in `ActionValidator.validate` after exact draft revalidation and store its `.value` in `ValidatedActionProposal`. Do not accept an assurance string/override from the route, intent, public DTO, or evidence body. Adding evidence to an adult draft can only demand a stronger ceremony; omitting evidence from an actual child is rejected later by the child writer/service boundary.

2. No action-proposal schema or migration is needed. `PersistedActionProposal.required_assurance` already accepts `passkey_verified`; `_open_persisted` compares the row projection to the decrypted `ValidatedActionProposal`; `_same_retry` compares the complete validated proposals. Keep these checks unchanged. Thus reload, idempotent prepare retry, and execution recover the same passkey floor and a row-only downgrade to PIN fails with `action_proposal_projection_mismatch`.

3. Extend `PolicyRequest` additively with `proposal_required_assurance: AssuranceLevel | None = None`. `ActionPolicyRequestFactory.build` must parse `AssuranceLevel(proposal.required_assurance)`, reject a floor lower than the current registry rule, and populate this field. In `PolicyEngine._decide_registered`, calculate:

   ```python
   required = required_assurance_floor(rule.assurance, risk_floor)
   if request.proposal_required_assurance is not None:
       required = required_assurance_floor(
           required,
           request.proposal_required_assurance,
       )
   ```

   The default preserves non-action/direct policy callers. Do not encode passkey by lying about `requested_risk`.

4. Add a defense-in-depth gate in `ActionExecutor.prepare_in_uow` (and the external-completion recheck) before accepting policy `ALLOW`: parse the proposal floor and require `assurance_satisfies(auth.assurance, floor)`. On failure raise `<floor>_assurance_required`. This prevents a permissive/fake policy port from authorizing PIN and preserves the existing special rule that recovery and passkey do not satisfy one another.

5. Replace `_binding_for_prepared` in `owner_passkeys.py` with a typed private projection such as `_PreparedActionAuthority(binding: ActionBinding, required_assurance: AssuranceLevel)`, selecting the existing `action_proposals.required_assurance` column. `confirm` and `verify_pin` must call `assurance_satisfies(requested, authority.required_assurance)` before creating a local challenge; a child proposal therefore cannot mint a confirmation/PIN grant. `create_passkey_options` must likewise require that passkey satisfies the stored floor, then bind the existing challenge to `authority.binding`. The passkey assertion path already emits exact `passkey_verified`/`passkey` grants and execution reloads the encrypted proposal.

6. The new child approval route must serialize `prepared.proposal.required_assurance`, require it is exactly `passkey_verified` alongside the exact typed review, and never override only the response. `MutationCoordinator` and `PreparedMutation` need no separate assurance field: they already return and reload the full validated proposal.

## Required focused tests

- `test_action_validator.py`: typed child evidence on each decision produces passkey; otherwise-identical adult-self decision with `None` produces PIN; malformed/constructed evidence is rejected by contract revalidation.
- action proposal persistence/crypto: child passkey survives stage/reload and idempotent retry; SQL downgrade of only `required_assurance` fails projection revalidation.
- policy request/engine and executor: PIN yields `STEP_UP(PASSKEY_VERIFIED)` for the child proposal, passkey allows, recovery does not substitute, and a fake policy `ALLOW` cannot bypass the executor floor; ordinary adult memory still allows PIN.
- owner passkey storage integration: child prepared action rejects confirmation and PIN before grant issuance, accepts the real passkey ceremony, and an adult memory prepared action can still use PIN.
- child prepared-path integration: initial prepare, persisted reload, 428 response, passkey grant, and execution all assert `prepared.proposal.required_assurance == "passkey_verified"`; an actual K2/N1 draft lacking exact evidence is rejected by `decide_in_uow` even if manually staged at PIN.

## Concrete blockers/contradictions found

- Stronger per-proposal assurance is **partially supported**, not end-to-end: contract, encrypted proposal, SQL projection, reload, and idempotency already preserve it, but `ActionValidator` can currently create only `rule.assurance`.
- `ActionPolicyRequestFactory`/`PolicyEngine` currently ignore `ValidatedActionProposal.required_assurance`, so manually strengthening the encrypted proposal alone would still let the PIN registry floor authorize execution.
- `ProductionOwnerPasskeyAuthService.confirm` and `.verify_pin` load only the binding and can mint weaker action-bound grants for any open prepared mutation. Execution would eventually reject after the policy changes, but that is not assurance-preserving step-up behavior.
- `child_decision_evidence` does not exist yet; this seam must land with/after that accepted typed contract and child mapper. No current interface can safely infer child status during pure validation without an async profile lookup, which must not be added to `ActionValidator`.
