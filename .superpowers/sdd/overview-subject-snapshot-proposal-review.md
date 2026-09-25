# Overview subject snapshots — independent proposal review

**Spec: ACCEPT. Quality: ACCEPT.** No concrete source/API/custody blocker found in the five-definition / six-case proposal. This is approval of the reviewed source migration only, not execution or a global fixture replacement.

Reviewed complete proposal SHA-256 `9770b297dc345757576c4989e8421866f7cf81be707afdcc9d2c9c7c7850ff3a`, all five complete original definitions in `test_owner_overview_snapshots.py` at `e980a9ab61811d59000d038bcaa8bdab1c13b874fa715fda8915e95de2e6012c`, the complete actual selector/reconstructor at `639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f`, and the actual accepted profile/metadata/canonical ownership helpers. No Python/import/static/runtime execution occurred.

## Original predicate preservation

Independent text checks confirm every original assertion and `pytest.raises` line remains exact in all five blocks; the `[0, 15]` parameter decorator is unchanged. The totals test's entire measured body compares equal after indentation and the sole factory-context substitution.

- **Totals/no decryption:** the inactive/revoked profile still commits before the original decoder tripwire and statement clear. All seven assertions remain: two subjects, one active, zero pending, no next change, and all three forbidden SQL-column substrings absent. The real selector explicitly rolls back before reconstruction; no setup SQL enters the measurement window.
- **Foreign exclusion/zero UUID:** exact zero UUID, foreign allocation order, household SQL/values and three separate setup commits survive. The assertion remains precisely `{rt.owner, zero}`. The foreign profile remains foreign; no second owner or foreign authority is introduced.
- **Detached snapshot:** exact tuple type, single subject and current owner assertions remain. The real selector returns its existing detached tuple data through the worker, the original rolls back/exits, and reconstruction then occurs. Moving reconstruction after closure preserves the original after-close assertions without carrying a native resource or substituting a model.
- **Inclusive boundary:** the original zero/15 extra-subject inputs, one commit per profile and `extra_subjects + 1` assertion retain the one/16-subject boundary. Sequential setup workers finish before the bounded read exercise; no transaction batching or timeout extension is proposed.
- **Seventeenth subject:** 16 separate committed profiles plus the existing owner produce the actual 17 rows. The real selector's `ValueError` matching `subject_limit` is caught inside the same owned original, followed by the original explicit rollback. Neither a synthetic count nor an outer failed canonical SQL call replaces this transaction boundary.

The actual subject query uses `LIMIT 17` and rejects `len(subject_rows) >= 17`; valid rows are checked against household, class, activity and stored-time rules. The operation query remains real and executes for successful subject-only cases, which deliberately seed no action graph. The reconstructor checks the exact tuple/UUID/string/bool/count/time shapes. This remains low-level selector coverage, not HTTP or current-authority-reader coverage.

## Fixture, ownership and scope

The added `persona_metadata_runtime` is a separate alias of the already accepted fixture. The legacy `metadata_runtime = support.runtime` stays intact. The explicit plugin plus test-local `identity_base` parameters are consistent with the fixture's dependency; no module-wide phase mark redirects the other tests. Existing imports provide the remaining names; the two requested ownership imports are present at valid insertion anchors.

The accepted fixture starts with exactly one owner and supplies the same factory/clock/crypto/observer. Its owner ID differs from the old seed, but every selected owner predicate already references `rt.owner`. The clock's initial time matches the preserved profile seed timestamps; inactive/revoked setup is valid for the real selector. Additional credential/session fixture rows do not add subjects or prepared operations. Owner label differences cannot weaken these tests: labels are never selected, and the totals test additionally forbids their decryption.

`support._accepted_profile` owns only canonical SQL, commits/exits and returns a UUID; wrapping each invocation in an outer `_canonical_await` does not nest workers. The actual selector returns detached builtin tuples with supported scalar values, not Rows, cursors, models or handles. Reconstruction happens outside the SQL callback after original exit. Every read/mutation is under the sole observed factory, with cleanup retained by the existing fixture. No engine, owner, factory, native lifetime, policy, helper or production modification is introduced.

Source scope is exactly five of the module's 21 test definitions; the other 16 remain untouched, including the raw zero-subject case and strict reconstruction case. Of the 19 legacy-fixture consumers, these five account for six cases, leaving 14 definitions / 37 source-expanded cases; none are claimed passed or migrated here. The legacy helper/fixture and action/preparation/external-dispatch behaviors must not be removed or globally redirected by application.

## Handoff boundary

The finite expected expansion is `1 + 1 + 1 + 2 + 1 = 6`. Coherent application and genuine accepted-route verification are appropriate; there is no new production behavior requiring a manufactured missing-helper RED. ROOT must still preserve whole-file untouched regions and obtain actual static/runtime/terminal cleanup evidence. The concurrent metadata helper retirement does not alter this proposal's accepted dependencies, and no outcome of that run is inferred. Whole overview/action coverage, other shared legacy lifetimes, controlled-search/Gate B and installed/home/Phase 1 completion remain outside this source verdict.
