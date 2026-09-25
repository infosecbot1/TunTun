# Signed history metadata correction

DONE: final source/test bytes frozen for independent review; all author gates terminal and passed. Not yet root-accepted. Exact eight owned paths only, original beforecopies untouched. Root release and updated domain adjudication briefs fully read. No direct-memory admission, event writer, verifier, schema, public DTO or installed-system changes.

## Actual regression RED and focused GREEN

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_producers.py -q --tb=short -k retained_memory_metadata_drift
```

RED58637/5d2c0c exit1:3failed48deselected6.86s, existing LangGraph warning. All three failures were DID NOT RAISE ValueError after real committed staging and actual caller-UoW scalar alteration: create personal→household, replace/delete expected_memory_version1→2. No schema constraint bypass, fake signature or fixture/import failure. UoW explicitly rolled back in finally; production fixture closes its factory.

After required metadata/model/repository changes, identical focused command36927/e04110 exit0:3passed48deselected3.45s, same existing warning.

## Concrete source-domain issue raised before expansion

Initial pure command:
```sh
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py -q --tb=short
```
82653/c24b47 exit1:377passed4failed5.82s. Failures are new tests trying to construct validated MemoryProposalDraft.expected_version>=2**53. Actual shared ContractModel validator (`contracts/base.py:43–55,94+`) rejects these before operation parsing, despite field-level ge1. Thus full-draft identity's proposed large-version transformation is unreachable following existing honest revalidation. Root notified; no shared-contract bypass or scope expansion. Awaiting root adjudication to separate SQL/evidence positive-int domain from actually admitted draft domain. Four failures are not claimed behavioral RED of producer metadata.

Initial formatter/Ruff0b5661:5formatted3unchanged, two long SQL test lines; corrected. Strict22781/a07781 found nullable band dict-index typing; corrected cast after exact literal validation, no suppression. Strict inherited unused LocalAuthentication config note remains. All handles above terminal. Final gates/hashes to follow after resolved domain direction and final source freeze.

## Root-adjudicated domain correction and final pure/static gates

Root confirmed actual draft's inherited1..2**53-1 domain. Signed memory_target_version now uses existing `_integer(value,1)`. Actor-generation decimal-string encoder/decoder is unchanged; no target-version string codec exists. `commit_memory_draft` restored byte-for-byte accepted implementation. Tests cover actual bounds1/2**53-1, reject2**53/2**63-1 in both evidence and actual contract, and reject forged model_copy drafts at honest existing revalidation. Initial four impossible draft fixtures are disclosed above, not misrepresented as product regressions.

Intermediate pure25485/c63889 exit0:383passed19.48s. Added explicit real-producer metadata field exclusion witness, formatted, froze eight files, then final commands:

```sh
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py -q --tb=short
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/memory/test_sql_memory.py tests/integration/memory/test_child_memory_proposal_authority.py tests/unit/providers/test_proposal_staging.py tests/security/test_action_proposal_boundary.py tests/security/test_action_proposal_crypto.py -q --tb=short
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-history-metadata-mypy apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/services/actions/proposals.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
```

Final pure14555/d5b485 exit0:383passed21.01s, no warnings. Strict32107/36020a exit0:5sourcefiles passed; inherited unused LocalAuthentication config note. SQL28104 started1f48de, final terminal result to append below. Only one heavy SQL lane, no competing task-owned regression. Root owns additional revised-source Task4B compatibility and independent review.

SQL28104/3a170a terminal exit0:271passed,1existing LangGraph warning688.48s. No failures. All task handles58637/36927/82653/22781/25485/14555/32107/28104 are terminal; none live. Earlier failed pure fixtures/static checks and their corrective evidence remain recorded, not erased. No source/test edits during final SQL run. Full history, direct non-child provenance, support associations, endpoint and installed assembly remain subsequent obligations.

Ruff commands were `.venv/bin/ruff format`, `.venv/bin/ruff check`, then `.venv/bin/ruff format --check`, each with all eight manifest paths below explicitly. Final73b9ac exit0:1reformatted7unchanged, all checks passed,8files already formatted. No source/test edits after these final-byte gates began.

## Implementation self-review and preservation

Mandatory request fields have no defaults: action writers explicitly pass None; actual memory writer captures draft expected_version/raw sensitivity. Pure model validates exact operation/version/raw-band shape; repository selects source target version, validates operation/null/positive-int source shape and compares exact version/raw sensitivity plus previous fields. Existing legacy0/no-backfill, retry, parent/evidence transaction ordering and cancellation paths unchanged. Decision grant_consumed_at is mandatory exact UTC, <=reviewed_at and equal for accepted_action; no production decision writer fabricated. Snapshot action fields validate existing key envelope and exact32byte MAC through CommitmentValue; no signature success or private body read.

Read-only exact production before-relative diffs b76547/cd0adb/bd7093/36fa2f/f5540a inspected. Pure diff contains only required record/invariant/time decoder additions: no diff to actor codec or full-draft commitment method. Other production changes limited to explicit producer args, repository columns/checks and snapshot pair. Tests preserve previous pure crypto and201normalization cases, add metadata/decision-time/envelope/domain cases and genuine SQL drift regression. Private draft fields excluded from actual serialized metadata; existing private-marker pure test retained. No unauthorized source edits, shared contracts, migrations, commit/write authority or dependency changes.

## Exact final/before SHA256 (bec8c0)

Final:
```text
edd3add5321d08b032ba042fb040f99e9f1342b578cb1ffc15250d7b39886120 apps/core/src/tuntun_core/services/actions/approval_evidence.py
8dcc5079e2b53fa053ca3bf905bce77e8aa885aa16e9c6ffff682118a77a9f8c apps/core/src/tuntun_core/services/actions/proposals.py
ad67bfba3d1452e727f35985cec4b6e0cc96d797a704a3b240a33c882b9c297f apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
f77a29ee3c3bd6b65b3ef8d37152712d47eab86c48516811bbaaeeb3e613a511 apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
e8784726be3af45c5ae0cbd3d2b0faaf7b168334713dae96eb5087765391e01c apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
92d9fbe77720b14bad7c695a65ca4f9f6cdc7522e3e2d56ebfa32da7ee832b64 tests/unit/actions/test_approval_evidence.py
fb09c3d7fa792d96f3c455a59974d77794017af7e4128aa901017db6ac9753b2 tests/integration/storage/test_owner_approval_evidence_producers.py
634c086bc7741b338872c1c151e31a592084af6e6fd15c8f2ee2d13ddb476877 tests/unit/api/test_owner_approval_history_snapshot.py
```
Beforecopies under `.superpowers/sdd/owner-approval-history-metadata-before/`:
```text
b8742312056d59cc1081ed5d2c7e8ee8be7405c40d263d0cc3a5e1c5d991d464 apps/core/src/tuntun_core/services/actions/approval_evidence.py
1a9418dc50d5efee2a2f013abd763645545d61bbd4a7bb4528b6d20a7ba42605 apps/core/src/tuntun_core/services/actions/proposals.py
0b077bdd035ec7a4a776357d5b37e824b961a6d1ddb60985c9ab479966ac1aa8 apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
fbc3ac1225c46a92afe7ba79910ac01dfcc79f9c6c9fa62e242f931989a79729 apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
5415806a160efa0564f08dc41114bf0656091033d57caa4f12ec036aab3dcf19 apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
950cd67842c475441f85d17fc004fffcd9efc04d563b62885b0ccc5ca48f9eec tests/unit/actions/test_approval_evidence.py
2e60cf6723ccc6230507f076e5a35770ae3d0f8e330458dd487e5f37ddfca660 tests/integration/storage/test_owner_approval_evidence_producers.py
9825995b41ce03f9143ed71e043d77a06b870ede55a660c8312b7a52daaa78c8 tests/unit/api/test_owner_approval_history_snapshot.py
```
