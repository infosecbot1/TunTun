# Owner memory readers Task 1 v2 review

## Spec Compliance

**Verdict: PASS.** The v2 corrections close both Important findings from the original review without changing the accepted authority, schema, or wire contracts.

- The persisted-profile admission gate is now closed and structural. `_profile_json` accepts only active exact `owner`/`adult`/`k2`/`n1` rows, requires a safe positive authority generation, requires canonical guardian UUID plus safe positive guardian generation for children, and requires null guardian plus exact zero guardian generation for adults (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py:372-403`). Projection-only `guest`, unknown classes, Boolean/overflow generations, and malformed adult/child guardian shapes therefore fail as source corruption.
- The gate is applied to both actor and target in the same worker read before `visible` can become true (`memory_projection.py:515-535`). The same helper validates the authority guardian before consent is consulted (`memory_projection.py:576-580`). Thus the correction does not create a second policy engine or depend on decrypted label/persona data.
- Legitimate adult targets still reach the adult matrix, including private-self, household-adult/all, and policy handling (`memory_projection.py:639-660`). Legitimate child targets retain their exact signed authority, guardian, consent, and audience checks (`memory_projection.py:537-654`).
- Historical child evidence cannot fall through to adult authorization: `is_child` remains true for a current child class, historical binding, or signed child authority (`memory_projection.py:529-532`). A valid adult-shaped target with a current signed child authority is classified `stale_child_binding` (`memory_projection.py:562-575`); historical evidence without a current signed authority is blocked before the adult matrix (`memory_projection.py:537-544`). Neither case can yield adult BODY.
- `_validate_receipt` now requires every non-null guardian generation to be an exact integer in `1..2**53-1` (`apps/core/src/tuntun_core/services/identity/consent.py:68-79`). `ConsentCurrentAssessment.__post_init__` invokes that validation for current results (`consent.py:82-104`), and the projector revalidates an exact typed result immediately after the await (`memory_projection.py:587-592`) before it can compare the receipt binding or return `stale_child_binding` (`memory_projection.py:625-633`). The maximum safe generation remains valid; Boolean and overflow values fail closed.
- The correction is isolated from consent semantics: legacy `require_current_in_uow` retains temporal denial before authority/HMAC checking (`consent.py:435-453`), while typed assessment validates and authenticates a present receipt before reporting current or negative temporal facts (`consent.py:455-495`).
- Existing purpose-specific expiry, tri-state authorization, owner/current-active admission, pre-authority body-SQL exclusion, exact body reauthorization, and final structural/claim validation are unchanged by v2.

## Quality

**Verdict: PASS.** The fixes are small, centralized, and fail closed at the source boundaries that own the facts.

- The profile fix strengthens the existing scalar projection helper rather than adding an alternative profile authority. Because actor, target, and guardian all traverse that helper, the invariant has one implementation and one failure behavior.
- The consent fix strengthens the existing shared assessment validator rather than adding a projector-only overflow check. Direct construction and post-await protocol results receive the same bound.
- Focused regressions cover the original exploit shapes through both ordinary shared and policy records and assert zero `content_json` selection (`tests/integration/memory/test_owner_memory_projection.py:547-575`). The legitimate adult matrix remains covered at `tests/integration/memory/test_owner_memory_projection.py:175-214`, and the historical-child/adult transition remains blocked at `tests/integration/memory/test_owner_memory_projection.py:450-490`.
- Direct assessment construction covers the valid maximum, Boolean, and overflow guardian generations (`tests/unit/identity/test_consent_current_assessment.py:138-165`). The fabricated overflowing verifier result exercises the public post-await revalidation path and confirms that it raises before body SQL (`tests/integration/memory/test_owner_memory_projection.py:500-544`).
- The implementer records the all-covered RED of 11 expected failures followed by a focused GREEN of 15 passes, then the full named seven-suite result of **322 passed, 1 warning in 283.62s**. Ruff check and format-check on six files and strict mypy on both source files are reported clean. Root independently verified all six v2 hashes. Source inspection, rather than those reported results alone, is the basis for these verdicts.

## Remaining findings

### Critical

None.

### Important

None.

### Minor

- The covering test run still emits the previously recorded third-party LangChain pending-deprecation warning, and mypy retains its existing unused-configuration note. Neither originates in the Task 1 changes; retain them for the owning dependency/tooling cleanup rather than widening this task.

## Checks and scope

- Reviewed the complete Task 1 brief, normative design, original review, updated report, and frozen v2 diff. The v2 delta is limited to the two production files and the two new focused test files; the original consent/projection tests remain unchanged from v1.
- Traced the changed profile helper through actor, target, guardian, legitimate adult/child, and historical-child paths. Traced the receipt bound through direct result construction and the exact post-await consumer boundary.
- Did not rerun the broad seven-suite gate or duplicate root's hash verification. No unresolved source doubt required an additional synthetic check.
- This review does not cover or accept the separate Task3 action-repository handoff work.

## Assessment

**Task quality: Approved for the root Task 1 gate.** Both former Important findings are repaired with exact fail-closed validation, focused regression coverage, and no new material issue.
