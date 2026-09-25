# Stage A independent source review

Spec: **PASS**. Quality: **PASS**. No blocking source findings.

This verdict covers only the released shared lifetime helper and mechanical factory refactor. It is not runtime qualification or Stage A freeze approval. ROOT's focused original factory singleton, runtime evidence review, and final freeze remain separate gates. This reviewer ran no Python, imports, collection, tests, lint, formatting, network, native operations, Git writes, or deletion, and edited no Python files.

## Reviewed identity and scope

Read the binding extraction brief, implementation report, complete 394-line saved beforeimage, complete 832-line review patch, and both complete final Python files. Verified SHA-256 directly from disk:

- Review patch: `6924b529c7a8bb9c118f7287d0d6d55a28d3166385dafe1a926b6e31664f26a2`.
- Saved factory beforeimage: `93fd69702975e8f90f4d8006e0dcfe4d1603b83ce3808a5ab3a3bee5d92488d5`.
- Final helper: `ab8d24532376da0b05bebf18c98dee5a628cd071515c680ca8f2f02e1a0615e4`.
- Final factory: `1d7bbe61af01383c0f4a29f6f8cdb13559d2b8029819266f93a635366333f537`.
- Unchanged caller: `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`.

Read-only checksum verification of the old 52-entry `search-route-entry-factory-source.sha256`, excluding only the released factory path, passed for all 51 immutable entries (tool output `743784`). Source search under tests finds the factory as the sole consumer of both shared entry points. This guard establishes the listed immutable paths, not an unsupported claim about every unrelated dirty file in the worktree.

## Assertion and ordering preservation

In the table, old refers to `.superpowers/sdd/entry-constructor-before/search_route_entry_factory_capture_probe.py`; factory refers to `tests/fixtures/search_route_entry_factory_capture_probe.py`; helper refers to `tests/fixtures/search_route_entry_capture_lifetime.py`. Line numbers below are final formatted source locations and supersede the implementation report's pre-format helper offsets.

| Old source | Final source | Independent review result |
| --- | --- | --- |
| 1–18 | factory 1–21; helper 1–11 | Fixed scenario and owning module retention list remain. Launcher dependencies move to a module with standard-library-only top-level imports. |
| 21–50 | factory 24–31; helper 14–46 | Same scenario assertion, resolved environment/PYTHONPATH, executable and `-B -m` invocation, cwd, pipes, text mode, session choice, 40s timeout, exact child kill and 5s reap, zero exit, exact scenario/PID/PGID JSON, surviving DB file, and stderr forwarding. Factory supplies its own `__name__` and literal `entry factory`, preserving launch target and diagnostics. |
| 53–83 | factory 34–40 and 145–155; helper 49–72 | Imports remain child-lazy. The same body is fixed in factory source, with the same checker and owning roots list supplied to the runner. |
| 84–107 | helper 74–97 | Same database entry, unique custody selection, engine/pool/factory/lease values, evidence dictionaries, current task assertion, retained tuple, and saved close binding, in order. |
| 109–132 | factory 42–66 | All case/owner/record/slot/task/route/adapter/signals identities, empty signals/network calls, original inventory identities, restored factory/routes, producer handoff, route completion, and absence of pending probes retained. |
| 134–158 | factory 68–92 | Cleanup/owner/settlement/task/result identities, terminal task, exact `_Result`, exact `_EntryFault` and arguments, route/factory error/task identities, distinct body cancellation with exact arguments and notes retained. |
| 160–187 | factory 94–121 | Empty local originals, singleton attempt, task/cursor/start identities, all None fields, all false flags including `entry_settled`, distinct completed settlement, token/no_transaction acknowledgment, exact cursor/source IDs, and before evidence retained. |
| 189–203 | factory 123–136 | Start/setup/fallback/scope/cause/generation checks, failed closing record, cleared fields, attempted-not-retired slot, lease, completed producer, and both exact completion markers retained in their original predicate order. |
| 204–244 | helper 99–139 | Complete database/root/process/turn graph and saved graph identities retained, including capture custody membership. |
| 245–260 | helper 140–153; factory 138–142 | Exact three inventory-list identities, item identity snapshots, exact `AsyncUnitOfWork` type, unique cross-inventory occurrence, physical terminal release, cleared task/sync/lock/owner state, unlocked factory, and no quarantine remain common. Strict zipped saved outcome equality and committed-or-rolled-back complete acceptance remain factory-specific. No original predicate was dropped. |
| 262–303 | helper 167–208 | Nonselected and incomplete/primary closes delegate unchanged. Selected close remains unique, on body task, and correlated by database/record/originals. Same capture/native evidence identity, graph snapshot, three nonempty distinct inventories, and saved item/outcome tuples. |
| 304–313 | helper 209–219; 155–165 | Domain then common validation still precede pre-close/empty-custody assertions, task-then-C insertion, close marker, and one awaited saved close. Independent actual owner/result/C correlation is the specified additional check. |
| 315–340 | helper 221–260 | Clock, initial roots, monkeypatch context, native observation, retained observation, close patch, body arguments/keyword evidence, BaseException capture, completeness gate with cause, and retained escaped value preserve order. Fixed state is assembled before body/observer use. Only permitted incomplete-close wording becomes domain-neutral. |
| 342–375 | helper 262–295 | Mandatory domain/common checks lead exact close tuple, physical state, terminal finish task, real M type/identity/arguments/cause, distinct C/body primary, exact error/task custody lists, singleton manager/barrier with identical M, unchanged background check, coordinator health/state/active/binding/drain, tracker binding/drain/fault, and empty attempts. Actual owner/C recovery adds correlation without replacing these predicates. |
| 377–385 | helper 297–306 | First failed-close validation stays inside patch context. Actual C is recovered after it. Real context exit stays outside that scope, is called once, must refuse with that C, and is followed by repeated full failed-close validation. |
| 388–394 | factory 158–164 | Main argument unpacking, scenario assertion, absolute existing root, `_probe` invocation, and exact JSON marker retained. |

The outcome split changes local assertion evaluation order: saved outcome predicates now finish the mandatory domain checker, before the common graph/physical checks, instead of interleaving with per-item type/physical checks. This is the explicitly requested domain/common split. Every prior predicate executes at the same three lifetime boundaries before proceeding, with no await or state mutation between these validation blocks. It neither broadens accepted outcomes nor changes close/finalizer effects.

## Critical contract findings

1. **Mandatory checker cannot authorize a bypass.** The runner requires `require_domain` with no default (helper 49), calls it unconditionally at helper 209 and 263, ignores its return value, and always proceeds through common validation. Factory hard-wires `_require_factory_failure` (factory 150–154), which returns implicitly after assertions. Omitting the argument fails binding; a noncallable or raising checker fails before the first custody append. The outer body catch cannot turn that into success because `close_observed` has not been set and the completeness gate raises (helper 252–259). Later checker failures propagate directly. Final refusal repeats the checker via helper 306/263.

2. **Common custody is based on actual objects.** Helper 155–165 reads `cleanup.owner`, checks captured owner identity, requires terminal task, reads its result, requires exact native `_Result`, reads `result.error`, and checks captured C identity. These values feed insertion (214–217), post-M custody validation (266–280), and actual finalizer refusal (299–305). The callback provides no replacement task/error/capture return value.

3. **Factory acceptance remains narrow.** Factory 94–105 still requires empty local originals, one attempt, no created/bound/captured object, and false `entry_settled`; 138–142 requires complete committed/rolled-back outcomes for every saved native original. Common helper 202–208 retains exactly three nonempty distinct native inventories, and 140–153 retains their identities and physical release requirements. There is no None-outcome alternative, variable inventory cardinality, expected-error switch, recovery hook, or suppression mode.

4. **Sticky native failure remains the success criterion of the probe.** Helper 262–306 retains real M, its precise RuntimeError cause, real manager/barrier tasks, safety-blocked coordinator and cleanup-request fault, exact C-before-M custody, and refusal by real first C. No fault reset, substitute exception/task, deletion, or recovery was introduced.

5. **Parent boundary and module identity are preserved.** Helper top-level imports (5–9) are standard library only; native/test dependencies live inside the runner. Factory's wrapper passes its own module identity (28), and helper uses that exact value in the child module command (19). The helper's location has the same repository-root depth as the original factory. Main marker and literal factory label are unchanged.

## Quality and limits

The extraction centralizes the shared lifetime orchestration without duplicating it or exposing scenario-specific acceptance modes. The fixed state dictionary contains exactly the twelve specified fields (helper 226–239), is initialized before body execution, and remains retained through the enclosing lifetime. Added correlation is small and reused at the required boundaries. No source-level defect or required correction was found.

The implementation report's helper references are two lines ahead of final formatted source; this report supplies corrected references. This documentation offset does not affect the reviewed code or verdict. ROOT's reported Ruff/AST results were treated as claims, not substituted for this full source comparison. No runtime result is claimed here.
