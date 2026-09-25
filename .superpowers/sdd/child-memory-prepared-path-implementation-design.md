# Child memory prepared decision path: production implementation design

2026-09-20. Read-only source inspection informed this design. The only repository change made for this task is this document. No source, test, schema, dependency, runtime, credential, listener, network, or Git state was changed.

## Outcome and scope boundary

The production transaction path needed for a real child-memory decision already exists from a prepared owner mutation down to a database-local action provider:

`MutationCoordinator.execute` -> `ActionMutationCoordinator.execute_in_uow` -> `ActionExecutor.prepare_in_uow` -> registered local provider -> service method in the same UoW.

The missing production units are the child proposal authority snapshot, a memory decision mapper, a memory local provider, and a no-commit `LocalMemoryProposalService.decide_in_uow`. The real WebAuthn service already creates a durable action-bound grant; the coordinator already consumes it atomically. No synthetic `AuthContext`, bootstrap credential, second consumption, or passkey-shaped boolean is needed or permitted.

The frozen approval routes are sufficient for **approve, reject, and the current provider's bounded preference edit** once an opaque `approval_id` is available. The first route call can prepare and return HTTP 428, exactly like profile export/delete; the second call can execute with the passkey grant. No separate public prepare route is necessary for that interaction.

Two public reachability details are not defined by the accepted authority design and must not be guessed:

1. Production has no approval-list source and no persisted `ApprovalHandle -> memory proposal/version` resolver or delivery channel. A caller cannot currently obtain the frozen route's `appr_...` path value.
2. Explicit reapproval of a stale record needs a new guardian-supplied replacement proposal, but no frozen route or DTO creates that proposal. The existing memory PATCH edits lifecycle dates only; `ApprovalEditDecisionRequest` edits a pending approval and is not a reapproval-proposal creation contract.

Accordingly, the implementation can land authority capture first, then the complete in-process prepared action path. It must not claim browser-reachable end-to-end delivery until the opaque approval-handle delivery choice is accepted. It must not expose a raw memory-proposal UUID as public authority, reveal a stale body to obtain reapproval, or silently copy current consent onto an old row.

## Verified current production interfaces

All paths below are under `apps/core/src/tuntun_core/` unless otherwise stated.

### Frozen HTTP and DTO surface

- `api/route_contract.py` already freezes:
  - `POST /api/v1/approvals/{approval_id}/approve` with `ApprovalDecisionRequest` -> `ApprovalView`;
  - `POST /api/v1/approvals/{approval_id}/edit-approve` with `ApprovalEditDecisionRequest` -> `ApprovalView`;
  - `POST /api/v1/approvals/{approval_id}/reject` with `ApprovalDecisionRequest` -> `ApprovalView`.
- `api/owner_admin_dtos.py` defines `ApprovalHandle` as an opaque `appr_...` string. `ApprovalDecisionRequest` contains only required `idempotency_key`, required-nullable `step_up_grant_id`, and `desired_decision.confirmed=True`. `ApprovalEditDecisionRequest` contains the same binding fields plus `desired_edit.confirmed=True` and `replacement_summary` of at most 512 characters.
- `api/dtos.py` defines `StepUpRequiredView` with `display_text` of at most 256 characters. That field cannot carry an exact child preference value, because `PreferenceContent.value` permits 2,000 characters. Truncation or a digest-only confirmation would not constitute review of the final claim.
- `api/routes/owner_reads.py` registers only `GET /api/v1/approvals`. `bootstrap/owner_read_views.py` deliberately binds `approval_list_reader` and both memory readers to `owner_read_source_unavailable`. No approval decision routes are registered in `api/owner_app.py` today.
- The implemented profile route establishes the intended mutation pattern: a request with `step_up_grant_id=None` calls `MutationCoordinator.prepare` and returns 428; the same request with a real grant calls `MutationCoordinator.execute`.

### Mapper and coordinator

- `api/mutations.py` exposes:

  ```python
  class MutationCoordinator:
      async def prepare(
          self,
          context: OwnerRequestContext,
          intent: object,
          idempotency_key: UUID,
      ) -> PreparedMutation: ...

      async def execute(
          self,
          context: OwnerRequestContext,
          intent: object,
          idempotency_key: UUID,
          step_up_grant_id: UUID,
      ) -> ActionReceipt: ...
  ```

  It freezes an action proposal plus an encrypted short display, scopes idempotency to `(admin_session_id, idempotency_key)`, and calls `ActionMutationCoordinator.execute_in_uow` inside the same `AtomicMutationScope` used for the prepared record.

- The mapper protocol consumed by the coordinator is:

  ```python
  def intent_commitment(
      self,
      context: OwnerRequestContext,
      idempotency_key: UUID,
      intent: object,
  ) -> Commitment: ...

  async def map_in_uow(
      self,
      uow: object,
      context: OwnerRequestContext,
      intent: object,
      idempotency_key: UUID,
  ) -> MappedOwnerMutation: ...
  ```

- `api/profile_action_mapper.py::ProfileLifecycleActionMapper` is the production pattern to preserve: revalidate the owner in the caller UoW, load server state, create a new action proposal ID, create a guardian/owner admin `ProposalContext`, issue an admin source receipt, attach local provenance, and return `MappedOwnerMutation`.
- `bootstrap/owner_mutations.py` currently composes only `ProfileLifecycleActionMapper`. Add an exact-type dispatch mapper; do not replace or weaken the profile mapper. Profile export/delete continue to use their current intent types, resource scopes, result service, and WebAuthn path.

### Action and authentication path

- `packages/contracts/src/tuntun_contracts/actions.py::MemoryActionDraft` already closes the decision operations. For approve/edit/reject, `proposal_id_ref` and `expected_version` are mandatory, `decision` must match the action name, edited content is exclusive to edit-approve, and `resource_id == proposal_id_ref`.
- `services/actions/validator.py::ActionValidator.validate` sets `ActionBinding.subject_id = ProposalContext.actor_subject_id`.
- `services/actions/proposals.py::ActionProposalService._require_attestation_scope` requires the action proposal context subject and actor to be the same authenticated actor.
- `services/actions/executor.py::ActionMutationCoordinator.execute_in_uow(uow, proposal_id, grant_id)` reloads the action proposal, consumes the grant against its **entire** binding, reloads current proposal authority, executes the provider, stores the receipt, marks the action executed, and appends receipt audit before the caller commits.
- `services/auth/local.py::LocalAuthenticationService.consume_in_uow` consumes once. `require_consumed_context_in_uow` reloads the real consumed grant and returns an `AuthContext`; it does not itself enforce maximum post-consumption age.
- `services/auth/owner_passkeys.py::ProductionOwnerPasskeyAuthService` already implements:

  ```python
  async def create_passkey_options(
      self,
      request: BoundActionRequest,
      context: OwnerRequestContext,
  ) -> PasskeyOptionsView: ...

  async def verify_passkey_assertion(
      self,
      request: BoundPasskeyAssertionRequest,
      context: OwnerRequestContext,
  ) -> StepUpGrantView: ...
  ```

  The verified ceremony inserts a real `authentication_grants` row with `assurance='passkey_verified'`, `assurance_source='passkey'`, the exact prepared action binding, and the current owner subject generation.

- Current time bounds are consistent at 120 seconds:
  - `owner_passkeys.py::_CEREMONY_SECONDS = 120` controls WebAuthn challenge and passkey-grant expiry;
  - `services/auth/local.py::_GRANT_SECONDS = 120` controls ordinary local grant expiry;
  - `services/identity/enrollment.py::_FRESH_OWNER_PASSKEY_SECONDS = 120` and `ConsentService._require_passkey` both reject a consumed passkey context older than 120 seconds or from the future.

  Child memory must use the same closed rule: `0 <= clock.now() - auth.consumed_at <= timedelta(seconds=120)`. Keep the child-memory constant local or introduce one shared named constant in the auth package; do not import a private underscore constant across modules.

### Memory proposal path

- `services/providers/proposal_staging.py::AssistantProposalStager.stage` is the real production entry. It verifies the provider response receipt, obtains a mapper over the current profile, calls `LocalMemoryProposalService.stage_in_uow`, and commits once.
- The current provider output supports `RememberPreferenceIntent` and `ForgetMemoryIntent`. The current-turn resolver rejects stored-memory references, so the production child path can currently stage only a new preference. `_audience_for_profile_class` maps K2/N1 to `guardian_child`; the provider cannot select a broader audience.
- `adapters/sqlcipher/local_memory.py::LocalMemoryProposalService.stage_in_uow` persists the draft but no child authority snapshot. `decide` opens and commits its own transaction and assumes `auth.subject_id == memory draft subject` and action proposal ID == memory proposal ID.
- `services/identity/consent.py::ConsentService.require_current_in_uow(uow, child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now) -> ConsentReceipt` verifies the latest HMAC-valid receipt and exact current guardian ID/generation.
- `bootstrap/action_memory.py::build_sqlcipher_action_memory_runtime` constructs the memory service and has `identity_services.consents`, the action commitment key, the action authentication service, the receipt factory, and the unsealed provider registry available. This is the correct composition point.
- The inspected migration head is `0018_owner_backup_page_index.py`; the first new migration is therefore `0019_...` if the head has not changed when implementation begins.

## Exact identity and identifier mapping

There are two proposal IDs and two actor/target identities. They must never be collapsed:

| Value | Exact meaning |
|---|---|
| `MemoryProposalDraft.proposal_id` | Memory proposal ID captured from the assistant turn. |
| `MemoryActionDraft.proposal_id_ref` | The same memory proposal ID. |
| `MemoryActionDraft.resource_id` | The same memory proposal ID for approve/edit/reject. |
| `MemoryActionDraft.proposal_id` | A new guardian admin **action proposal ID**. |
| `ActionBinding.proposal_id` | The action proposal ID, never the memory proposal ID. |
| `ActionBinding.subject_id` | The authenticated current guardian/owner actor. |
| `MemoryActionDraft.subject_id` | The child target. |
| action `ProposalContext.subject_id` / `actor_subject_id` | Both the guardian actor, as required by action provenance. |
| original memory proposal context subject/actor | Both the child current-turn identity. |

The public request must carry only the opaque `approval_id`, the closed decision/edit fields, idempotency key, and optional grant. Child ID, guardian ID, consent receipt ID, authority generations, proposal UUIDs, result memory ID, policy version, and source receipts remain server-loaded.

## Persisted child proposal authority

Implement the independently reviewable first increment before the prepared action path. It is useful foundation but is **not** an end-to-end feature.

Add a forward migration after the actual head with a one-to-one, versioned child proposal authority row. A suitable closed schema is:

```text
memory_proposal_authorities
  memory_proposal_id             FK memory_proposals(proposal_id)
  memory_proposal_version        positive integer
  household_id                   FK households
  child_subject_id               FK subjects
  child_profile_authority_generation positive integer
  guardian_subject_id            FK subjects
  guardian_generation            positive integer
  consent_receipt_id              FK consent_receipts
  consent_policy_version          bounded text
  consent_disclosure_version      bounded text
  proposal_authority_key_id       bounded text
  proposal_authority_hmac         32-byte blob
  created_at                      canonical UTC
  PRIMARY KEY(memory_proposal_id, memory_proposal_version)
```

The HMAC purpose is `memory.child-proposal-authority.v1`; its canonical payload includes the complete canonical memory draft plus every authority column above. Database checks require all-or-none child fields, `guardian_child` audience, preference kind for the current production provider slice, and exact proposal household/child/version correspondence. Adult proposals have no row in this table.

Change `LocalMemoryProposalService.__init__` to receive `child_memory_consents: ConsentService` and a purpose-separated private commitment service. In `stage_in_uow`:

1. Load the active scoped profile in the supplied UoW.
2. Preserve the existing adult path unchanged.
3. For K2/N1, require a create preference with audience `guardian_child`; reject working memory, delete/replace from the current-turn source, `subject_private`, `household_adults`, and provider-selected widening.
4. Call `ConsentService.require_current_in_uow` and require receipt guardian/actor/generation equal the profile's exact guardian snapshot.
5. Persist proposal and authority together.
6. On idempotent retry, load both rows and compare the entire draft and authority commitment. A repeated provider idempotency key may not rebind to a newer consent, guardian, or profile generation.

The first increment's tests stop at verified persistence/idempotency and explicitly state that approval, record creation, and child reads remain unavailable.

## Minimal prepared-review contract for current proposals

The decision routes can reuse the frozen request models. The current provider slice produces only preference creates, so `ApprovalEditDecisionRequest.desired_edit.replacement_summary` can be mapped, without truncation, to the exact replacement `PreferenceContent.value`; category, key, and strength remain the frozen proposal values. This is intentionally bounded to 512 characters because that is the current wire contract. Do not claim general `MemoryContent` edit support.

The 428 response needs one additive structured review model because the 256-character `display_text` is not the claim. Add a dedicated response, while keeping `display_text` as a short safe heading:

```python
class ChildPreferenceApprovalReviewView(OwnerApiModel):
    approval_id: ApprovalHandle
    proposal_version: Annotated[int, Field(ge=1)]
    operation: Literal["create"]
    child_profile_id: UUID
    content: PreferenceMemoryContentView
    audience: Literal["guardian_child"]
    sensitivity: Literal["personal"]
    expires_at: AwareDatetime


class MemoryApprovalStepUpRequiredView(StepUpRequiredView):
    required_assurance: Literal["passkey_verified"]
    review: ChildPreferenceApprovalReviewView
```

This response contains the complete final preference claim, including an edited value when applicable. It contains no consent receipt, guardian generation, authority UUID, action proposal UUID, memory proposal UUID, or stale stored body. The route must revalidate the model immediately before serializing it.

Do not enlarge `display_text` or store plaintext claim text in `prepared_mutations`. Extend the generic mapper/coordinator projection with a typed optional prepared review:

```python
type OwnerPreparedReview = ChildPreferenceApprovalReviewView

@dataclass(frozen=True, slots=True)
class MappedOwnerMutation:
    ...
    prepared_review: OwnerPreparedReview | None = None

@dataclass(frozen=True, slots=True)
class PreparedMutation:
    ...
    prepared_review: OwnerPreparedReview | None = None
```

On an idempotent prepare retry, re-project the review from the frozen action proposal plus the persisted frozen memory proposal/authority. Add this exact mapper seam rather than attempting to squeeze content into the existing encrypted display:

```python
async def review_in_uow(
    self,
    uow: object,
    context: OwnerRequestContext,
    intent: object,
    proposal: ValidatedActionProposal,
) -> OwnerPreparedReview | None: ...
```

Profile mapping returns `None`; memory mapping returns the exact review after checking its commitment against the frozen action. This avoids a second large prepared plaintext/ciphertext column while keeping retry output deterministic. If review regeneration from frozen rows cannot be made exact, use a separate encrypted review envelope with a bound of at least the canonical maximum claim size; never relax the short display validator and never truncate.

## Opaque approval target and unresolved delivery

The mapper must not accept a raw proposal UUID from the route. The required internal boundary is:

```python
@dataclass(frozen=True, slots=True)
class ResolvedMemoryApprovalTarget:
    memory_proposal_id: UUID
    memory_proposal_version: int


class MemoryApprovalTargetResolver(Protocol):
    async def resolve_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        context: OwnerRequestContext,
        approval_id: str,
    ) -> ResolvedMemoryApprovalTarget: ...
```

A production resolver must map a random opaque `appr_...` token (prefer storing only a keyed digest) to one exact proposal/version, then enforce household and current-guardian scope in the same UoW. Possession of the token is a locator, not authorization.

The accepted authority design requires a bounded prepare/execute entry but does not specify who mints this handle, where it is persisted, or how it reaches the owner without the absent approval list. Those are public product/reachability decisions. Implementing an opaque locator table and returning a handle internally from `AssistantProposalStager` is safe preparation, but shipping a browser route still needs an accepted delivery channel (for example a separately accepted owner notification or real approval-list source). Do not substitute the memory proposal UUID, a deterministic guessable token, or a client-supplied child UUID.

## Exact decision mapper

Add closed internal intents in `api/memory_action_mapper.py`:

```python
class MemoryApproveIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    action_name: Literal["memory.approve"] = "memory.approve"
    approval_id: ApprovalHandle
    confirmed: Literal[True]


class MemoryEditApproveIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    action_name: Literal["memory.edit_approve"] = "memory.edit_approve"
    approval_id: ApprovalHandle
    confirmed: Literal[True]
    replacement_value: Annotated[str, Field(min_length=1, max_length=512)]


class MemoryRejectIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    action_name: Literal["memory.reject"] = "memory.reject"
    approval_id: ApprovalHandle
    confirmed: Literal[True]
```

The route constructs these exact types from the path and existing DTO. `MemoryDecisionActionMapper` implements the existing mapper methods plus `review_in_uow`. It performs, in order:

1. Exact owner context and clock checks identical to `ProfileLifecycleActionMapper`.
2. Resolve opaque approval handle to the exact memory proposal/version.
3. Lock/reload pending memory proposal and child authority; reject expiry or mismatch.
4. Load the current child profile and require `principal.subject_id == profile.guardian_id`, exact guardian generation, active child, and same household.
5. Call `ConsentService.require_current_in_uow` and require the exact frozen receipt ID; a newer receipt does not rebind the proposal.
6. For edit-approve, create final `PreferenceContent` by replacing only `value`; approve uses the original content; reject has no final/result content.
7. Generate a new result memory UUID at preparation for approve/edit, so record identity is action-bound rather than generated during execution.
8. Build the exact child evidence and canonical parameter commitment below.
9. Generate a distinct action proposal UUID and an admin turn UUID; set `resource_id=proposal_id_ref=memory proposal ID`, `subject_id=child ID`, and five-minute expiry bounded by the memory proposal and admin session.
10. Create `ProposalContext(household_id=..., subject_id=guardian_id, actor_subject_id=guardian_id, session_id=admin_session_id, turn_id=admin_turn_id)`, issue the admin source receipt, and attach local provenance.

Add an exact-type `OwnerMutationMapper` dispatcher in `bootstrap/owner_mutations.py`: profile intent types delegate to the unchanged `ProfileLifecycleActionMapper`; the three memory intent types delegate to `MemoryDecisionActionMapper`; all other types fail closed. Both `intent_commitment` and `map_in_uow` dispatch by `type(...)`, never by a caller string.

## Closed action evidence and canonical parameters

Add one optional closed nested field to `MemoryActionDraft` rather than an open dictionary:

```python
class ChildMemoryDecisionEvidence(ContractModel):
    child_profile_authority_generation: Annotated[int, Field(ge=1)]
    guardian_subject_id: UUID
    guardian_generation: Annotated[int, Field(ge=1)]
    consent_receipt_id: UUID
    proposal_authority_commitment: Commitment
    result_memory_id: UUID | None


class MemoryActionDraft(ActionDraftBase):
    ...
    child_decision_evidence: ChildMemoryDecisionEvidence | None = None
```

For the current child slice, evidence is mandatory for approve/edit/reject; result memory ID is mandatory exactly for approve/edit and absent for reject. Adult-self decision drafts retain `None`. Runtime service checks, not caller data, decide whether the subject is a child.

Define one shared pure function in `services/actions/parameter_binding.py` and use it in mapper and execution:

```python
def child_memory_decision_parameters(
    *,
    draft: MemoryActionDraft,
    memory_proposal: MemoryProposalDraft,
    final_content: PreferenceContent | None,
) -> dict[str, object]: ...
```

Its exact canonical keys are:

```text
action_name
child_profile_authority_generation
child_subject_id
consent_receipt_id
decision
edited_content
expected_memory_version
final_audience
final_content
final_sensitivity
guardian_generation
guardian_subject_id
memory_proposal_id
memory_proposal_version
operation
proposal_authority_commitment
result_memory_id
target_memory_id
```

UUIDs are canonical strings; commitments and content use `model_dump(mode="json")`; absent values are explicit `None`. `expected_memory_version` and `target_memory_id` are `None` for the current create slice. Reject binds the original proposal authority but sets `edited_content`, `final_content`, `final_audience`, `final_sensitivity`, and `result_memory_id` to `None`. The action binding separately commits action proposal ID, policy version, admin session/turn, resource scope, and actor.

Do not reuse the current `_decision_parameter_commitment`, which returns the assistant claim commitment for unedited approval and assumes the child is the actor.

## Local provider and in-UoW decision service

Add `services/actions/providers/memory.py` following `providers/timer.py`:

```python
class MemoryLocalActionProvider:
    provider_name = "memory"
    action_names = frozenset({
        "memory.approve",
        "memory.edit_approve",
        "memory.reject",
    })

    async def execute_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt: ...
```

It reparses the exact validated proposal, requires the action set above and `resource_scope == f"memory:{draft.proposal_id_ref}"`, maps to a typed child decision command, calls the service, and returns `ProductionActionReceiptFactory.executed(proposal, provider_name="memory")`. It does not consume a grant, commit, open a new UoW, or write audit/receipt/action status itself.

Extract the current decision transaction body into:

```python
async def decide_in_uow(
    self,
    uow: AsyncUnitOfWorkProtocol,
    command: DecideMemoryProposal,
    auth: AuthContext,
    *,
    action: ValidatedActionProposal | None = None,
) -> MemoryProposal: ...
```

`decide` becomes a transaction-owning wrapper for adult-self decisions only. If the loaded subject is K2/N1, `action` is mandatory and the child branch performs all of the following before reading/writing record body:

- reload `auth` through `LocalAuthenticationService.require_consumed_context_in_uow(uow, auth.grant_id, action.binding)` and require exact equality;
- require non-null grant, `PASSKEY_VERIFIED`, `assurance_source == "passkey"`, guardian subject equality, and the 120-second nonfuture age bound;
- require action binding proposal ID equals the new action proposal ID, resource ID equals the memory proposal ID, and binding subject equals guardian while draft subject equals child;
- lock the pending memory proposal and exact proposal version;
- reload the persisted child authority and compare its HMAC, child/profile generation, guardian/generation, consent receipt, and proposal fields to action evidence;
- reload current child and current HMAC-valid consent; require the receipt ID remains the frozen ID;
- reconstruct final preference and call `ActionParameterBindingVerifier.require(... actor_id=guardian_id, parameters=child_memory_decision_parameters(...))`;
- require the prepared result memory ID for create is unused;
- for approve/edit, insert the record using the prepared result ID and append immutable per-record-version authority history containing memory proposal/version, action proposal ID, grant ID, final claim commitment, consent/guardian/profile snapshot, and action policy version;
- for reject, write no record/history;
- atomically transition the memory proposal using the consumed guardian ID/grant ID.

Adult owner/adult self decisions keep the current actor==subject behavior and existing repository compatibility. Add an explicit child guard to the old direct `decide`/repository paths so a hand-built `AuthContext` cannot bypass the action path.

Register `MemoryLocalActionProvider` in `build_sqlcipher_action_memory_runtime` immediately after constructing the memory services and before any later call can seal `ActionProviderRegistry`. The same registry object is already held by `ActionExecutor`, so no executor rebuild is required. Pass `identity_services.authentication`, `identity_services.consents`, the parameter verifier, authority commitment service, and receipt factory explicitly.

## Route and composition without breaking profiles

Add `api/approval_mutations.py` with a closed `OwnerApprovalMutationPorts` containing the shared coordinator and a terminal `ApprovalView` projector. Add `api/routes/approvals.py` that registers the three already-frozen routes. It must:

- parse exact JSON with duplicate-field rejection and exact `Idempotency-Key` agreement, as profile routes do;
- infer the action from the route, not a request field;
- on null grant, require `PreparedMutation.prepared_review` is the exact child preference review and return `MemoryApprovalStepUpRequiredView` with HTTP 428 and `Cache-Control: no-store`;
- on a supplied grant, execute and validate the exact action receipt, then project `ApprovalView` from frozen proposal state without returning authority fields or record content;
- map stale proposal/guardian/consent/target state to a generic 409 and authorization failures to a generic 403.

Extend `OwnerAppDependencies` with `approval_mutations` and register these routes. Extend `OwnerProfileMutationRuntime` (or rename it compatibly to `OwnerMutationRuntime`) to return both existing `profile_mutations` and new `approval_mutations`. Continue to use the one `ProductionOwnerPasskeyAuthService` instance for login, proof verification, step-up, credentials, mutation authority, and reads.

The action policy currently declares memory approval at PIN. Do not globally raise adult memory actions. The child route advertises only passkey, the production WebAuthn port issues the grant, and `decide_in_uow` independently enforces exact passkey source/freshness. A PIN or recovery grant may satisfy the generic policy floor but must fail the child service boundary.

## Real in-process verification path

Add one integration test beside `tests/integration/storage/test_owner_profile_mutations.py`, using its production fixtures and helper assertions. Only the external authenticator ceremony is simulated with an ephemeral P-256 fixture key; all services, challenge verification, SQL rows, grant consumption, coordinator logic, provider logic, and commits are real.

The positive path is:

1. Create a disposable migrated SQLCipher database at the new head.
2. Seed an owner passkey using the existing production-passkey fixture helpers; seed the real admin session and WebAuthn session authority.
3. Create a K2/N1 child with the owner as current guardian and grant a real HMAC-valid `CHILD_DURABLE_MEMORY` consent receipt through the identity service.
4. Build `Task1IdentityContainer`, `ActionMemoryRuntime`, install `MemoryLocalActionProvider`, and build the extended owner mutation runtime.
5. Persist a real provider response receipt, construct a validated assistant turn with `RememberPreferenceIntent`, and call actual `AssistantProposalStager.stage`.
6. Assert the memory proposal and child authority row were committed together and capture the actual opaque approval locator once the accepted locator implementation exists.
7. Call `MutationCoordinator.prepare` through `MemoryDecisionActionMapper`; assert:
   - action proposal ID differs from memory proposal ID;
   - binding subject is owner/guardian and draft subject is child;
   - resource ID and `proposal_id_ref` equal memory proposal ID;
   - exact structured review contains the complete preference value;
   - authority identifiers do not appear in the public review.
8. Call real `ProductionOwnerPasskeyAuthService.create_passkey_options(BoundActionRequest(...), context)`.
9. Sign the returned challenge with the fixture P-256 credential and call real `verify_passkey_assertion(BoundPasskeyAssertionRequest(...), context)`; assert a DB `authentication_grants` row exists with the exact action binding, passkey assurance/source, and unconsumed state.
10. Call `MutationCoordinator.execute(..., grant.step_up_grant_id)`. This must traverse `ActionMutationCoordinator.execute_in_uow` -> `ActionExecutor.prepare_in_uow` -> `MemoryLocalActionProvider.execute_in_uow` -> `LocalMemoryProposalService.decide_in_uow`.
11. Assert one commit produced: consumed grant, approved memory proposal, memory record with prepared result ID, immutable version authority, action receipt, executed action proposal, executed prepared mutation, and audit entry.
12. Assert coordinator replay with the same idempotency key/grant returns the exact stored receipt and creates no second record/history row.

Required negative/race coverage includes reject, bounded preference edit, PIN, recovery, child-self actor, another adult, swapped action-vs-memory proposal IDs, modified authority commitment, stale consent replacement, guardian generation change, proposal expiry/version race, pre-used result memory ID, HMAC corruption, and action parameter substitution. Inject a fault after grant consumption but before memory decision completion and assert transaction rollback leaves the grant unconsumed, both proposals pending, and no record/history/receipt/audit transition.

Do not use a fake authentication service, fake consumed context, direct SQL grant insertion in this end-to-end test, `bootstrap_credential`, direct `LocalMemoryProposalService.decide`, or direct repository create as the success path.

## Reapproval: exact blocker, not an invitation to disclose

Reapproval must create a new memory proposal/version with newly captured authority and a guardian-supplied replacement claim. It then uses the identical decision mapper/provider path. It must never mutate old authority or make the stale row readable merely because consent is now current.

The current frozen surface cannot express this safely:

- `ApprovalEditDecisionRequest` edits an existing pending approval; it does not select a stale memory record or provide a complete new preference claim.
- `MemoryEditRequest` only carries `review_at` and `expires_at`.
- production memory list/detail and approval list sources are unavailable, so neither a memory handle nor approval handle is discoverable there.
- the accepted authority design says to add a trusted guardian-origin replacement staging entry but does not choose its public route, opaque target token, or delivery source.

The smallest safe future contract is a separate guardian replacement-proposal preparation request that accepts an opaque stale-record/reapproval token plus a complete closed replacement preference claim, never a raw UUID and never omitted fields copied from the hidden old body. That route and token delivery require explicit product acceptance. Until then, implement the internal `stage_reapproval_in_uow` service and tests only after its caller contract is decided; keep legacy/stale rows unreadable.

## Implementation order and completion claims

1. Land migration, child authority model/repository, and actual stager capture/idempotency tests. Claim only “child proposal authority is captured.”
2. Add closed action evidence/parameter function, `decide_in_uow`, repository bypass guards, immutable record-version authority, and memory local provider.
3. Add the dispatch mapper, typed exact prepared review, and preserve all profile mapper/runtime tests.
4. Add approval decision routes using the already-frozen route names and current DTOs; wire real WebAuthn step-up.
5. Run the full in-process transaction test and rollback/race matrix.
6. Separately obtain acceptance for opaque approval-handle issuance/delivery and for the reapproval proposal route. Only after the first is wired can the ordinary approve/edit/reject flow be called browser-reachable. Only after the second can stale-record reapproval be called delivered.

The completion gate is not a unit test around `decide_in_uow`; it is the verified provider receipt -> production stager -> frozen authority -> prepared guardian action -> real WebAuthn grant row -> coordinator -> local provider -> atomic decision/record/history/receipt path, with no raw public UUID authority and no disclosure of a stale body.
