# Process-only search inputs — independent applied-source review

## Verdict and reviewed boundary

**Spec: accept. Code quality: accept. Final bounded evidence: accept, with no unresolved discrepancy.** This does not approve search capture/session support or broader readiness. The final evidence addendum below audits ROOT's saved results separately from the source review.

Read the complete implementation proposal, both actual shared files and both new tests; compared the complete shared files against the original snapshots using pure-text reconstruction. Also read the actual process lease/binding contracts and the three actual capture entry routines. No Python, imports, tests, native/lease operations, Git, network or cleanup were run, and no Python/checkpoint file was edited.

The proposal currently hashes `cce0ed7a48e58dce08e58d889fd355c5c195f1cc890cf72c4ba01138bd51566a`; its adoption record is prose, not an extra code change. Current source pins:

| File | SHA-256 |
| --- | --- |
| `tests/fixtures/owner_lockout_custody.py` | `8a268925bfef967a7727cdd7ecd91d3a16d27f44b39c19f38adb4e7e41993c24` |
| `tests/owner_lockout_support.py` | `36a20b9eafd9ed23ba1d3be7624cd6ed7e742bf94ee843c08ed39c405cbb9d6f` |
| `tests/unit/test_search_process_custody_control.py` | `bb44cf9d2af3465e4acdce8f723492ad21e648a0e2d0c8abf49447fe23b29f96` |
| `tests/integration/storage/test_search_process_inputs_accepted.py` | `d49dd857b865311dd28975b4b3d6381912f329a7a2dd4c791fc8dc909cb1298d` |

The original snapshots still match `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956` (custody) and `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10` (support). Production lifecycle/binding and existing capture helper hashes match the proposal's original pins (`90d6056f…`, `9c77b3c0…`, `ec8a488e…` respectively).

## Exact reconstruction and old-phase preservation

- Applying the proposal's custody import patch, six complete added definitions, and complete closer replacement to the 14,814-character original yields the **entire 20,930-character actual custody file exactly**, including whitespace and EOF. The 11 other original definitions are unchanged. `new_owner_custody`, the allocation observers, native/original proof, same-task original close and `owner_original` are not rewritten.
- Removing only `_require_owner_search_process_only(custody)`, the per-path `_require_owner_search_held(custody)`, and `_release_owner_search_inputs(custody)` calls from the applied closer reproduces the **original closer byte-for-byte**. Its actual factory shutdown task/root/wait/result checks, quarantine/active-owner/lock checks, three observation gates, all observed-engine disposals, patch undo, exact-path unlink, primary exception handling and custody removal remain in their original order.
- Applying the proposal's **six support context hunks** to the 106,217-character original yields the **entire 106,753-character actual support file exactly**. There are still 44 top-level definitions/classes, no additions/removals, and all 43 other definitions compare unchanged. `_close_fixture` and the outer `except BaseException`/`finally` are unchanged.
- The phase condition alone acquires the optional lease after successful dispatch/observation and before the main engine. The new phase shares the existing owner seed, accounting factory, real identity/facade composition, first credential original, enrolled fence and zero-qualification checks. Binding/view publication occurs only after those existing steps. Old `identity_base` still returns the same field values/objects; introducing local `base` and the false new-phase branch does not attach search fields there. The guest, action-evidence, services-only and subsequent recovery branches are unchanged. Old phases create no optional process record, lease, epoch or binding.
- The genuine positive is **exactly** the proposal's complete file (2,200 characters). The unit file differs from its proposed complete file only by the reported **three SIM300 equality-operand reversals and two layout changes**. Independently applying those five exact textual adjustments reconstructs the complete 13,223-character current unit file. The reversals compare the same builtin lists containing the same modeled custody object; no oracle or branch changes.

No unrecorded source correction or neighboring-definition loss was needed to obtain these results. The reported atomically failed patch is not inferred from current bytes; current reconstruction demonstrates that no residue from it is present in the reviewed final files.

## Acquisition, partial setup and release safety

1. **Root before acquisition:** the optional attempt record (database, exact lock path, UUID epoch, stage/error and later exact roots) is stored in already-rooted owner custody before `CoreProcessLease.acquire`. The exact returned lease is stored before type/held validation. `BaseException` from acquisition/validation records `acquire_failed`, retains the actual error in ordinary custody errors, and prevents main-engine progress. An unreturned lease is not treated as absent-resource/release proof; the actual production acquire path's strong registry remains responsible for any unresolved descriptor it retained.
2. **Exact tuple, not a new owner:** bind accepts only the existing initialized exact factory. The real `_SearchProcessBinding` validates the actual lease, database-root lock and nonzero epoch; its exact object is retained before constructing the frozen view. Gate A verifies binding/view factory/lease/epoch identity and database/path equality. Neither constructor allocates an engine/original/session/task.
3. **Partial pure setup remains cleanable:** after successful acquisition, absent binding/view is permitted only as a partial setup state; a view without binding is rejected. A stored binding with failed view construction is still validated. These cases do not bypass the unchanged original/native/partial-factory gates. Conversely, acquisition errors, ordinary retained errors, unreleased originals, or any explicitly recorded unsupported root stop before shutdown/unlink/release. The unchanged `_close_fixture` also records any unsettled canonical worker before invoking this closer.
4. **Held through destructive tail:** the actual original lease is proved held at Gate A and again before each of the existing exact database/WAL/SHM unlinks. Only after proved factory shutdown, all observed-engine disposal and those unlinks does the code call `release_after_shutdown`. The process-lock path is not in the three-path unlink set and is not deleted.
5. **Positive release proof before removal:** the production method sets `released`, clears failure and `_held`, and discards strong native custody only after actual unlock/close return. The fixture checks the real registration stage, absence of failure and `_held is False` before marking its process record released and removing ordinary custody. Shutdown, unlink, release, postcondition, or cancellation failures retain custody and preserve the original primary/cleanup behavior. There is no internal retry or unconditional outer release. A failed unlock/close may have uncertain native state; retained custody is **not** falsely described as proof the OS lock remains held.

New production imports expose no test-module back edge and add no acquisition call at module import. Exact constructor/private-field use matches the actual production implementations read here.

## Supported-use limits and oracle quality

The frozen view exposes `uow_factory/database/lease/epoch/binding`. Its explicit `factory` property raises `owner_fixture_search_capture_unsupported`. All three actual supported capture entries first evaluate `database.factory`, before session allocation, capture-root registration, original acquisition or await. The three negative controls call those real entries, trap any attempted session constructor and compare existing capture-root identities. They therefore exercise the stated early denial, not a copied rejection function or successful fake authority.

This is **not** a universal capture prohibition. The outer existing case still exposes its real factory and custody, and a caller could construct a different adapter. `unsupported_roots` rejects explicitly registered records even if apparently completed; an empty list is not historical proof that arbitrary unsupported work never ran. No observation shim, capture cleanup, session-finish task, operation/route/budget producer or generalized search-use capability is introduced. This accurately preserves the narrowed supported-use contract.

The seven no-native definitions expand to 14 controls: old path 1; modeled success 1; no-return acquire failure 1; partial setup 2; Gate A/original obstructions 3; tail failures 3; real capture-entry denial 3. Recording lease/factory/binding/engine and registry/unlink substitutes are explicitly models and establish no native acquisition/release result. The factory forbids original allocation; unlink is a strict recorder over only the modeled three paths. Restoring the isolated modeled custody-list binding is not asserted to close native state. Assertions distinguish primary retention, no tail progress, held-through-unlink event order, and no release retry rather than manufacturing successful cleanup.

The accepted positive uses exactly one tracked canonical exercise, one actual owned read original and real `_SearchProcessBinding.require_start` inside its real SQL worker. The callback returns a tuple of the two scalar counts, not a Row or live result. It checks zero lockout runs/qualifications, explicit rollback, terminal outcome/release, still-held process lease, and ordinary native observation. No real lease, factory, original, authority or release collaborator is replaced. A full pytest pass including the unchanged fixture finalizer will therefore exercise the actual final release gate, but not any capture/session failure cleanup.

## Runtime-evidence boundary

Read the saved controls records: expected API-selection RED `54fce2` is a summarized record of 13 missing-API failures plus the unchanged default-path pass; GREEN `0d3c80` contains the terminal output for 14 passed in 0.17 seconds. They are no-native control-flow results, not native failure-injection proof. The redundant native unsupported-phase RED was explicitly optional in the reviewed proposal and omitted; no such execution is claimed.

During the initial source review ROOT reported the genuine singleton's terminal `c79436`, exit 0, one pass in 2.34 seconds, and explicitly disclosed that its saved terminal is a transcription rather than raw bytes. I subsequently read that artifact and confirmed the transcription label. I did not run the singleton or infer the then-running combined selection's outcome. The following addendum separately checks that now-completed combined record. No full-search migration, family qualification, production readiness, installed/home operation or full-goal completion follows from this slice.

## Final evidence addendum — 105-case selection

Read complete `search-process-root-verification.md`, final result/launch/pins/statics/inventory and singleton artifacts. **The bounded final record is consistent with the reviewed source.** No new runtime or shared-source edit was performed for this addendum.

- Final result and launch agree on exact `cmd`, ordered nodes and initial chunk `746d8b`, session `13323`. The result retains last poll `ec6647` and terminal **`c96db2`, exit 0, 105 passed, 2 warnings, 107.39 seconds**. Unlike the explicitly transcribed preliminary singleton, this final record contains the terminal output including both warning texts.
- Independent comparison finds **60 unique selectors = 1 genuine process-binding singleton + 1 no-native module selector (14 cases) + exactly the prior enrollment selection's 58 selectors (90 cases), in unchanged order**. Both prefix entries are absent from the suffix; no base-selector duplication or whole-module/child overlap exists. The command contains exactly those quoted selectors. Therefore **105 distinct cases = 1 + 14 + 90; 86 accepted database cases + 19 non-native controls**. Earlier controls/singleton runs overlap and are not added to 105.
- Fresh hash check `add562` matches **all 31 final pins**. Of the prior 25 enrollment pins, **24 remain identical**; the sole intended changed prior file is `tests/owner_lockout_support.py`, `ce255d68…` → `36a20b9e…`. The six additions are custody, two new tests, production lifecycle/binding and the existing capture helper. The latter three remain at their reviewed original hashes. The earlier enrollment target remains `88471b45…`; no remaining-nine migration is included in this evidence.
- Final static records cover exactly the four changed/new Python files: Ruff **`ea329d` exit 0**, format check **`8f1417` exit 0, four files already formatted**. The earlier Ruff/format findings correspond exactly to the five unit-file adjustments reconstructed above. Final105 covers those successor bytes. No AST, mypy, whole-legacy-suite or native failure-injection result is claimed.
- Fresh named-call search `64ad6b` matches **48 textual calls across 22 files: 1 accepted-fixture call + 47 outstanding calls across 21 files**. The saved inventory has explicit `outstandingFiles`/`totalFiles` fields. Comparing the complete line list with the prior inventory shows only the expected accepted-support line shift **2033 → 2038**, not another migrated call. These counts are not tests, bugs, production-reference totals or delivery percentages.
- Saved records supply terminal statuses for ROOT sessions `32249`, `40856`, `40041`, and `13323`. The known LangChain pending-default and pytest support-rewrite warnings are retained. The optional native unsupported-phase RED was omitted, not invented. No broad readiness or full-goal completion is claimed; the process-only supported-use and modeled-fault limitations above remain unchanged after a passing run.

Audited final artifact hashes:

- Result: `7254f438b602b371cbb4ed1da811be89e5150234ada67fe62576f84b9315789f`.
- Launch: `85182f1191545163c9842555e334019dfea8aeae3066355b7de2938eb37c36b1`.
- Source-pin map: `9ab502ca9c185cebceced920a5259b0e4d9dd4d2652b7e8e04ac4d6bb0c148ed`.
- Statics: `ac4d5168bbde86d0f3bc8cf1ebc622ddddf15655b6a81a9029ce59151662cac1`.
- Inventory: `a70efb07582f182eeb3c6be1b2352548f290ce238623d1e37024642623f69e9b`.
