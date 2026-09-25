# Action-only approval evidence — independent architecture audit

## Verdict

The proposed nine definitions / eighteen cases can use the existing `lockout_case[action_evidence]` without a new native owner, factory, facade, family qualification, production change, or memory service. This conclusion covers their **action staging and approval-evidence predicates**, not the general action/memory composition oracle. Source-only review; no Python/import/native/runtime or Git execution.

Fresh source pins match the frontier: approval tests `9701aef76134ddc6027bb84e364dfcde0a35d7eae7f12126214b40b66f70054f`; action composition `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d`; accepted fixture `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`.

## Actual collaborator equivalence and its limit

`apps/core/src/tuntun_core/bootstrap/action_memory.py:630` constructs the real `ApprovalEvidenceCommitments`, `ApprovalEvidenceRepository`, registry/validator, proposal crypto, local source issuer/verifier, provenance, audit, and `ActionProposalService` over the supplied exact factory and keys. `ActionEvidenceRuntime` exposes them at line 268. The general builder first enforces its actual `InstallationOwnedMutationScope` (line 747), calls this same evidence builder (line 750), and aliases the returned collaborators (lines 758–773) before adding memory/execution objects. The migration uses that shared real construction; it does not bypass the general builder's scope guard or pretend that the narrow runtime supplies memory execution.

The accepted phase (`tests/owner_lockout_support.py:1989`) composes this runtime before its first original, checks its exact authentication/factory identity, and registers only the three action facades. It yields the same accepted factory/custody and returns before full identity/recovery composition. No later test helper should register or reconstruct anything.

Narrow authentication (`action_memory.py:606`) has the same real `LocalAuthenticationService` key mapping as `bootstrap/container.py:4485`. These nine tests do not consume an authentication grant. The original fixture's budget-evidence key/id differs from the accepted phase's budget-evidence mapping, but all nine attach `origin="local"`: `services/actions/evidence.py:65` selects the local verifier, not provider-response verification. No provider usage or budget claim should be made from the migration.

## Minimal accepted helper

Keep the shared legacy `production`, `_attach`, `_sealed`, `_open`, and `_signer` unchanged for unmigrated consumers. Add only the agreed accepted-local helpers:

1. `async _accepted_action_production(case)`: called **inside** the single tracked exercise; assert phase/factory identity; perform one committed `_canonical_sql` setup; return an ordinary `SimpleNamespace(factory=case.factory, runtime=case.evidence, clock=case.clock, household=case.household_id, actor=case.owner_subject_id, session=<new UUID>)`. A `keys` alias is harmless if needed. Expose no engine and create no identity container, runtime, factory, or closer. This namespace is an ordinary async test return, never a `run_sync` result.
2. `async _accepted_action_attach(harness, draft, context)`: use `owner_original(harness.factory)`, issue the actual local source through `runtime.local_action_sources`, commit it, exit/positively close, then attach the actual receipt ID through `runtime.action_provenance`. Preserve the original independent source commit (`test_owner_approval_evidence_producers.py:202`).
3. `async _accepted_action_sealed(harness, namespace, request_id)`: use `owner_original`, the actual approval repository's `load_request_data_in_uow`, explicit rollback, and return only the sealed `(bytes, str, str)` tuple. Reusing the runtime's repository is sufficient; a fresh exact repository with the original `_signer()` is also key-correct.

There is **no current key mismatch** requiring broad helper changes: the original fixture and `_signer()` use `task1_test_identity_keys()` (approval tests lines 79/111), and accepted setup uses the same deterministic bundle (`owner_lockout_support.py:1937`; `identity_support.py:157`). Thus existing `_open` remains a real HMAC verification of the accepted bytes. Prefer exact runtime collaborator aliases where convenient; do not substitute a successful fake signer or change the original contract commitment inputs.

## Preserve generation 7 on the accepted owner

Original `_seed_owner_authority` (`tests/integration/actions/test_external_execution.py:448`) creates an active owner and matching pointer at generation **7**, with one synthetic device/session. Accepted `_seed_lockout_owner` (`owner_lockout_support.py:1891`) already creates the sole active owner and matching pointer at generation **1**, with a genuinely encrypted label and the same deterministic keys. Keep those accepted household/subject identities and label; do not insert another owner or transplant dummy ciphertext.

The setup callback should narrowly update that subject's `authority_generation` to 7 and that exact household/subject pointer's `owner_generation` to 7, asserting one affected row each. Preserve active/owner/version state. Then insert the original device/session values using new device/session UUIDs and `utc_storage(case.clock.now())`: device kind `reachy-mini`, `fixture-{device_id}` certificate fingerprint, `b"p" * 32` public key, `reachy-signing-test-v1`, sequence zero, and active session speaking as the accepted owner. No additional household/subject insert is needed. The schema's owner pointer is an ordinary bounded relational row (`0002_profiles_consent_enrollment.py:66`), not immutable installation ownership or a signed recovery receipt.

**Do not synchronize the pointer after the two later test-specific generation updates.** The large-generation test (approval tests line 548) originally changes only the subject to `2**53`; the retry mutation (line 751) originally increments only that subject. Preserve those exact committed mutations. Action staging reads active scoped subject generation, not the current-owner pointer (`services/actions/proposals.py:597`); owner-pointer authentication is not the original predicate. Initial 7 is essential to the five-kind literal assertion, while later pointer drift is intentional existing input.

## Ownership and primitive transfer

Use exactly one `_canonical_await(case.factory, exercise())` per case. All setup, service operations, explicit repository transactions, and reads run in that tracked task. `_canonical_sql` already owns the real original and checks commit/rollback plus positive terminal release (`owner_lockout_support.py:918–945`); use it for generation writes and count reads. Explicit async repository calls need `owner_original`, not an encompassing SQL callback or new task (`fixtures/owner_lockout_custody.py:274`). Do not wrap the whole exercise in an original: `ActionProposalService.stage` intentionally opens and commits its own original (`proposals.py:384`), after the source original has closed.

The worker-transfer test must keep its actual instance `run_sync` observer around **only** `require_existing_request_in_uow`; stage/attach happen before installing the `open_request` observer. The repository takes one primitive snapshot (`approval_evidence.py:119`) and authenticates it after the await (`:271`), so retain `len(runs) == 1`, exact tuple/dict/scalar shape, delegation to the captured real `run_sync`/`open_request`, and `calls == [threading.get_ident()]` on the exercise's caller thread. Do not move authentication into SQL or add a second observed read.

SQL callbacks return only `None`, scalar counts/rowcounts, or fully materialized builtin containers. Never return a SQL result/Row/RowMapping/generator, repository, or harness. The genuine boundary snapshots/rejects results (`async_unit_of_work.py:373`; `repository_facade.py:1361,1540`). The original sealed tuple and the repository's tuple-of-dict-and-tuple snapshot are already safe. The derived-key case must retain the exact real repository rejection before lookup (`approval_evidence.py:94`), not replace it with a test-side type check.

## Finite oracle checklist and pitfalls

| Original line / definition suffix | Cases | Obligation |
|---|---:|---|
| 249 `five_kinds_capture_selected_rule_and_scope` | 5 | One registry lookup; exact policy/risk/assurance, 7 or actorless `None`, target/resource/time and unavailable fields |
| 366 `reference_actions_capture_exact_original_key` | 4 | Original memory request key, reference link, absent draft commitment |
| 548 `staging_preserves_sql_authority_generation_above_jcs_count_range` | 1 | Actual `2**53`, decimal-string JSON, identical signed retry bytes |
| 624 `authenticates_after_primitive_worker_transfer` | 1 | One genuine primitive transfer; caller-thread HMAC verification afterward |
| 692 `child_decision_shape_retains_existing_passkey_floor` | 1 | Exact passkey floor/policy digest; retain “not current guardian decision authority” disclaimer |
| 719 `rejects_subclassed_request_keys_before_lookup` | 1 | Actual exact-type repository rejection |
| 731 `memory_scope_mismatch_rolls_back_action_source` | 1 | Exact mismatch reason; zero action proposal/evidence rows, not rollback of the earlier committed local source receipt |
| 751 `retry_retains_original_link_and_actor_generation` | 3 | Reference/version/subject-generation substitution denial; unchanged original sealed bytes |
| 779 `identical_repository_retry_and_conflicting_signed_value` | 1 | Identical insert accepted; exact conflicting-value error; rollback and unchanged bytes |

Keep `_context_for`, `_action`, `_memory` unchanged: they derive these nine drafts' times from the supplied accepted clock. Do not change actorless subjects, passkey floors, exception tuples, matrix labels, policy lookup observation, or signed byte comparisons. Leave mixed action/memory tests and the cross-object composition test (line 402) on their original path; evidence-only cannot establish their memory obligations. The standalone gesture test (line 796) retains its separate `_NOW` adaptation issue and is outside this batch.

No original predicate requires positive family qualification or a fresh passkey grant. The child decision shape is explicitly synthetic typed input; generated device/session data is not attended pairing. The legacy shared full-builder expression remains live for unmigrated consumers, so this batch does **not** reduce the outstanding 54-expression counter. ROOT owns all Python application and runtime/static acceptance; the full goal remains active.
