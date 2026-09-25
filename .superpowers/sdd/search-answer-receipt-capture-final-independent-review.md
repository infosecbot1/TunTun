# Answer/receipt capture: final independent source review

## Scope and evidence

Source-only review of the four frozen paths below against the complete approved repair plan, prior independent review (R1/R2), both complete existing-file beforeimages, their full diffs, and both complete new child/parent tests. Relevant unchanged native answer-fixture release and operation-handoff task construction/result paths were also inspected. No runtime, imports, collection, formatting, linting, database operations, or source changes were performed by this reviewer. The borrowed-capture files remain untouched.

| Reviewed path | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_answer_shells.py` | `79164d73008a9effb946caa39e60608e6bbc9e6eac2f6f78dd5452cbfc8e94b2` |
| `tests/integration/search/test_search_receipts.py` | `348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25` |
| `tests/fixtures/search_answer_receipt_capture_fault_probe.py` | `37d97e3e3364265002975275364f1dd77db03ee197cb0124ce9982da2233c031` |
| `tests/integration/search/test_search_answer_receipt_capture_faults.py` | `11b98882a50969b931763676ea2dd2aa4329d5555873296af86e2200bf7f8315` |

Beforeimages: answer-shell `c48dc071e96829b5f83dc705360e0ee7d30ba2bc0b1ff65b4505f05404a4ca44`; receipts `733178ac1f90fe2bb1c4f9a07726fed33d6c973aa54c85c6582f11162adde180`.

## Spec review: PASS for this bounded repair

No remaining actionable spec finding was identified.

- **R1 closed — installation-error identity and custody.** In `test_search_status_answer_shells.py:76–89`, all observation state is initialized before the observer executes. Any observer/partial-installation exception is saved and retained in the real database error list inside the native answer-fixture scope, before that fixture unwinds. The final audit at lines 168–172 raises that exact saved object on incomplete installation; it cannot replace it with an uninitialized-field error. Lines 91–105 preserve the outer primary and use an opaque built-in note for a secondary audit failure.
- **R2 closed — body-primary preservation during counted-original drain.** Lines 277–297 save the actual body exception, retain the actual native `aclose()` exception first, propagate that cleanup error when no body primary exists, and otherwise preserve the exact body primary with `BaseException.add_note`. They do not call an overridden instance `add_note`. The unprepared branch at lines 298–300 retains its original same-task drain semantics.
- **Authentic captured identity and original custody remain separate from operation counters.** Lines 115–120 require the correlated native context, subject, session manager/admission, tracker/adult, source, and database factory. Lines 127–148 observe actual allocation and pre-entry, append each operation original once to the persistent capture list, and reject duplicates rather than remove them. Lines 173–178 audit exact multiplicity, actual entry, and native terminal release. Resetting the local counted list at line 266 does not replace `capture.originals`.
- **Cleanup task custody is native.** Lines 150–165 call the actual `_request` before capturing the returned cleanup and its actual owner task, retaining that task before the caller can wait. Lines 179–187 distinguish setup failure, missing/pending owner, task exception, and the returned native result's error; a completed task alone is not accepted as cleanup success. No task, acknowledgment, terminal result, source, or release proof is fabricated.
- **Activation scope and original assertions are preserved.** `test_search_receipts.py:266` is its sole change: `_owned_receipt_case` opts into captured mode. `_case` remains default-unprepared and selects the exact captured context only for captured mode (`test_search_status_answer_shells.py:191–204`). The existing receipt and answer-shell test bodies, native outcomes, counts, raw/accounting snapshots, privacy checks, and positive ordinary-close assertions are unchanged.

## Quality review: PASS

No remaining actionable identity, primary-preservation, task-custody, or test-validity gap was identified within the released four-path scope.

- The four child scenarios in `search_answer_receipt_capture_fault_probe.py:32–37` exercise distinct real boundaries, not broad expected-failure wrappers. The identity case changes only the fixture-side context reference; partial installation fails at the third actual hook after the first two were installed (lines 77–114). Both prove that the body never runs and that the precise installation error survives native fixture finalization (lines 182–205).
- The counted-close cases fault the exact native result-source release of a real, entered, rolled-back original, after its SQL connection/lock release but before terminal exit completion (lines 116–170). Assertions establish the real pending original, exact target/count/entry identity, retained native capture roots, absence of an invented finish task, and actual pending-original cleanup error (lines 206–235). The primary case uses an exception whose instance `add_note` raises; the escaping exception must still be that original primary. The no-primary case must escape with the precise cleanup error.
- Broad exception capture in the probe is followed by exact identity/type/arguments and native-state checks; it does not let an unrelated error satisfy a scenario. The actual database context finalizer is invoked outside the original exception handler and must raise the first retained exact error (lines 237–269). Factory/epoch/engine/pool roots and unchanged full database snapshots remain checked. Fault removal is not followed by a retry that manufactures release or clears custody.
- The parent `test_search_answer_receipt_capture_faults.py:16–65` uses a fresh exact child for each sticky-error scenario, requires normal zero exit and matching scenario/PID/process group, and reaps that exact child. Timeout kills only that child and fails the test; it cannot become a passing containment result. The child's success payload is printed only after its real async scenario returns normally.
- Observer patches are scoped to the fixture and filter the genuine factory, transaction lock, and handoff. Existing capture/answer/native production helpers are reused rather than reimplemented. The two existing-file diffs are narrowly bounded to the adapter and receipt opt-in.

## Runtime boundary and remaining dependency

ROOT separately reported terminal results on these unchanged hashes: four exceptional cases GREEN (`f529b2`, 4 passed, 12.60s), eight non-close receipt cases GREEN (`bd2572`, 8 passed, 10.85s), and prior answer capture/default plus fault cases GREEN (`3e3fa0`, 7 passed, 13.29s). These are ROOT-reported runtime evidence, not runs performed by this source reviewer.

This review does **not** declare the entire receipts module GREEN. The two positive ordinary-close cases still require approved authentic terminal-source/Gate B/D authority. Their success assertions remain unchanged; neither this approval nor the exceptional child tests authorize converting them to negatives, fabricating durable cleanup proof, resetting faults, or changing production behavior.
