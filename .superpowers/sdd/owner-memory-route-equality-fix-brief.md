# Task 5 review correction: guard exact-result equality

Read the complete task-5-review-v1.md and current task-5-report.md first. Root
verified the Important finding against the actual installed Pydantic implementation
and a local synthetic exact MemoryListView. Strict dump/rebuild succeeded, then
_strict_reconstruct_memory_result raised uncaught AttributeError after the model's
__pydantic_extra__ slot was removed. No equality monkeypatch or fake validator was
needed. This is an ordinary malformed exact-instance representation failure and
must retain the existing uniform 503 response.

Exclusive fix scope:
- apps/core/src/tuntun_core/api/owner_reads.py
- tests/integration/api/test_owner_app_composition.py
- tests/integration/storage/test_owner_memory_read_runtime.py
- Append complete corrective report and fresh hashes to the existing
  owner-memory-readers-task-5-report.md; update its top status.

All other source/tests, including Task 4's frozen reader and its live covering
run, are read-only. No schema/model/config/dependency/auth/request changes. Preserve
all existing dirty work. No Git writes, installs/downloads, network/listeners,
browser/SSH/VPN/robot/provider/recording/installed DB/Keychain/credentials.
Only existing in-process/private synthetic tests are authorized.

Required work:
1. Add a focused real route RED for an exact valid-memory DTO whose malformed
   internal representation survives strict dump/rebuild but raises on equality.
   A missing __pydantic_extra__ slot on MemoryListView is root-proven. Use actual
   Pydantic comparison, not a patched equality or serializer. Assert uniform exact
   503, no-store, verified-request nonce and no sentinel. Retain valid controls.
2. Move the exact-class/equality operation inside the helper's ordinary-exception
   boundary. Preserve exact equality rejection; do not replace it with a weaker
   field-only comparison or silently repair a malformed result. Keep final owner
   revalidation outside the conversion catch and unchanged 401/422 behavior.
3. Extend the existing real P256/writer runtime malformed-result matrix with this
   representation failure, after the fixture's successful real list/detail.
4. Observe meaningful focused RED then GREEN. Run full covering files
   tests/integration/api/test_owner_app_composition.py and
   tests/integration/storage/test_owner_memory_read_runtime.py; run Ruff/format
   over the three owned files and mypy --follow-imports=silent on owner_reads.py.
   No need to repeat unrelated composition/writer suites or the full plan gate.
5. Self-review, report exact results/warnings/hashes, freeze for v2 independent
   re-review. Source/task acceptance remains open until that review and root gate.

Root intentionally interrupted obsolete combined session 89779 after reproducing
this actual defect, not because of a timeout. It is terminal exit 1, with interrupt
teardown noise and no complete-suite pass claim. Root will run the complete final
gate on the corrected snapshot after your focused covering checks/re-review.
The earlier Task 4 covering run remains live and must not be restarted.
