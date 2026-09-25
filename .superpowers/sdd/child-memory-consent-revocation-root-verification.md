# Root verification — exact child-memory consent revocation

## Pre-change baseline

Captured213 prior dirty paths with the installed-loop artifact helper under the
new child-memory-consent-revocation prefix. HEAD unchanged f779ee813929fdcf142d4adc681d2704c83f3a09,
empty index. No Git writes, dependencies or real-system operations authorized.

`.venv/bin/python -m pytest -q tests/unit/identity/test_consent.py tests/integration/search/test_search_revocation.py --tb=short`

Exit0:99passed,1 inherited LangChainPendingDeprecationWarning in1.59s. This is
baseline evidence only, before the new cancellation implementation.

## Frozen task-1-v1 verification

All9 manifest hashes match (7Python plus bounded spec/plan). Source/test freeze was
declared before these runs. Root command:

```sh
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/memory/test_child_memory_proposal_authority.py tests/unit/identity/test_consent.py tests/integration/identity/test_consent_revocation.py tests/integration/search/test_search_revocation.py tests/integration/storage/test_prepared_expiry.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades tests/integration/identity/test_production_container_wiring.py::test_production_container_builds_against_head_migrated_sqlcipher_database --tb=short
```

Exit0:245passed,1 inherited LangChainPendingDeprecationWarning in67.89s. This covers
the implementer's201; do not add overlapping counts. No exclusions/skips reported.

Ruff check + Ruff format --check over all7Python files in task-1-v1: all checks
passed;7alreadyformatted.

```sh
.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/services/identity/revocation_handlers.py apps/core/src/tuntun_core/services/search/route_authorization.py
```

Exit0:Success,noissues in4sourcefiles; existing unused LocalAuthentication override
note retained. Strict test-module typing is not clean per implementer report
(105errors across6files including imported fixtures and new rawSQL helpers); no
claim of pristine test typing or of proving every diagnostic pre-existing.

Preservation audit:210/213 prior dirty paths unchanged,3planned overlaps
(container.py,consent.py,test_consent.py),4newlydirty paths,total217. HEAD unchanged,
index empty. All4accepted installed-loop and19memory-read-contract hashes unchanged.
Task/final review and final audit remain required before acceptance.

## Separate offline guest regression

After the covering SQL suite terminated, ran:

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py::test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities --tb=short
```

Exit0:1passed,1 inherited LangChain warning in4.65s. Root has246distinct selected
passing cases in this slice. This test uses synthetic external boundaries and is
not actual installed/provider/Reachy readiness. Previous slice's isolated timeout
observation remains documented; this passing run does not establish its cause.
No active root test session remains.

## Final acceptance and handoff

Task Spec/Quality Approved and final integrated review Approved, no Critical/
Important findings. Final reviewer independently validated all9 reviewed hashes,
210unchanged baseline files/3planned overlaps/4newlydirty,total217, unchangedHEAD/
emptyindex and priorloop4/memoryread19 hashes. New untypedtesthelpers remain a
nonblocking Minor; diagnostic caveats above remain disclosed.

Final-v2 changes only the plan's last2completion boxes from reviewed final-v1.
Fresh root audit confirms9final-v2 hashes plus loop4/memoryread19 all match,
samepreservation/head/index counts and whitespace check pass. Source/tests never
changed after frozen root runs. Checkpoint/progress/deliveryscope/outerhandoff
updated. Existing branch/worktree and all local changes kept, no Git mutation or
cleanup. All slice agents/tests terminal. Full goal active/incomplete; no actual
home readiness, successful guardian-memory approval or full-project completion.
