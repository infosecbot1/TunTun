# Fresh-Mac review fix I1 — abort final cleanup
Read fresh-mac-restore-task-review.md and original producer plan first.
ROOT confirms the defect at recovery.py abort finally: inventory deletion/fsync can
raise before recovery release. This is the explicit existing final-release guarantee,
not a new retry/admission policy. Only this I1 correction is authorized.

Exact two edit paths:
- apps/core/src/tuntun_core/services/data_lifecycle/recovery.py
- tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py

Save/report beforeimage delta against fresh-mac-restore-review-fix-before for this
fix, retain original producer dispatch beforeimages. All other producer/accepted
core paths are frozen. No Git writes/installs/external/native/installed actions.
Runtime authority only after ROOT dispatch. Use original bounded180 wrapper and
-p no:cacheprovider; source-audit the added test before executing it.

First add regression test_fresh_abort_inventory_failure_releases_recovery_lock
using the real temporary _pipeline or equally bounded existing staged fixture.
Inject inventory deletion failure before successful deletion (not delegate then
raise). Assert exact error identity, release attempted, object still referenced
but recovery lock reacquirable, target never published, staged/secret rollback
semantics preserved. Finally physically release fixture lease if baseline did not,
so meaningful RED cannot leak a lock. Record actual RED before production change.

Cover first-error precedence if inventory and release both fail (release must
delegate physical release then raise distinct secondary; primary hostile __notes__
must not escape as diagnostic error). Keep existing abort success and _closed/
single-release behavior. Do not add abort retry, pending-import or quarantine policy.

Implement minimal independent cleanup attempts preserving applicable first error
and existing body error. A narrow helper shared with activation is allowed if useful,
but preserve activation's completed-import pending/error behavior and cleanup order.
No large refactor or accepted helper changes.

GREEN focused node; then complete new continuity file, existing
test_fresh_mac_restore.py::test_staged_restore_abort_rolls_back_and_releases_recovery_lock,
all original selected caller8 nodes, and tests/contract/test_dependency_direction.py.
Run Ruff check/format-check exact two paths and strict mypy recovery.py, using the
original MYPYPATH. Mechanical Ruff import sort/format exact two paths preapproved.
No unrelated or complete existing modules. ROOT will do final acceptance statics
and exact compatibility gates; no need to rerun unchanged crash/constructor gates.

Append detailed fix report plus exact commands/raw terminal responses to task
artifacts without deleting prior RED/GREEN history. Return all-terminal custody
and two hashes with no live sessions/executors/leases. Independent re-review follows.
M1 inherited LangChain warning remains tracked, not suppressed or scope-expanded.

