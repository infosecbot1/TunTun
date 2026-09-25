# Revocation four — independent applied-source review

## Verdict

**Spec: accept the amended four-definition slice. Quality: no actionable source finding.** The four original behavioral contracts remain intact, including both positive mutation paths and the original authentication denials. The controlled-search singleton remains unchanged and outstanding; this review does not approve its earlier proposal or mark the five-test plan complete.

Read the runtime-driven amendment in `revocation-five-plan.md`, preserved baseline, all four original/applied definitions, current installer/bridge/ownership dependencies, and ROOT's saved transaction GREEN. This was a source/artifact review only: no Python edits/imports, runtime, Git or native operations.

## Exact preservation check

- Re-extracting the complete fenced baseline through read-only shell reproduces SHA-256 `fc0a6614b01a5563f51ea3b553f82800e326d0529bbfdfcb90d1e3415318ded7` (the original 86,792-byte source, including its final newline).
- Applied module: `tests/integration/identity/test_subject_revocation_handlers.py`, 92,656 characters; SHA-256 `bbe0c2df8d5c383976d89ff69eb8996bf17ef57d8bb76f7dd864a74450c21581`.
- Independent JavaScript text comparison found the same **50 top-level definitions/classes** in each version: exactly four replacements, zero additions/removals, and **46 exact unchanged decorated definition/class spans**, including internal whitespace and intervening separators. This includes every legacy helper, all three malformed-constructor tests, the already accepted services-only test, and the entire controlled-search test at current line 967.
- Reconstructing the full current module from the baseline by replacing only those four spans and applying the intended imports gives exact whole-source equality. Prefix changes are only `SqlSearchStatusRepository`, `_SearchStatusBridge`, the `lockout_support` module alias and `owner_original` alongside the existing custody import. Constants, plugin declaration and other imports are unchanged. No unrelated formatter edits are hidden outside the four spans.
- Each replaced test has exactly one `_canonical_await(case.factory, exercise())` and its own indirect `identity_base` selector. None contains an engine reference, test-local closer, factory builder or full identity-container builder.

## Original contracts retained

| Applied definition | Retained source obligations |
| --- | --- |
| `test_task1_sqlcipher_factory_exposes_required_identity_facades` (`:1740`) | Same seven facade names and `hasattr` loop in an actual owned original; explicit rollback; exact post-commit handler-name set; four non-null identity services; exact existing budget-guard identity. No reconstruction or broader fixture selection. |
| `test_task1_production_identity_services_fail_closed_without_auth_grant` (`:1776`) | Original fixed subject/household/missing-grant IDs, binding fields and placeholder commitment; actual authentication consumer first rejects `object()` with `action binding required`, then the valid-shaped binding with `auth_grant_required`; both calls remain in the same original followed by explicit rollback. No fabricated grant success. |
| `test_biometric_consent_revocation_handler_revokes_live_face_authority_rows` (`:1276`) | All fixed IDs, seven SQL insert shapes, template-loop values, original clock-relative times, real HMAC-signed face receipt/current pointer and actual parameter commitment remain. Original synthetic nonfamily `AuthContext` is explicitly labeled as such. The real `services.consents.revoke` still owns its real mutation scope and returns the authoritative revocation time. All six original assertions remain: speaker cleared, activity timestamp updated, face enrollment cancelled, face template erased/expired, voice template unchanged, exactly one matching erasure audit. SQL literal wrapping is semantically identical. |
| `test_transactional_revocation_handlers_mutate_real_authority_rows_and_rollback` (`:2201`) | Original fixed household/subject/consent/enrollment/auth/template/route IDs, every seed value, ordinary cloud-reasoning envelope, 90-day enrollment expiry and 30-second route expiry remain. Both mutation blocks invoke actual enrollments → biometric templates → provider routes with the same arguments. The first block still exits **without explicit commit or rollback** and asserts capturing/unchanged-template/exact route JSON. The second explicitly commits and asserts cancelled/enrollment timestamp, both template timestamps and zero route rows. No denial replacement or weakened oracle. |

All setup/read SQL runs within canonical owned originals. Row objects are consumed inside callbacks; only tuple/scalar/string/None results return. The biometric reader destructures two rows inside the worker and explicitly materializes the two template rows; the audit count remains computed inside the worker over all original audit bodies. Transactional readers retain the exact SQL predicates and return closed tuples. The selected definitions reuse the exact accepted services, keys, clock and budget guard; no family qualification is manufactured.

## Applied coverage correction

At current lines 2326–2364 the transactional test constructs the real repository with **the exact existing** `budget_guard._evidence`, same clock and a concrete `_SearchStatusBridge` facet. A canonical read materializes the complete seven-column `.one()` row and requires `(1, 1, 1, "incomplete", 0, None, None)`; a separate canonical committed original invokes the real `install_legacy_index_in_uow`; a separate canonical read requires `(1, 1, 1, "complete", 0, 0, 0)`. The `.one()` also preserves exact singleton cardinality. No direct coverage update, patched guard or fabricated completeness row appears.

The real installer validates the empty projection tables and complete forward/reverse source inventory before writing the marker. Its method neither consults the worker facet nor issues/claims an operation permit. The applied assertion confirms `status_bridge._slot is None` and `_process_binding is None` after installation. No subsequent handler receives that bridge, and no start/admission/handoff/process-binding API is called. Its fresh constructor UUID is not asserted to be an installed process epoch. This is genuine empty search-index installation only, not live search ownership or route issuance.

The coverage setup commits **before** both original mutation blocks; therefore it does not accidentally substitute a setup commit for the first block's rollback or merge the two original transactions. The ordinary `route.authorization.*` row remains outside the installer's `search.route.authorization.*`/`search.receipt.*` namespace. The test remains an ordinary-route/enrollment/template transactional behavior test.

The earlier source-only plan/review missed this prerequisite. The retained RED and diagnostic are not superseded as historical evidence; the explicit plan amendment appropriately narrows scope and records the correction. Controlled search separately requires real process-bound status/subject/reservation authority and is not silently covered by this installation-only object.

## Lifetime and evidence boundary

Current pins for `tests/owner_lockout_support.py` (`ce255d68…`), `bootstrap/container.py` (`820dd628…`) and `services/identity/consent.py` (`4f70cc7d…`) match the earlier inspected pins. The four definitions do not modify fixture composition, production, current owner records, native permissions or cleanup. Explicit SQL uses the fixture's same observed factory; the biometric service opens its existing service-managed scope within that custody; the fixture remains sole closer.

Inspected ROOT artifact `revocation-four-transaction-green.json` records terminal `058475`, exit 0, **1 passed in 2.53s**, for the same transactional selector after the real setup correction. This is attributed ROOT execution evidence, not an independently run test. The earlier pair recorded one failure/one pass; preliminary executions overlap and are not additive.

No final-86 runtime result was consumed for this source verdict. Final runtime/static/pin evidence and full-goal reporting remain ROOT's responsibility. The amended acceptance target is **4 new + 82 prior = 86 distinct cases**, not 87 and not completion of the deferred controlled-search singleton or full delivery goal.
