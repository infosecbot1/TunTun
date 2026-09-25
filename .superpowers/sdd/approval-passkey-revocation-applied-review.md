# Independent applied passkey-revocation review

Verdict: **SPEC ACCEPT; QUALITY ACCEPT. No blocking source findings.** Applied source implements accepted revised proposal `441ffbeb…`, with harmless formatter changes and one justified unused-import removal. Saved static and bounded native evidence also support acceptance of this singleton migration.

Read the complete supplied diff, ROOT's implementation plan and verification script, and current applied import/helper/target sections. Independently hashed the current source and frozen before-image and compared the actual before/current text-diff hash with the supplied diff: both are `2ab0729dcb8de98c3272fd8e75ab2d72435452a54c094f6293a61509234a62c7`. The delta is limited to reviewed imports/plugin, optional-custody seed helper, added owned snapshot helper and the one complete target definition; other function/class bodies are outside the diff.

The proposal/review's earlier claim that `build_test_task1_accounting_factory` had other local callers was incorrect. Its only local call was removed by this migration. The applied source has no remaining reference, and searches found no direct repository consumer importing it through this module or the usual `passkeys` alias. Removing that unused import is appropriate and changes no helper default or factory implementation. The defining identity-support module is unchanged. Formatter-only expression wrapping does not change arguments, conditions or transaction scope.

Both previously requested corrections are applied: explicit before-seed phase/factory/initialized/empty-original/open-registration/empty-signal/clock/bound-authority checks, repeated pre-composition empty-original/open-registration checks and exact guard factory identity; and relocation of the producer import into the test after local lockout-support import, leaving only string plugin registration at module level. The partial-module import edge is removed without a shared-module rewrite.

## Behavioral and ownership preservation

The optional `custody` seed argument preserves all old defaults and the legacy `engine.begin()` branch, exact challenge/grant/session SQL, parameter order and consumed/expired choices. The target uses the custody branch and unchanged owner/passkey seed. Its entire sync setup retains original IDs, SQL/value/order, binding HMACs, proof/challenge bytes and timestamps, committed before real runtime construction.

The actual accounting/identity/action-memory graph is composed on the sole still-open factory with the real bound authority before its first original. Public source attach/commit, stage, sealed read/rollback, authenticated request open and generation-one assertion remain. The genuine `ActionAuthoritySubjectRevocationHandler(closures=_action_closure_writer())` is unchanged.

The first mutation interval retains exact request deletion, damaged snapshot, `ValueError` type/message and raises scope, all seven changed-table assertions and unchanged session-authority/action/request/event assertions. It unconditionally rolls back before the complete baseline comparison. The second interval invokes the same real handler/arguments and commits. The final callback preserves all ten queries in order, converts each row to a tuple inside the worker and returns only detached tuples/scalar count; the read original rolls back before all ten original final assertions. `_revocation_state` remains an unchanged detached dictionary-of-tuples snapshot. The deletion callback returns `None`.

One canonical task owns setup and every direct original; owned helpers preserve allocation/close identity and release checks. No local factory close, second factory, registration reopening, replacement authority, new task/timeout/retry or manual engine/path cleanup appears. The fixture remains the sole terminal closer. Exactly one original singleton test is migrated.

## Verification evidence and limits

Read the saved `approval-passkey-revocation-static.json`: it preserves the expected pre-change RED `b20989`, initial `c8780f` unused-import/format failures, and corrected `d1f252` exit zero. The final output passes exact twenty SQL calls, seed SQL, original assertions/raises, unchanged other definitions and single-factory owned shape, plus Ruff and format checks. I read `/private/tmp/tuntun-passkey-revocation.sBLi8h/verify.py`, whose comparisons support that stated scope, but did not execute it. The verifier's baseline-preservation predicate is broad; the actual applied baseline equality and failure scope were also checked directly in source here.

Read the saved `approval-passkey-revocation-native4.json`: fresh-process, target-first execution followed by the producer composition, direct-memory composition and identity-services composition controls terminated in session `73354`, output `5d03d6`, exit zero: **4 passed, 1 warning in 3.58s**. The recorded warning is the LangChain pending-deprecation warning. Target-first collection/runtime is useful evidence for the import-order correction. This does not establish whole-module or broader runtime coverage, and I did not rerun it.

Read the complete `approval-passkey-revocation-final101.json` before/after manifest: it records only the passkey module changing from `0a6d6f33…` to `394cd970…`, with 100 unchanged files, including the previously accepted event/revocation modules. Independently rehashed the current target and shared worker/custody/provider files; their pins agree. I did not independently rehash every manifest entry.

| Artifact | SHA-256 |
| --- | --- |
| Applied passkey module | `394cd9708eb5231de5764d5fbbc66e9126dc2949548a1e502ef676db77c10c70` |
| Frozen before-image | `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3` |
| Accepted revised proposal | `441ffbebc03b8359513853f751fabd617e465a4edb91fe1513aeb59f7bf9fb25` |
| Supplied and actual applied diff | `2ab0729dcb8de98c3272fd8e75ab2d72435452a54c094f6293a61509234a62c7` |
| Saved static evidence | `70db5b4ecfa2b36ed843bbbe4b875542579efe5341c1c4627ff4524608ca0060` |
| Saved native-four evidence | `9a48a0d9e5f591d58093e010997604d064c4f6a02428a1cc566e0b60040b42a3` |
| Saved final-101 manifest | `f5bef09046408b41ab3b5c0321748d5a203b3bb317197f0c7bb18d1d71b14665` |

Shared worker/custody/provider hashes remain their accepted pins. Only shell source/search/hash/text-diff reads and this Markdown write were performed; no Python/import/static/native/test/Git execution or source edit.
