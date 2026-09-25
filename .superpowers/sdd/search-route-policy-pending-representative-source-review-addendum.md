# Representative source review addendum: registration snapshot

**Spec: PASS for the corrected source gate. Quality: PASS for the narrow correction.** Post-correction runtime remains pending. No remaining-pair activation is authorized.

## Actual failed qualification

- ROOT `002e7a`, session `24873`: exit 1, **2 failed / 4 passed in 10.77s**. Both representatives completed their original bodies but failed before the observed native close call; the three ordinary controls and closed-owner passed.
- ROOT diagnostic `795e67`, session `47235`: **1 failed in 3.33s**. After adding exception chaining, the exact cause is visible at old probe line 392: `factory._registration_closed is registration_closed` failed inside the pre-close state checker. This was not an accepted native E or a changed original-body result.

The old snapshot was taken immediately after creating the DB fixture, before first original allocation. Native `AsyncUnitOfWorkFactory.__call__` at `async_unit_of_work.py:675–678` sets `_registration_closed = True`; accepted capture setup allocates its first real original at `search_subject_capture.py:205–206`. Therefore the old false snapshot crossed a normal native setup transition. This was a probe invariant defect missed in the initial source review, which did not establish runtime qualification.

## Correction reviewed

Current probe line 545 snapshots the actual flag at the close seam, after original setup/body/finally activity and immediately before the retained-state checker. Line 391 requires `factory._registration_closed is evidence["registration_closed"] is True`. The same checker runs before the saved native close, after exact E refusal and after actual database finalizer refusal. It thus proves established native registration closure remains unchanged over the intended interval; it does not reset or mutate the flag or permit both values.

Lines 574–581 replace the prior body/close completion assertions with the logically identical rejection condition, raising a diagnostic AssertionError chained from `escaped`. This exposes the real cause without relaxing completion, exact E, one-call, identity, native-state or finalizer acceptance.

All original body behavior remains frozen. Fixed status-original-pending E, DONE/None attempt settlement, ACTIVE retained graph, no finish/body release, exact error custody and normal child termination requirements are unchanged. No new native operation or source mutation is introduced. ROOT may rerun the exact released six selections; no passing result is inferred here.

## SHA-256

- Corrected probe: `0437141a23ab8bfda7dcbab3cd004550a8b40b64928356404b23ca858d5c4bc4`
- Unchanged policy: `317687076f9a5c04d513e2d878e3c9684eb2f9bd254f3f66f5612ded0e4273db`
- Initial terminal: `be783bd76ee80eb710dcb6248d2e8a912260799a9641733b9892ec50d2c7661a`
- Diagnostic terminal: `8da4c4220b8417781f5bd6bc7a838bd75df15e1ebe93dfd2ddff333e3552251e`

Source/trace reads only; no reviewer runtime, imports, lint, formatting, Git or source edits. The systematic-debugging skill informed the diagnostic-first review: the actual chained failure and native allocation transition, not an alternate accepted outcome, justify this correction.
