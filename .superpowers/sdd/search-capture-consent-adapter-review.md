# Capture consent adapter — diagnosis and corrected-source review

**Verdict: the three-reference correction is the minimum source-supported fix and is correctly applied. No additional constructor/API blocker was found in the bounded follow-on inspection. This is not native-success or cleanup acceptance.**

Used the systematic-debugging skill to trace the actual failed constructor backward to its supplied dependency and compare the complete real adapter with production composition. Read-only source/artifact inspection and this Markdown report only; no Python, imports, tests, native activity, Git, source edits or retained-state cleanup by this author.

## Actual failure and accountability

Read the complete saved `search-capture-aggregate-native-initial.json`: terminal chunk `55ff4e`, exit 1, one failed test plus one teardown error, two known warnings, 1.79 seconds. Both failures preserve `TypeError("production consent evidence required")` at `container.py:2145`, reached from the existing capture helper's real `_ProductionSearchTurnAuthorityProvider` constructor. The capture/setup error note explicitly retains roots and does not claim cleanup proof.

My original proposal passed `case.services.consents`; this was an authoring error missed by the source review. `ConsentService` supplies subject receipt read/mutation methods, not the search provider's five-argument `require(household_id, subject_id, session_id, purposes, now)` evidence port. The constructor correctly rejected it. Unit observer/semantic controls did not exercise this actual constructor composition, so their passing result could not rule out this integration error.

The failed scratch/custody is preserved, the prior process is terminal, and no successful teardown, quarantine clearing, owner transfer, reopen or retry of that installation is inferred or proposed.

## Exact real composition and minimum correction

Production already supplies the correct object at `bootstrap/container.py:3436`: `identity_services.consent_evidence`. The identity builder constructs it at `:4549` as `ConsentEvidenceService(consents, guest_consents)` and includes that same instance in the returned service bundle.

Read all of `services/providers/consent_guard.py`. The adapter has no factory, task, clock or key allocation. Its `require` delegates to the actual subject or guest service's `require_current_hmac_valid` with the caller's `now`; it returns receipt-derived `ConsentEvidence` objects and has no default-allow path. The subject and guest services were both built with the existing `identity_uow_factory` and shared real receipt signer, whose root/key ID derive from the same `keys.receipt`. The subject service stores the existing clock. Thus reusing the bundled adapter preserves the exact existing factory, keys, clock/time argument and custody; constructing another adapter is unnecessary.

The complete correction is:

```diff
*** Begin Patch
*** Update File: tests/fixtures/owner_search_capture.py
@@
-        _require(capture.source._consent_evidence is self.case.services.consents)
+        _require(capture.source._consent_evidence is self.case.services.consent_evidence)
@@
-            consent_evidence=case.services.consents,
+            consent_evidence=case.services.consent_evidence,
*** Update File: tests/integration/storage/test_owner_search_capture_accepted.py
@@
-            assert capture.source._consent_evidence is case.services.consents
+            assert capture.source._consent_evidence is case.services.consent_evidence
*** End Patch
```

ROOT applied these three substitutions before this report closed. Fresh source reads show the corrected forwarding, retained-object proof and witness assertion exactly. Current source pins are `owner_search_capture.py` **0a9d0064d883c514d65b69f8956fa882ad203d421c967318dc86b0868afb2daf** and native witness **a093c735da1207094ffacc5326a6ad47f61c1c9ea2bd15167ef8d8ca248f3d27**. Adapter source is unchanged at **e70704651c1e45cddcdaecef7937cbc1dff5f055fea66d8b65206b686670538a**.

No guard is weakened, no new consent is minted, no type is disguised, no synthetic positive is substituted, and no gate/closer/task observer is changed. The ordinary error alias and same-source identity proof remain intact.

## Bounded remaining-constructor check

- Actual source constructor requires exact `SessionManager`, callable synthetic identity input, callable profile projection, callable same factory, real privacy `require_open`/`receipt_id_for`, and callable evidence `require`. The corrected bundle meets the last port; the other supplied objects match the actual constructor. The failed run itself had already passed the actual privacy/tracker/session construction, adult decryption and session-open statements preceding this constructor; it did not exercise later drainage.
- The source's `bind_producer` requires the real `PersonalizedTurnContextProvider` to share sessions, identity, profiles, clock and source. The unchanged existing capture helper constructs and links exactly those instances. The context builder receives the exact `PersonaBuilder` result, and the transcript uses valid existing literal inputs. Prompt trusted-file checks still execute normally; source inspection does not bypass or predict their environmental outcome.
- `ProfileService.get_persona_projection` has the exact supplied signature. With this active adult and no personalization receipt, the real `ConsentDenied` branch selects the existing adult default projection, then rolls back its same-factory original. It returns an exact `PersonaProjection` with the adult role expected by the source. No qualification or fabricated receipt is required for that neutral projection.
- Capture-only preparation does **not** invoke the source's cloud-reasoning authorization `prepare`/`_cloud_reasoning_consent_receipts` path. Consequently a future passing witness will prove correct real evidence-adapter composition, not a granted cloud consent or authorized search operation. The unchanged `_begin` tripwire, no-record/no-slot contract and Gate B exclusion remain necessary.
- Existing actual manager/coordinator/budget task construction and structured-result proof are unchanged by this correction. Source compatibility is retained, but the corrected real witness must still establish their actual runtime/session/native outcomes.

## Required evidence boundary

ROOT should rerun the corrected finite unit selection and, after source review, run a fresh accepted native witness using a new unique scratch installation under the existing native-alone/supervisor/resource rules. That is a distinct accepted resource lifetime, not a retry of failed retained custody. No further source change or expanded matrix is proposed here. Initial `55ff4e` remains a genuine integration failure record; neither historical unit passes nor this corrected-source verdict replaces the fresh native terminal result.
