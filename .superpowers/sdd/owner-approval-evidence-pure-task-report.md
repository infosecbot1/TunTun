# Approval evidence pure component — Task2A report

Status: DONE, isolated component ready for independent review. This is not Task2 completion, a called producer, historical verification, or endpoint availability.

## Scope and implementation

Only the two authorized new source/test paths and this report were written. Existing production/import graph, package init, validator, API DTO, schema, repository, staging and composition remain untouched by this task. No Git, dependency, network, live, database or process operations were used. All edits used apply_patch; Ruff performed normal formatting.

- Frozen/slotted request, decision, closure, key, commitment, sealed and validated-facts types validate exact scalars and namespace-specific invariants.
- Real PrivateCommitmentService signs canonical, domain-separated envelopes; decoding authenticates before reconstruction, rejects duplicate/extra/missing fields and noncanonical representations, and checks exact re-encoding. MAC comparison uses compare_digest.
- Exact reference links include expire. Intended-stage and underlying memory carry the full validated immutable-draft HMAC; independent actions cannot borrow these links.
- Rule digest binds every actual rule field, sorting profile classes. Validated facts preserve stronger actual assurance instead of reinterpreting policy.
- Copied Pydantic models are reconstructed and recursively compared for both values and exact types, preventing silent normalization from being called validated input.
- Errors suppress private values. No root-key extraction, private-body storage or GET access, new authority, storage writes or legacy adapter was introduced.

## Behavioral TDD evidence

All commands ran from the authorized worktree using its existing .venv.

Repeated test command (exact):
```sh
.venv/bin/pytest tests/unit/actions/test_approval_evidence.py -q --tb=short
```

1. Tests were authored first against a minimal importable seam. Behavioral RED: session **92787**, initial chunk **c2dfb7**, terminal **695385**, exit1: **91 failed, 1 warning in 2.09s**. Representative traceback: `test_real_roundtrip_canonical_and_frozen` → `request` → `ApprovalRequestKey` → `_Pending.__init__` → `NotImplementedError: approval evidence not implemented`. This was not an import/collection failure. Terminal display truncated the repetitive 964-line failure output; result and representative failure are retained here, not claimed as an untruncated log.
2. Full implementation replaced every seam. GREEN: session **97128**, initial **1d2c65**, terminal **817220**, exit0: **91 passed, 1 warning in 1.03s**.
3. Added cross-purpose matrix, bypassed-frozen-key, malformed copied model, and exact nested scalar tests. Additional RED: session **5467**, initial **ac57d8**, terminal **667547**, exit1: **1 failed, 95 passed, 1 warning in 1.63s**. Exact failure: `test_nested_model_scalar_subclasses_are_not_exact_validated_facts`, `Failed: DID NOT RAISE any of (<class 'ValueError'>, <class 'TypeError'>, <class 'PermissionError'>)`. A copied draft's reason string subclass was silently normalized during reconstruction; recursive exact-type comparison corrected it.
4. Final focused GREEN after correction and formatting: session **55428**, initial **c4bf03**, terminal **044084**, exit0: **96 passed, 1 warning in 0.87s**.

All pytest runs emitted the existing LangChainPendingDeprecationWarning from `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`: default `allowed_objects` will change in a future version. No additional final warnings.

## Static verification and terminal outputs

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/actions/approval_evidence.py tests/unit/actions/test_approval_evidence.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/approval_evidence.py tests/unit/actions/test_approval_evidence.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/actions/approval_evidence.py
```

- Initial Ruff check chunk420ec6 exit1: 66 style errors before formatting (line lengths and one-line statements). No suppressions introduced.
- Formatter command was the same exact two paths with `ruff format` (without `--check`): chunk24f90b exit0, `2 files reformatted`; after the added tests/correction chunk1c9c6f exit0, `1 file reformatted, 1 file left unchanged`.
- Initial mypy session86938/096bdd→e48e92 exit1: three errors (redundant int cast; two loop-variable inferred optionality conflicts). Fixed through redundant-cast removal and distinct optional-ID variable names, not ignores.
- Final Ruff check chunk **3d6ae5**, exit0: `All checks passed!`
- Final Ruff format check chunk **18f9ab**, exit0: `2 files already formatted`.
- Final strict mypy session **27941**, initial **ef8dd8**, terminal **c1b960**, exit0: `Success: no issues found in 1 source file`. Existing note: unused configuration section `module = ['LocalAuthentication']`.

Final source was fully reread (chunk2be003). A scoped rg check for `NotImplemented|_Pending|TODO|validator|owner_admin_dtos` found no matches in the two assigned files; no stubs or prohibited imports remain.

## Final manifest

`shasum -a 256 apps/core/src/tuntun_core/services/actions/approval_evidence.py tests/unit/actions/test_approval_evidence.py` — terminal chunk **50c80a**, exit0:

```text
c947ef4d3a62eff20b3a051a0793270f5028df2f566de64e09b4b43617aab0f9  apps/core/src/tuntun_core/services/actions/approval_evidence.py
c45c10503366f0300733017b0e3c15778f22e0590eacfd44531d91e83290f9c7  tests/unit/actions/test_approval_evidence.py
```

## Self-review / limits

Reviewed exact nulls, UUID zero, integer bounds/bools, UTC/canonical timestamps, generation/actor absence, all memory link shapes, full-draft content/reason/deadline/session/subject commitment coverage, key/material/purpose mismatch, malformed authenticated payloads, and stable rule hashing. Frozen object bypass is revalidated at sealing. All public methods have exact typed contracts; internal dynamic decoding is limited to closed dataclass field sets followed by constructor validation and byte-for-byte reconstruction.

No unresolved interface conflict. Nested memory household/target agreement with the action is necessarily a Task2B staging responsibility: the pure request does not carry the nested body. Cross-event owning-request identity/household/chronology and source authenticity remain signed-request storage/history responsibilities, exactly as scoped. New decisions always require a real UTC review timestamp; standalone event constructors cannot compare it to a request they do not receive. No unit-only result is presented as integration or endpoint acceptance. Files are frozen for root review.

## Independent review corrections — I1/I2/I3/M1

Read the complete independent review before correction and checked the actual existing `proposal_assurance` and draft shape. The initial report's broad “preserve stronger actual assurance” claim is superseded: only the exact established helper result is now accepted, not arbitrary stronger values. The initial fixture's timer assurance was corrected from passkey to the configured confirmed value. No original test was removed.

- I1: `ValidatedApprovalFacts` now requires equality with `proposal_assurance(rule, validated.draft).value`. No validator import, registry reread, ordinal-policy implementation or authority change. Added weaker/arbitrary-stronger timer rejection and a real exact `MemoryActionDraft`/`ChildMemoryDecisionEvidence` child rejection shape: configured confirmed legitimately requires passkey. That genuine floor succeeds; under-floor confirmed and unrelated stronger recovery fail.
- I2: accepted_action requires action namespace; memory_decision requires memory namespace. Both contradictory constructor combinations and correctly authenticated malformed-opening paths are exercised; both valid namespaces roundtrip.
- I3: underlying create requires resource_id=None, replace/delete require a real UUID target. Added all three positive shapes and all contradictory directions. Proposal self-key remains separate from target memory.
- M1: commitment key IDs require the same first-alphanumeric pattern as actual key material; all four leading punctuation characters reject.

Only the same two owned source/test files and this report changed for correction. No body/history/source storage, mutation, migration or other existing production edits.

### Correction TDD and final verification

Exact command for the all-findings pre-fix RED and final GREEN:
```sh
.venv/bin/pytest tests/unit/actions/test_approval_evidence.py -q --tb=short
```

- RED session **82501**, initial31e905 → terminal **2f947b**, exit1: **12 failed,100 passed,1 warning in1.79s**. All twelve failures were `Failed: DID NOT RAISE any of (ValueError, TypeError, PermissionError)`: three timer assurance values, two namespace/cause combinations, three memory operation/target contradictions and four key-ID prefixes. The original implementation was still unchanged.
- Additional genuine-child-floor RED before implementation:
```sh
.venv/bin/pytest tests/unit/actions/test_approval_evidence.py -q --tb=short -k actual_closed_child
```
Session **78771**, initial8cd013, output19ebdf, terminal **388296**, exit1: **2 failed,1 passed,112 deselected,1 warning in0.64s**. Passkey floor positive passed; confirmed and recovery failed to raise.
- GREEN/final full module after all corrections and formatting: session **17398**, initiala476d1, intermediateb3f57c/cca727, terminal **0f0d4d**, exit0: **115 passed,1 warning in6.72s**. No test handle remains live.
- Exact formatter command: `.venv/bin/ruff format apps/core/src/tuntun_core/services/actions/approval_evidence.py tests/unit/actions/test_approval_evidence.py`, chunkccfe44 exit0: `1 file reformatted, 1 file left unchanged`.
- Exact final static commands remain those listed above. Ruff check chunke3ff48 exit0: `All checks passed!`; format check chunk798214 exit0: `2 files already formatted`; strict mypy session **70545**, initialbda0ab → terminal **e549bf**, exit0: `Success: no issues found in 1 source file` with the same unused LocalAuthentication section note.
- Same existing LangChainPendingDeprecationWarning only; no new final warnings.

### Superseding final hashes / freeze

Same exact shasum command as above, chunk **5933bc**, exit0:
```text
ccccfd136ffb4e5d0f9d8f97ecb819d0d0416ab544eb8225082a36099831d0ce  apps/core/src/tuntun_core/services/actions/approval_evidence.py
354f49f1083e741c87e795438ac1166eafbd1c2079b4df4c2abac1189fc4f337  tests/unit/actions/test_approval_evidence.py
```

Self-review: every new condition uses facts already present in these exact models; helper import preserves service-layer direction and single immutable-rule capture. Opening reuses corrected constructors, so an authentic MAC cannot admit contradictory local facts. No new cross-event lookup was invented. All handles terminal; source/test refrozen for independent corrective review. This remains isolated Task2A, not called producer or endpoint acceptance.

## Adopted actor-generation domain correction

Read `owner-approval-generation-correction-brief.md` fully. Corrected only the authorized pure source/test plus this report; token files and all existing staging/production files were left intact. Task2C held imports/tests throughout; every correction pytest invocation used --noconftest.

Actor generation now validates exact positive int without the count/version helper's JS-safe cap. Encoding changes only ApprovalRequestEvidence.actor_authority_generation: None stays null;1..2**53-1 stay JSON numbers with unchanged canonical bytes; larger values become canonical ASCII decimal strings. Decoder accepts such a string only for this field and only without leading zeros/sign/whitespace/decimal/exponent and at least2**53. Authenticated unsafe numeric form or safe numeric-string form fails exact canonical re-encoding/validation. Counts and immutable key version bounds are unchanged. No format bump, float conversion, public DTO change or general integer coercion.

Exact RED and GREEN command:
```sh
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py -q --tb=short
```

- Behavioral RED, before source patch: session **78280**, initial49f8cf, progressac4d0f, terminal **1ef254**, exit1: **3 failed,127 passed in5.92s**. Both high-generation roundtrip tests (9007199254740992 and9223372036854775807) failed at the old `_integer` cap; the frozen-bypass high-generation seal/open witness failed at the same seal-time revalidation. All negatives otherwise passed. Tests explicitly execute seal/open, not just constructors.
- GREEN/final: session **96384**, initial9dd5b8 → terminal **47c64d**, exit0: **130 passed in6.86s**, no warnings.
- Retained old positive/negative coverage; replaced only the erroneous 2**53-invalid assertion. Added safe boundary numeric-byte witness, exact-int high-generation roundtrips, authenticated malformed/safe-string/unsafe-number wire cases and constructor/frozen-bypass bool/zero/negative/float/subclass rejection. Existing actor absence/underlying-memory rules remain covered.
- Formatter: exact original two paths with `.venv/bin/ruff format`, chunk3aaadf exit0: `2 files reformatted`.
- Final exact two-file Ruff check command from original gate, chunk **9ee72f**, exit0: `All checks passed!`.
- Final exact two-file format --check, chunk **05cc0e**, exit0: `2 files already formatted`.
- Final `.venv/bin/mypy --strict apps/core/src/tuntun_core/services/actions/approval_evidence.py`: session **31675**, initial85152d → terminal **8111a3**, exit0: `Success: no issues found in 1 source file` with the existing unused LocalAuthentication section note. No suppression introduced.

Superseding `shasum -a 256` manifest (chunk **1d9998**, exit0):
```text
b8742312056d59cc1081ed5d2c7e8ee8be7405c40d263d0cc3a5e1c5d991d464  apps/core/src/tuntun_core/services/actions/approval_evidence.py
950cd67842c475441f85d17fc004fffcd9efc04d563b62885b0ccc5ca48f9eec  tests/unit/actions/test_approval_evidence.py
```

Self-review: the new wire branch is guarded by exact record class and exact field name; no other record/integer is changed. Seal reruns constructor validation, opening still authenticates before parsing, and8192-byte payload/canonical reconstruction constraints remain. Task2C separately owns actual high-generation staging/persistence/retry proof. All correction handles terminal; these two files refrozen for root acceptance before Task2C release.
