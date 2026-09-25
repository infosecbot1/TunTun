# Direct-memory composition witness implementation plan

> For agentic workers: ROOT executes source/native work; independent source reviewers use read-only tools and Markdown.

Goal: move the existing one-case graph-composition witness onto accepted ownership without changing any original assertion. Architecture: reuse existing full identity/action-memory helper, same sole factory and canonical tracked worker; no production or shared-helper edits. Tech: existing Python/pytest/.venv/SQLCipher.

Small design decision authorized by standing user discretion: use existing accepted guest identity phase and relative case clock. This graph-only witness has no clock oracle. Legacy fixtures/exports stay untouched for other consumers. Preserve every original assertion, not replace it with dummy ports. No installed DB, robot, credentials, VPN, network, Git writes, new owner/registry or manual cleanup. Existing uncontrolled legacy fixture has missing authority; do not run unsafe legacy RED.

Modify only tests/integration/memory/test_direct_memory_approval_history.py (before5cd8d2ef). Add imports:
```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.integration.storage.test_owner_approval_evidence_producers import (
    _accepted_action_memory_production,
)
```
Register `pytest_plugins = ("tests.owner_lockout_support",)` beside existing __all__. Keep legacy __all__/fixture reexports unchanged.

Exact replacement:
```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_production_composition_shares_real_authentication_and_history_graph(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        memory = production.runtime.memory_proposals
        assert type(memory._authentication) is LocalAuthenticationService
        assert memory._authentication is production.identity.identity_services.authentication
        assert type(memory._direct_history) is DirectMemoryApprovalHistory
        assert memory._direct_history._evidence is memory._approval_evidence
        assert memory._direct_history._commitments is memory._approval_commitments
        assert memory._child_decisions is not None
        assert memory._child_decisions._history._evidence is memory._approval_evidence
        assert memory._child_decisions._history._commitments is memory._approval_commitments

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

- [x] Original oracle and accepted builder/worker/custody source inspected.
- [x] Source-only independent proposal review.
- [x] Snapshot beforeimage; apply only imports/plugin and original test replacement.
- [x] AST verifies original body nested unchanged and all neighboring nonimports unchanged; Ruff check and format check.
- [x] Exact original selector under existing180s supervisor,512MiBfloor,nativealone,unique /private/tmp,no bytecode/cache; then relevant accepted producer composition + services-only regressions in same bounded selection.
- [x] Independent applied-source review and evidence/checkpoint update. No claim about other direct-memory tests or home readiness.
