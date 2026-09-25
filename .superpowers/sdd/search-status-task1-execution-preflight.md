# Search Status Task 1 source-only execution preflight

2026-09-22. Bounded source-only preflight for the Task 1 contract increment in `search-status-plan-draft.md`. This report authorizes no implementation, test, import, schema generation, Python/SQL/Node/Git/install/network/listener/browser/live/device/credential action. It does not edit or supersede the design or plan.

## Result

**Conditionally ready for root to release the Task 1 source lane after one small plan correction and the existing ownership handoff.** The current source gives a real behavioral-RED start: the `unavailable` citation literal is absent from the existing enum, and session-scope fields are absent from the existing closed `SearchActionDraft`. No missing module or missing status helper should be counted as RED; Task 1 explicitly creates its local helper and adds the one missing action-contract import.

Task 1 is a small contract-correctness increment only. It does not implement or approve retained audit lineage, a decision-audit producer, owner cross-adult action authority, a status producer/reader, UI support, generated artifacts, or complete Search Status. Gate B remains unapproved and blocks Task 4/complete delivery, but it does not block the bounded Task 1 source/test work.

Before implementation, root should correct or explicitly adjudicate one contradiction: the Task 1 prose requires a **positive** `expected_context_revision`, but the proposed declaration is plain `int | None` and the supplied shape predicate checks only presence. The bounded correction is to constrain the field with `Field(ge=1)` (for example `Annotated[int | None, Field(ge=1)] = None`) or add an equivalent validator. This is not a new product-authority choice; it preserves the design's stale-session fence.

Task 1 is not independently production-releasable. The design requires the enum/scope changes to land coherently with generated schemas/OpenAPI/client fixtures and localized UI mapping. The plan intentionally defers those artifacts and consumers to Task 11, so an implementation may be staged in the owned worktree but must not be represented as a complete or shippable Search Status slice.

## Controlling inputs and exact current hashes

All requested design lines were read (1–180). The plan's Global Constraints, Gates A–E, dependency order, exact Task 1 and Task 11 generated-artifact handoff were read. The approved planning review, including corrected M1, was read in full (1–68).

| Path | SHA-256 | Role |
| --- | --- | --- |
| `.superpowers/sdd/search-status-design-draft.md` | `847c260f0836bc82f12563fe408b1b207fa902e5626b0e167d452c108353089b` | Governing source-connected design |
| `.superpowers/sdd/search-status-plan-draft.md` | `3cca7b0de7d2541240e6b4114ff40922f8c23f7646f05b2fc0e4b82f7f6b398a` | Corrected plan draft; Task 1 at lines 57–124 |
| `.superpowers/sdd/search-status-final-plan-review.md` | `a5fc520132dfb6457b042df9d00a64b269401a87754b203c0f74ff89d69f15c1` | Approved gated-draft review; M1 resolved |

The plan hash matches the review addendum's revised hash. The design hash matches its review inventory. The review report's own hash is recorded here as current source state.

## Exact Task 1 source/test ownership inventory

These are the only Task 1 implementation/test files named by the plan. Root must explicitly release this lane from the active approval-reader author before any edit, including contract-only edits whose later generation touches shared artifacts.

| Planned disposition | Path | SHA-256 | Current relevant state |
| --- | --- | --- | --- |
| modify | `packages/contracts/src/tuntun_contracts/search.py` | `c66b38267b75db9e6cd5a40f55337022e80db5269c1db786f401c3d2f95f1883` | `SearchStatusV1.citation_status` has exactly four literals: `not_started`, `validated`, `rejected`, `partial`; costs are nonnullable nonnegative integers; positive validity and offline/no-web checks already exist. |
| modify | `packages/contracts/src/tuntun_contracts/actions.py` | `192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f` | `SearchActionDraft` is closed, binds resource to exact subject, has profile/experimental shape validation, and has no scope/session fields. |
| inspect/modify only if an API-local assertion or annotation is genuinely needed | `apps/core/src/tuntun_core/api/search_dtos.py` | `787392a3e5270c786ce91f055c6eaac0a1c305465f5c80f140bc730674e6ef56` | API `SearchStatusV1` subclasses the contract model and only narrows nested `mode`; the enum extension inherits automatically. No session action DTO exists here today. Avoid a no-op edit. |
| test | `tests/contract/search/test_search_contracts.py` | `196d6faf5ee55eebd4dc52d608f93a39a73169b42687a84aecb2d40d7ea8c964` | Imports `Any`, `UTC`, `datetime`, `timedelta`, `UUID`, `ValidationError`, and contract `SearchStatusV1`; it has exact status field/schema-firewall checks but no status payload factory and no `SearchActionDraft` import. |
| test | `tests/contract/api/test_search_openapi.py` | `a5f7e144607d4ca3a8ab6cbdeeb3bd63dab1063ab3b8ae47618895dc137a3b70` | Imports API `SearchStatusV1`, route registry, and offline OpenAPI renderer; asserts the exact status fields, content firewall, authenticated GET registration, and response DTO name. |

Constrained Task 1 ownership means no edit to lifecycle, SQL, bootstrap, audit, action provider/consumer, UI, generated, fixture, or live-composition files. The session fields remain contract shape only until Task 6 supplies the self-subject preparation/consumption authority and actual context-session checks.

## Verified behavioral-RED starting point

The corrected M1 instructions are source-valid:

- `tests/contract/search/test_search_contracts.py` already imports every symbol used by the supplied `status_payload()` helper: `Any`, `UTC`, `datetime`, `timedelta`, and `SearchStatusV1`.
- There is no existing status factory/helper in that module. The helper must be added before the new assertion and its baseline must validate before changing only `citation_status` to `unavailable`.
- The existing contract import list does **not** include `SearchActionDraft`; add `from tuntun_contracts.actions import SearchActionDraft` (or an equivalent explicit import) before adding action-shape tests. That intentional import edit is setup, not RED.
- The enum RED is semantic: current `SearchStatusV1.model_json_schema()["properties"]["citation_status"]["enum"]` lacks `unavailable`.
- The session-scope RED is semantic: current closed `SearchActionDraft` has no `scope`, `target_context_session_id`, or `expected_context_revision`. A valid session-scope payload will therefore fail on the absent closed shape until the contract is extended.
- Preserve a valid preexisting profile payload as a compatibility oracle: `search.profile_mode.change`, exact subject resource, positive `expected_profile_version`, `mode="no_web"`, no web-consent receipt. After the change it must canonicalize to explicit/default profile scope and reject either session target field on profile scope.
- Add a positive-revision boundary assertion once root corrects the plan: revision `0` and negative values must fail independently of the presence truth table.
- Experimental drafts must reject all session-scope fields; resource remains the exact subject; controlled profile/session mode still requires the existing web-consent receipt while no-web does not.

The authorized future Task 1 command, from repository root, is exactly:

```text
.venv/bin/python -m pytest tests/contract/search/test_search_contracts.py -q -m "not live_cloud and not reachy_hardware"
```

Expected first RED: the new enum/session assertions fail against present contract behavior. Missing helper/import, collection error, dependency error, or invalid baseline payload is not an acceptable RED. No command was run by this preflight.

## Concrete existing consumers inspected, not owned by Task 1

| Path | SHA-256 | Verified dependency |
| --- | --- | --- |
| `packages/contracts/src/tuntun_contracts/__init__.py` | `b7a6884dc1f680df68269fef589e3496fc17d412c8810f215c8d7fb540e7fe38` | Re-exports `SearchActionDraft`; no export addition is needed. |
| `apps/core/src/tuntun_core/services/actions/proposals.py` | `8dcc5079e2b53fa053ca3bf905bce77e8aa885aa16e9c6ffff682118a77a9f8c` | Treats `SearchActionDraft` as subject-targeted approval evidence and reads `subject_id`; it does not consume or authorize session scope. Task 6 must add the real consumer. |
| `apps/core/src/tuntun_core/services/actions/provider_registry.py` | `c2eb4e45c07370e2784ef6a13b0e6738a70bb3f122ff6f1f2ea3a8d81e348521` | Registers the existing high-risk action name; Task 1 adds no new action/permission. |
| `apps/core/src/tuntun_core/api/owner_approval_projection.py` | `88bcbe2446f28ddb4a4abc93ae74343825062edba6530df84a6dbb286a5e0961` | Knows the existing action name only; no session authority is derived here. |
| `apps/core/src/tuntun_core/api/owner_reads.py` | `3fe88c25af20b728dcd8f06188097837fdb6f1da5258e72b67b93ecfb0d35eeb` | `SearchStatusReader` returns the API-layer subtype; no citation-state branching. |
| `apps/core/src/tuntun_core/api/routes/search.py` | `9deb383769378227ee0ff5a41363392b0262d51559f49dce151ca9a4a4ed2858` | Existing authenticated GET keeps exact-type/owner-read enforcement. |
| `apps/core/src/tuntun_core/api/route_contract.py` | `2e0cb9e7df20f605633d862db8a136ee284f37a0d72e00b61480ff2f5c3e8f76` | Registers `GET /search/status` as `SearchStatusV1`; registration semantics do not change. |
| `apps/admin/src/api/owner-console-client.ts` | `6f019de79445be4ca8013bb01d9705bac17c4f3a49664053813349cc3e14737c` | Runtime `searchCitationStates` currently accepts only the four old values, so it will reject `unavailable` until Task 11. |
| `apps/admin/src/app.tsx` | `fbdd9819e65c089e2b60148def75fb0160df32a1476fceac7ba12d5e722692ed` | Citation label switch has only the four old values; localized `unavailable` rendering belongs to Task 11. |
| `tests/contract/test_v1_types_and_ports.py` | `600f7795d73915576f830603ae3a33e04a11d3af95d1b1281a74a91d8583578f` | Already has valid profile action payloads and profile-shape negative coverage; useful later regression coverage, but not Task 1's named test owner. |
| `tests/contract/test_v1_fixtures.py` | `69ce9fbeb4d76b46045f54b1a7566d73b961a593ff1eca23911a7c34d5339074` | Enforces generated fixture equality. Adding default scope fields changes the serialized `SearchActionDraft` fixture and must be reconciled in the Task 11 generation gate, not hand-edited in Task 1. |

No existing concrete consumer grants session-target authority merely because the fields exist. That separation is required: Task 1 closes public shape; Task 6 supplies the same-subject active-session selector, fresh-passkey binding and stale-session revalidation.

## Installed local command paths (existence only)

Filesystem inspection, without executing a runtime, found:

- `.venv/bin/python` is a symlink to `/Users/smishra9/.local/share/uv/python/cpython-3.12-macos-aarch64-none/bin/python3.12`.
- `.venv/bin/pytest` exists and is executable, but the plan correctly invokes pytest through `.venv/bin/python -m pytest`.
- Deferred Task 11 paths also exist: `node_modules/vitest/vitest.mjs`, `node_modules/typescript/bin/tsc`, and `apps/admin/node_modules/openapi-typescript/bin/cli.js`.

Existence does not prove runtime success. Do not install, sync, replace links, use package-manager fallback, or run `.superpowers/sdd/backup-view-local-tools.mjs`.

## Downstream generated artifacts deliberately deferred to Task 11

Task 1 must not hand-edit or regenerate these. Their current hashes provide a drift baseline:

| Path | SHA-256 | Expected later impact |
| --- | --- | --- |
| `schemas/search/v1/search-status-v1.schema.json` | `d4e1bbdb4e8229dab3cd8cf2b01db95fc69ffe30dac707d3d8dce4e21460318f` | Add `unavailable` enum literal. |
| `packages/contracts/schema/v1/contracts.schema.json` | `de06f6a79a738ae7c57d363350a5ebb62b0188a33ec0842b472dd1e6e9a10989` | Carry both status enum and action scope fields. |
| `packages/contracts/openapi/admin-v1.yaml` | `3ba50773523ea143617d7b67711c46a9ae116eec6dc1a19b6a9c3271a9bac11f` | Carry API status/action contract changes when the relevant routes are integrated. |
| `apps/admin/src/api/generated/admin-v1.ts` | `6f54d97acf7915d2ad1e756fc78c80e02a07327c13dd2f5e9fc28f3e3a42e3e6` | Regenerated exact client types. |
| `packages/contracts/fixtures/v1/actions.json` | `3e05b88da15023fcbeac15f8423001e9666388d55a4bdd3329c4648708592e81` | Canonical `SearchActionDraft` gains default profile scope and null session fields. This fixture is a generated downstream artifact even though Task 11's file list does not name it explicitly. |

`packages/contracts/fixtures/v1/search.json` is currently `96a11eba022708cc4a4a3cb9881b0d2a44137d0c78d8a8b78c2e0cdfd23e9721`; its example value remains `not_started`, so the enum-only source change does not necessarily alter this fixture. Generator/check output, not manual expectation, decides later.

The plan's Task 11 command list names schema/OpenAPI/TypeScript generation but omits `scripts/generate_contract_fixtures.py --write`, even though the `SearchActionDraft` default-field extension changes `packages/contracts/fixtures/v1/actions.json` and fixture-equality tests compare it to generated output. Root should add that exact offline fixture-generation/check step to Task 11 or explicitly assign the generated fixture update there. This is a staging-plan completeness correction, not permission to generate it in Task 1.

## Gates and release statement

- **Gate A / ownership:** blocking until root explicitly releases the contract/test lane from the active approval-reader author. No concurrent shared-generation work.
- **Task 1 plan correction:** blocking until root records the positive revision constraint; otherwise zero/negative session revisions can pass the supplied truth table.
- **Generated fixture handoff:** not a Task 1 implementation blocker if the branch deliberately defers all generated outputs, but it must be added to Task 11 before whole-plan verification/release.
- **Gate B:** unchanged and unapproved. It is irrelevant to implementing the two small Task 1 shape corrections but blocks the retained decision-audit writer and any claim of complete Search Status.
- **No new authority issue:** the inspected shape keeps the existing high-risk action name, exact subject resource and self-subject design. Owner cross-adult preference, admin-session substitution and audit-lineage adoption remain prohibited.
- **No full-delivery claim:** Task 1 alone produces neither a working status read nor a usable preference command, and the old admin client cannot accept/render `unavailable` until Task 11.

Subject to Gate A and the positive-revision correction, the bounded Task 1 source/test increment has a concrete, non-setup RED and is ready for root scheduling.

## Addendum: legacy `SearchActionDraft` canonical compatibility trace

Root subsequently confirmed the intended positive `Field(ge=1)` pattern and generated-fixture ownership, without changing the plan or releasing implementation. This addendum investigates only whether adding default `scope="profile"` and null session fields to the existing V1 draft breaks retained action evidence.

### Verdict

**Yes, any retained encrypted `ValidatedActionProposal` whose draft is an old canonical `SearchActionDraft` will fail to open under the proposed same-version model extension.** The stored AEAD envelope preserves and authenticates the original bytes, but it has no contract-shape version dispatch. After decryption, strict parsing injects the new defaults; the mandatory canonical comparison then compares the new expanded serialization to the old plaintext and rejects it as `action_proposal_envelope_invalid`. Even if that first comparison were relaxed, the independently persisted provenance HMAC includes `sha256(canonical_bytes(draft))` and would reject the default-expanded draft.

This does **not** invalidate every retained action-related row. The independently sealed approval request/decision/closure evidence, `ActionBinding`, passkey/auth-grant binding bytes, parameter commitment, execution claim and `ActionReceipt` do not embed the complete `SearchActionDraft`; their current V1 shapes are unchanged. They can remain internally authentic. However, all proposal-backed replay/execution paths reopen the encrypted proposal first, so those independent records cannot make an old proposal executable or replayable after the mismatch.

The inspected current composition supplies no concrete producer or local action provider for `SearchActionDraft`: provider output maps only timer create/cancel (`services/providers/output_validator.py:215–268`), and production registration installs only identity and memory local providers (`bootstrap/action_memory.py:717–722`). The registry classifies both search action names as intended local actions (`services/actions/provider_registry.py:10–29`), but classification is not a producer. Thus source inspection finds no presently composed production path that should have created a legitimate search-action proposal. It cannot prove the installed store is empty, and this source-only task did not inspect an installed database. Retained compatibility therefore must not be waived by assumption.

### Exact preservation and failure sequence

1. `canonical_bytes` serializes every model field with ordinary `model_dump(mode="python")`; it does not exclude defaults (`packages/contracts/src/tuntun_contracts/base.py:361–364`). Adding three default fields therefore changes canonical bytes for a parsed legacy profile draft.
2. `ActionProposalCrypto.seal` stores canonical bytes of the entire `ValidatedActionProposal`, commits those exact bytes, and AEAD-encrypts them (`adapters/sqlcipher/action_proposal_crypto.py:61–87`). SQL persists ciphertext, wrapped key and exact draft commitment in `action_proposals` (`adapters/sqlcipher/action_repositories.py:458–499`). The old bytes are not rewritten merely by loading the row.
3. `ActionProposalCrypto.open` decrypts the original plaintext and first recomputes the HMAC over those unchanged bytes, so envelope integrity still passes (`action_proposal_crypto.py:100–122`). It then calls `parse_contract_json(ValidatedActionProposal, plaintext, require_canonical=True)` (`:123–128`).
4. `parse_contract_json` validates JSON into the current model, then requires `canonical_bytes(model) == raw` (`packages/contracts/src/tuntun_contracts/base.py:246–270`). A missing default field is accepted by model validation and materialized on the model, but canonical serialization now emits it. Consequently old raw bytes without `scope`, `target_context_session_id`, and `expected_context_revision` differ and opening is translated to `PermissionError("action_proposal_envelope_invalid")` (`action_proposal_crypto.py:129–132`).
5. There is no compatible-version discriminator. `ActionDraftBase.schema_version` remains exactly `Literal["1.0"]` (`packages/contracts/src/tuntun_contracts/actions.py:88–96`); the SQL row copies that same value; `EncryptedActionProposal` has no format/version member (`services/actions/proposals.py:127–145`); and the AEAD `RecordContext` is hard-coded to `schema_version="1.0"` (`action_proposal_crypto.py:142–150`). The envelope therefore preserves old bytes but cannot select an old draft parser/canonicalizer.
6. Independently, provenance commits a payload containing `draft_sha256=sha256(canonical_bytes(draft))` when attached (`services/actions/provenance.py:113–137,194–227`). Reload recomputes from the current parsed draft and compares the persisted commitment (`:159–192`; invoked by `services/actions/proposals.py:627–631`). Default-expanded bytes would fail this second fence even if canonical ingress accepted the old plaintext.

### Proposal-backed consumers affected

All of these converge on `ActionProposalService._open_persisted` → `ActionProposalCrypto.open` (`services/actions/proposals.py:558–576,608–633`):

- Idempotent restaging/retry opens the prior row before equality and draft-commitment comparison (`services/actions/proposals.py:428–445,652–684`).
- Prepared-mutation redisplay/retry opens the proposal in `_project_existing` (`api/mutations.py:641–665`).
- Open prepared-mutation execution, executed replay, and receipt-backed external replay reopen it (`api/mutations.py:391–450,470–477`).
- Core action execution reopens it before receipt replay or a fresh provider dispatch (`services/actions/executor.py:623–641,907–915`).
- Claim authority and receipt authority reopen it before validating consumed grants/claims/receipts (`services/actions/claims.py:230–242,286–315`).
- Durable-acceptance and accepted-approval-history checks receive the reopened `StagedActionProposal`; approval history then reconstructs and compares the unchanged `ActionBinding` and its parameter commitment (`services/actions/approval_history.py:145–179,188–275`).

Prepared mutation storage does not contain a fallback copy of the proposal. It retains the proposal ID and display envelope, then delegates to `reload_validated_in_uow` on retry/execute (`api/mutations.py:380–477,641–665`). Open admin preparations are bounded to five minutes and stale unclaimed ones eventually cryptographically erase both prepared display and proposal wrapped keys (`adapters/sqlcipher/owner_auth_repositories.py:777–910`), but that cleanup does not provide backward parsing during the valid window and does not cover every executed/claimed retained proposal.

### Independent evidence that remains shape-compatible

- Approval request evidence stores safe projections plus `parameter_commitment`, not the full draft (`services/actions/proposals.py:463–554`; `services/actions/approval_evidence.py:112–248`). Its version-1 sealed payload is reauthenticated against its own original fields (`approval_evidence.py:497–557`).
- `ActionBindingVerifier` compares the existing binding fields and HMAC value only; it does not canonicalize the action draft (`services/actions/parameter_binding.py:234–285`). Passkey/auth-grant binding bytes are canonical `ActionBinding` values, whose model is unchanged.
- Approval decision replay authenticates the sealed request commitment and rebuilds the same binding from request fields (`services/actions/approval_history.py:145–179,236–259`). This succeeds only as independent evidence; proposal-backed callers still fail earlier when reopening the draft.

### Required root disposition before Task 1 source release

Do not implement the three default fields as an unversioned canonical-shape change while claiming legacy profile-draft compatibility. Root must choose and record a bounded compatibility mechanism, for example a backward canonical parser/serializer for old V1 profile drafts or an explicit versioned legacy/new draft representation plus owned migration. Merely relaxing `require_canonical` is insufficient because the provenance commitment separately binds old canonical draft bytes. Likewise, recomputing commitments from injected defaults would invalidate legitimate retained evidence rather than preserve it.

If root instead establishes through an authorized installed-store inventory that no `SearchActionDraft` proposal can exist, it may explicitly accept a no-legacy migration path; current source composition makes that plausible but does not establish the external fact. This preflight grants no installed-store read authority.

Exact additional source hashes at inspection time:

| Path | SHA-256 |
| --- | --- |
| `packages/contracts/src/tuntun_contracts/base.py` | `312f687974cf11f13fd0cd2e7a225a300fb37b2207141961f5a4e21f8efeba1b` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/action_proposal_crypto.py` | `fd239956b267c2a3160adf550e66c9da51e2bd3a5053c72cb45a61ae397095b1` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py` | `d3c0a607fad8284c689d498aacfaed694f599fc9cd0f19c1009863cd46484b34` |
| `apps/core/src/tuntun_core/services/actions/provenance.py` | `386558abfdaa4368e0c882370289265fd17b1ab3630878ce271f83624131dd62` |
| `apps/core/src/tuntun_core/api/mutations.py` | `d9d9d4dbb9aefd7a2232d372b3a783c9e2f4c35dc1acdfba406fd8044f596144` |
| `apps/core/src/tuntun_core/services/actions/executor.py` | `5bab7a72fe5b39bde9bc06e5b630cfad8757780fe7fe89ebfe81f75a5cd7c36b` |
| `apps/core/src/tuntun_core/services/actions/claims.py` | `79ff6f24278e809dd1f00f4b5f825176b764dbaecdcd2cd20bb4c8e0877af634` |
| `apps/core/src/tuntun_core/services/actions/parameter_binding.py` | `f7bb4249bbed7732cb32bd5ba9e95e5a8ceef4ef63ad08cbb1dac343fdb4439b` |
| `apps/core/src/tuntun_core/services/actions/approval_evidence.py` | `7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa` |
| `apps/core/src/tuntun_core/services/actions/approval_history.py` | `1e131023159abe6c30dd9287b161418b24b1b41632ad88b9f14ecfddaf9c1475` |
| `apps/core/src/tuntun_core/services/providers/output_validator.py` | `f04c531d5d51d3cec049dc0a4e0144484a9bb844aef850fd464c87782705f1ec` |
| `apps/core/src/tuntun_core/bootstrap/action_memory.py` | `76073ce4286c0682651050f163044a63c29465d833cb25b7c71527536b0368c1` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py` | `17b2df81f33ab8ad39656ffa67dfc3972786fddabc407318b1f4248a5badc088` |

No test, import, runtime, SQL, installed-store, Git or live action was performed for this addendum.
