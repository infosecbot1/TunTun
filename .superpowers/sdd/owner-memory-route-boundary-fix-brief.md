# Task5 memory result boundary correction

Root read owner-memory-route-validation-check.md and checked the current wrappers,
DTOs and ContractModel. Exact top-level type is not a complete result-validation
boundary: nested field/model invariants are not guaranteed to rerun on existing
Pydantic model instances. This is a narrow internal repair of the already-required
malformed-successful-result contract, not a new wire/API/privacy design.

Task5 ownership expands only to existing apps/core/src/tuntun_core/api/owner_reads.py
and tests/integration/api/test_owner_app_composition.py, preserving their captured
267-path-baseline bytes and all existing changes. Other routes/models stay unchanged.

1. Add focused memory-route regressions first, using existing synthetic composition
   test helpers. Prove invalid exact DTO instances fail at the result boundary, not
   request/auth setup: an exact MemoryBodyView with mismatched outer/content kind;
   an exact opaque list item with an invalid nested impact/lifecycle value; and
   missing required detail fields. Include a private sentinel and require exact
   503 owner_read_unavailable, no-store, verified-request DPoP nonce, no sentinel.
   Observe actual RED before editing production. Existing valid list/opaque/body
   controls must still pass. Do not expose internal errors in responses or logs.
2. Preserve the exact top-level and opaque-only list structural allowlists. Add a
   private memory-only strict reconstruction helper: dump Python values with
   serializer warnings treated as errors, validate through the exact expected
   memory model with strict=True, require exact class and equality so no silent
   normalization/repair is accepted, then recheck detail handle/list structure.
   Catch ordinary dump/access/validation failures into the existing unavailable
   response. Keep final current-owner context revalidation outside this conversion
   catch, preserving its401 behavior, and return the rebuilt validated result.
3. Invoke only for the existing memory detail path and MemoryListView branch.
   No global ContractModel/revalidate_instances changes, no global response-error
   handler, no change to other read routes, request422 or auth401 behavior, no
   schema/generator/dependency change. Reconstruction is internal validation,
   never a raw model dump used as the content projection.
4. Run focused new RED→GREEN cases, then the complete existing
   tests/integration/api/test_owner_app_composition.py and required Task5 covering
   suites. Include the two added files in Ruff/format, API source in planned mypy,
   and the final report/hash review package. Strengthen the actual real-session
   runtime negative to exercise malformed nested/exact DTOs after a positive read.

Task4 interface is now available and initial real positive list/BODY/OPAQUE tests
passed. Root grants full Task5 composition plus this boundary repair in parallel
with Task4 completion. Task4 internals/tests remain solely its owner's; report
cross-task failures rather than changing them. Full acceptance waits for both
independent task reviews and integrated verification. No Git writes/install/live
systems; in-process/private synthetic SQLCipher/P256 only.
