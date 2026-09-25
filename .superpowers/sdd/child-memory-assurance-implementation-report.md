# Child-memory per-proposal assurance implementation report

## Scope delivered

- Added `services/actions/assurance.py` with the closed exact-type child-memory
  decision rule. Only `memory.approve`, `memory.edit_approve`, and `memory.reject`
  carrying non-null typed `ChildMemoryDecisionEvidence` raise the registry assurance
  to `PASSKEY_VERIFIED`; evidence-free adult decisions remain at the packaged PIN floor.
- Added additive `PolicyRequest.proposal_required_assurance: AssuranceLevel | None = None`.
  `ActionPolicyRequestFactory` parses the encrypted proposal floor, rejects a floor
  below the current registry rule, and emits it without changing requested risk.
- Made `PolicyEngine` strictly revalidate constructed requests and monotonically fold
  the proposal floor after registry and risk floors. Recovery remains exact-only and
  cannot satisfy passkey.
- Added executor defense-in-depth for initial prepare and external-completion recheck.
  A current policy `ALLOW` is accepted only when the exact auth assurance satisfies
  the stored proposal floor, before provider lookup or execution.
- Added focused tests for all three child decisions, adult compatibility, malformed
  evidence/floors, PIN-to-passkey step-up, passkey allow, recovery denial, registry
  downgrade rejection, permissive policy bypass, and external-completion recheck.

## Files owned and changed

- `apps/core/src/tuntun_core/services/actions/assurance.py` (new)
- `apps/core/src/tuntun_core/services/actions/validator.py`
- `apps/core/src/tuntun_core/services/actions/policy_requests.py`
- `apps/core/src/tuntun_core/services/actions/executor.py`
- `apps/core/src/tuntun_core/services/policy/engine.py`
- `packages/contracts/src/tuntun_contracts/policy.py`
- `tests/unit/actions/test_action_validator.py`
- `tests/unit/actions/test_policy_requests.py`
- `tests/unit/actions/test_executor.py`
- `tests/unit/policy/test_risk_matrix.py`

No SQL, migrations, persistence, owner factor issuance, routes, providers,
`contracts/actions.py`, `parameter_binding.py`, package exports, generated artifacts,
or global policy YAML were changed by this component.

## TDD evidence

RED:

```text
.venv/bin/pytest -q tests/unit/actions/test_action_validator.py \
  tests/unit/actions/test_policy_requests.py \
  tests/unit/policy/test_risk_matrix.py tests/unit/actions/test_executor.py
13 failed, 70 passed
```

The failures were the expected missing child elevation, missing policy-floor contract
and propagation, malformed-floor acceptance, and provider lookup/external completion
occurring despite weaker assurance under a fake `ALLOW` policy.

GREEN after minimal implementation and compatibility repair:

```text
same focused pytest command
83 passed
```

Final related-unit verification:

```text
.venv/bin/pytest -q tests/unit/actions tests/unit/policy
216 passed, 1 repository dependency deprecation warning
```

Root clarification of inherited warning (also reproduced in current owner SQL
verification): LangChainPendingDeprecationWarning at
langgraph/checkpoint/base/__init__.py:17 says the default `allowed_objects` will
change in a future version. It is retained without suppression or dependency
change; this assurance component does not own that dependency maintenance.

Quality checks:

```text
.venv/bin/ruff check <owned source and focused tests>
All checks passed!
.venv/bin/ruff format --check <owned source and focused tests>
10 files already formatted
.venv/bin/mypy <six owned production files>
Success: no issues found in 6 source files
git diff --check -- <owned source and focused tests>
exit 0
```

## Produced interface and freeze

The stable additive interface is exactly:

```python
proposal_required_assurance: AssuranceLevel | None = None
```

The main Task1 writer was notified that the contract/source is frozen and may run its
single generator pass. It was also sent the owned persistence assertions: child
passkey must survive stage/reload and idempotent retry, while a row-only downgrade to
PIN must fail with `action_proposal_projection_mismatch`.

## Concerns and remaining owned-by-others work

- Generated contract schemas/fixtures must be refreshed by the main writer.
- Stage/reload/idempotency/SQL projection tests belong to the main writer and were not
  duplicated here.
- Confirmation/PIN issuance denial and real passkey ceremony remain Task3 scope.
- Full Task1 transaction/provider failures and broader final verification remain with
  the main writer/root. This component makes no end-to-end completion claim.
