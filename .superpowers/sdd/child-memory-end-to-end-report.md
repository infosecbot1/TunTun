# Root cross-task ceremony/read proof

Root owns tests/integration/memory/test_child_memory_end_to_end.py only. It reuses
Task3's actual _owner_memory_runtime/_prepare/_verify helpers rather than seeding
an approval grant or duplicating authenticator logic. Both source tasks remain in
progress; this file is cross-task verification, not final integrated acceptance.

For K2 and N1 it executes actual opaque issuance/preparation/P256 assertion/grant
and mutation, then reads exact reviewed content through the canonical query after
the consumed step-up grant's expires_at. It verifies the persisted record-authority
grant/receipt IDs, replaces consent through actual ConsentService with the exact
expected old receipt, observes query SQL, and asserts no records/no content_json
SELECT. Old authority rows are byte/value unchanged and the memory is not deleted.
The provider response and prerequisite consent credential boundary retain the
fixture's explicit synthetic limitations; this is not physical/provider delivery.

Initial invocation failed at setup because storage-scoped migrated_database was
not visible in tests/integration/memory. Root imported/reexported that existing
fixture explicitly; no replacement database fixture was written. Those2 errors
are not a behavioral RED or a production defect. The initial complete flow passed
2 cases in4.88s. After strengthening the positive read to occur after factor expiry:

```text
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_end_to_end.py --tb=short
2 passed, 1 warning in2.49s
```

After Tasks2/3 source freeze root reran Ruff/format successfully and the same two
cases passed in2.24s. This does not replace the final combined migration/SQL gate.
Warning is inherited LangChainPendingDeprecationWarning
from langgraph/checkpoint/base/__init__.py:17 (allowed_objects default). No source
was changed by root, no production behavior change is claimed, and the same2 cases
are not counted twice. Final combined verification and independent review remain.
# Additional authenticated-kind regression (root owned)

Root extended the existing actual-P256 → recall → consent-replacement test to
reopen the real persisted action through ActionProposalService after execution,
require executed status and exact prepared proposal equality, then compare the
authenticated evidence original_kind with the reviewed content kind. No new
fixture, grant seeding, fake authenticator success or production change.

RED before the new original-kind production field landed:
`.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_end_to_end.py --tb=short`
returned2failed,1 inherited warning in2.25s. Both K2/N1 cases reached the new
assertion after real P256 execution and authenticated action reload; actual None
did not equal expected preference. This is behavioral absence, not setup failure.
Source/test patch is frozen. After production correction both cases pass within
root's final-v4 complementary selection221pass (111.02s) and the fixer's all-memory
covering442pass (234.54s). Both retain the inherited warning. JUnit root-final-v4-
integration.xml under the child-memory-approved-path prefix records the two exact
cases. This proves the persisted authenticated action carries the reviewed
original kind through the real P256 path; it remains offline/in-process evidence.
