# Search route entry lifetime extraction — Stage A report

## Status and scope

Stage A source implementation is complete for the two released Python paths:

- `tests/fixtures/search_route_entry_capture_lifetime.py` (new shared helper)
- `tests/fixtures/search_route_entry_factory_capture_probe.py` (factory-only consumer refactor)

No caller, constructor probe, production path, other helper, or test selector was edited. This is a source-only implementation and self-review. It is **not runtime-qualified**: imports, collection, tests, lint, formatting, native execution, and disk guards remain pending ROOT as required by the binding brief.

## Implemented extraction

- `run_entry_capture_child(tmp_path, *, module_name, scenario, label)` now owns the unchanged environment, `PYTHONPATH`, child command, 40-second deadline, exact-child kill and 5-second reap, zero-exit checks, scenario/PID/process-group JSON check, surviving database-file check, and stderr forwarding. The factory wrapper retains its fixed `factory_failure` assertion, passes its own `__name__`, and preserves the literal `entry factory` diagnostic label.
- `run_entry_capture_probe(root, *, run_body, require_domain, retained_roots)` now owns the prior database/root setup, selected-capture correlation, graph and inventory snapshots, root and physical-release validation, close delegation, real M/task/cause/drain/fault validation, C-first database registration, and real finalizer refusal.
- `_require_factory_failure(state)` remains in the factory probe. It contains the complete original factory-specific failure predicate plus the factory-only saved-outcome and committed/rolled-back complete-outcome predicates. It receives the fixed state dictionary and has no return value that can authorize common processing.
- Native dependencies remain child-lazy. The only new module-level dependency of the parent-facing factory module is the shared helper, whose own module-level imports are standard-library-only.
- The shared runner independently derives the cleanup task from `cleanup.owner`, verifies its identity against the captured cleanup owner, reads the native `_Result`, derives C from `_Result.error`, and verifies C against captured primary evidence before inserting either value. The same correlation is reused for post-M validation and the first-C finalizer refusal.

## Complete old-to-new assertion and call-order map

Line references in the first column are from the saved 394-line beforeimage at `.superpowers/sdd/entry-constructor-before/search_route_entry_factory_capture_probe.py`. New references are from this report's source self-review.

| Old factory lines | New location | Preservation account |
| --- | --- | --- |
| 1–18 | factory 1–21; helper 5–11 | Factory documentation, fixed scenario, and module-root retention remain. Launcher-only standard-library dependencies and repository root move to the helper; no native dependency is imported at module scope. |
| 21–50 | factory 24–31; helper 14–48 | Wrapper signature and fixed-scenario assertion remain in the factory. Environment copy, bytecode guard, resolved `PYTHONPATH`, exact `python -B -m <factory module>` command, cwd, pipes, text mode, unchanged session mode, 40s/5s deadlines, exact child kill/reap, exit assertions, JSON identity assertion, DB survival, and stderr forwarding retain their order. Passing `label="entry factory"` preserves both diagnostic strings. |
| 53–83 | factory 34–40 and 145–155; helper 51–74 | Factory-only types/body move to child-local factory functions; common native utilities and database fixtures move to child-local imports inside the async helper. The factory remains the sole caller and supplies the same body callable and module retention list. |
| 84–107 | helper 76–99 | Database context entry, unique custody selection, engine/pool/factory/lease capture, evidence dictionaries, current-body-task assertion, full retained-root tuple, and saved close binding are unchanged and ordered identically. |
| 109–132 | factory 42–66 | Case/owner/record/slot/body-task/route/adapter/signals identities; empty signals/network calls; owner and adapter inventory identity; original factory/lifecycle restoration; producer handoff; route finish; and absence of pending probes are preserved in the same predicate order. |
| 134–158 | factory 68–92 | Genuine cleanup/owner/settlement identity, terminal owner task, task/result/settlement identities, exact `_Result`, exact `_EntryFault` type and arguments, route/factory task/error identity, distinct cancellation, exact cancellation arguments, and exact note tuple remain in order. |
| 160–187 | factory 94–121 | Empty local originals, singleton attempt, owner/cursor/start identities, all `None` attempt fields, unchanged false state flags including `entry_settled`, independent completed settlement, same-token `no_transaction` acknowledgment, slot acknowledgment fields, exact cursor, exact source IDs, and non-None `before` evidence remain unchanged. |
| 189–203 | factory 123–136 | Cleanup start/setup/fallback/scope/cause generations, failed closing record state, cleared record/slot fields, attempted-not-retired state, lease presence, completed producer, and both completion markers remain unchanged and ordered last in the strict factory body predicate. |
| 204–244 | helper 101–141 | Database roots, closed registration, database/record/setup/subject/original identities, bridge/tracker/session/admission/source/provider/process graph, process-vs-turn distinction, lease/factory/path/epoch identities, exact saved graph, and capture custody membership move unchanged to common root validation. |
| 245–248 | helper 142–145 | The three exact inventory-list identities remain common and unchanged. |
| 249–260 | factory 138–142; helper 146–155 | `_same_items`, exact `AsyncUnitOfWork` type, cross-inventory identity count of one, terminal release, cleared task/sync ownership, released lock/owner claim, unlocked factory, and no quarantine remain common. Saved outcome equality and exact committed-or-rolled-back complete outcome acceptance remain factory-only. The outcome checks are the tail of each mandatory factory-domain call; common identity/physical checks immediately follow, with no await or mutation between them. |
| 262–272 | helper 169–179 | Nonselected close delegation, close observation tuple, and incomplete/primary close delegation remain unchanged. Incomplete body/harness paths still delegate without custody insertion and subsequently fail the completeness gate. |
| 273–303 | helper 180–210 | Exact one-close/body-task assertion, unique selected-capture correlation, capture/native evidence identity, graph snapshot, three nonempty/distinct inventories, and saved item/outcome snapshots retain their order. |
| 304–313 | helper 211–221 plus 157–167 | Mandatory factory-domain validation and common validation run before unreleased-state checks and empty database custody. The new defensive helper then independently correlates actual `cleanup.owner` and native `_Result.error`; those actual values are appended in the original task-then-error order, followed by the close marker and exactly one awaited saved close. A missing or raising domain checker cannot reach insertion. |
| 315–340 | helper 223–262 | Clock construction, initial root check, monkeypatch context, native observation, observed-root retention, close patch, body call arguments/keyword evidence, `BaseException` capture, completeness gate, causal chaining, and escaped-root retention keep their prior order. Only the permitted domain-neutral incomplete-close wording changes (`factory` to `entry`). |
| 342–360 | helper 264–282 | Each failed-close check begins with mandatory domain validation and common validation, then independently recovers actual task/C. Exact close tuple, released-body/unfinished-session state, terminal M, M identity with escaped error, exact safety-blocked arguments and cause arguments, separation from C/body primary, `[C, M]` errors, and `[cleanup.owner, finish_task]` tasks remain unchanged. |
| 361–375 | helper 283–297 | Exact singleton manager/barrier cardinality, terminal tasks with identical M, unchanged background check, coordinator health/state/active turn/binding/drain, tracker turn binding/drain, exact cleanup-request fault, and empty tracked attempts remain unchanged and ordered after M/task validation. |
| 377 | helper 299 | The post-M failed-close validation remains inside the monkeypatch context. |
| 378–385 | helper 300–308 | The real context finalizer remains outside M's catch/patch scope. Actual C is re-correlated, the real `__aexit__(None, None, None)` is called once, the raised value must be that first C, and the full mandatory domain/common/M validation repeats after refusal. |
| 388–394 | factory 158–164 | Main dispatch still unpacks the same arguments, checks the fixed scenario and absolute existing root, runs `_probe`, and prints the same scenario/PID/process-group JSON. |

## Boundary-order audit

The selected-close path remains:

1. reject/delegate nonselected or incomplete closes;
2. prove the exact selected close and snapshot graph/inventories;
3. run the mandatory factory domain checker, then common root/release checks;
4. prove pre-close state and empty database custody;
5. independently recover actual cleanup.owner and C;
6. append task then C, mark observation, and await the saved close once;
7. require complete body/harness/close evidence;
8. validate domain/common state and real M/task/cause/drain/fault state;
9. leave the monkeypatch context;
10. invoke the real database finalizer, require refusal by actual first C, and repeat domain/common/M validation.

There is no optional checker, expected-exception input, outcome mode, suppression flag, replacement task/error/capture, setup hook, recovery path, fault reset, or deletion. The state passed to every domain call contains exactly `database`, `body_task`, `evidence`, `native_evidence`, `closes`, `observed`, `context`, `custody`, `engine`, `pool`, `factory`, and `lease`.

## Source self-review and concerns

- Reviewed both complete edited Python files against the complete saved beforeimage and the accepted independent plan review.
- Accounted above for every old source range and every original assertion family, including the split inventory loop and all three mandatory validation boundaries.
- Confirmed by source inspection that the factory is the only consumer in this stage, its public wrapper/scenario/main marker remain, and the literal launcher label is unchanged.
- Removed extraction-leftover unused factory aliases; no production or nonreleased Python path was changed.
- No source-level blocker or unresolved design choice remains.
- Runtime qualification is intentionally outstanding. ROOT must supply the prescribed source/diff review, no-cache Ruff, immutable-target guards, focused original factory singleton, and independent evidence review before Stage A can be frozen.
