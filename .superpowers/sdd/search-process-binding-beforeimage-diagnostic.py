"""One bounded diagnostic: load exact task beforeimages without swapping files."""
import hashlib
import importlib.abc
import importlib.machinery
from pathlib import Path
import re
import sys

ROOT = Path.cwd().resolve()
BEFORE = ROOT / ".superpowers/sdd/search-process-binding-before"
PATHS = [
    "apps/core/src/tuntun_core/bootstrap/container.py",
    "apps/core/src/tuntun_core/services/search/subject_binding.py",
    "apps/core/src/tuntun_core/services/search/status_writes.py",
    "apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py",
    "tests/integration/search/test_search_status_budget_writes.py",
    "tests/fixtures/search_status_owned.py",
    "tests/integration/search/test_search_status_mutations.py",
    "tests/integration/search/test_search_status_bridge_transactions.py",
    "tests/integration/search/test_search_status_workflow_shell.py",
    "tests/fixtures/search_answer_path.py",
    "tests/unit/budget/test_boundaries.py",
    "tests/integration/search/test_search_budget.py",
    "tests/integration/search/test_search_accounting_verification.py",
    "tests/integration/data_lifecycle/test_profile_search_integrity.py",
    "tests/integration/search/test_search_status_graph.py",
    "tests/integration/search/test_search_process_binding_baseline.py",
    "tests/integration/search/test_controlled_search_workflow_composition.py",
    "tests/integration/search/test_search_operation_budget_drain.py",
    "tests/integration/privacy/global_reconciliation_support.py",
    "tests/integration/privacy/test_global_reconciliation_runtime.py",
    "tests/integration/privacy/test_transport_reconciliation.py",
    "tests/integration/api/test_guest_bootstrap.py"
]
manifest = (ROOT / ".superpowers/sdd/search-process-binding-root-preflight.md").read_text()
expected = dict((path, digest) for digest, path in re.findall(r"^([0-9a-f]{64})  (.+)$", manifest, re.M))
sources = {}
for relative in PATHS:
    canonical = str((ROOT / relative).resolve())
    saved = BEFORE / relative
    data = saved.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected.get(relative):
        raise RuntimeError("beforeimage hash mismatch: " + relative)
    sources[canonical] = (relative, data, digest)
    print("MAP", relative, str(saved), digest, flush=True)
for name, module in tuple(sys.modules.items()):
    origin = getattr(module, "__file__", None)
    if origin is not None and str(Path(origin).resolve()) in sources:
        raise RuntimeError("beforeimage already imported: " + name)
loaded = set()

class BeforeLoader(importlib.machinery.SourceFileLoader):
    def get_code(self, fullname):
        relative, data, digest = sources[str(Path(self.path).resolve())]
        loaded.add(relative)
        print("LOADED", fullname, relative, digest, flush=True)
        return compile(data, self.path, "exec", dont_inherit=True)

class BeforeFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "tuntun_core.bootstrap.search_process_binding":
            raise ImportError("new process guard must not load in beforeimage diagnostic")
        for finder in tuple(sys.meta_path):
            if finder is self:
                continue
            method = getattr(finder, "find_spec", None)
            if method is None:
                continue
            spec = method(fullname, path, target)
            if spec is None:
                continue
            if spec.origin is not None and str(Path(spec.origin).resolve()) in sources:
                spec.loader = BeforeLoader(fullname, spec.origin)
            return spec
        return None

sys.meta_path.insert(0, BeforeFinder())
required = {
    "apps/core/src/tuntun_core/bootstrap/container.py",
    "apps/core/src/tuntun_core/services/search/subject_binding.py",
    "apps/core/src/tuntun_core/services/search/status_writes.py",
    "apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py",
    "tests/integration/search/test_search_operation_budget_drain.py",
    "tests/integration/search/test_controlled_search_workflow_composition.py",
    "tests/integration/privacy/global_reconciliation_support.py",
    "tests/integration/privacy/test_global_reconciliation_runtime.py",
    "tests/integration/privacy/test_transport_reconciliation.py",
}
import pytest
result = pytest.main([
    "-p", "no:cacheprovider", "-q", "-s", "--assert=plain", "--tb=short",
    "tests/integration/search/test_search_operation_budget_drain.py",
    "tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan",
    "tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner",
])
print("LOADED_PATHS", sorted(loaded), flush=True)
print("MAPPED_NOT_LOADED", sorted(set(PATHS) - loaded), flush=True)
if missing := required - loaded:
    raise RuntimeError("required beforeimages not loaded: " + repr(sorted(missing)))
raise SystemExit(result)
