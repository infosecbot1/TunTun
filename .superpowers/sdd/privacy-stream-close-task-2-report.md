# Provider stream close Task 2 — actual pipeline ownership

Accepted within wholeincrement: root43211 TERMINALexit0,246pass/0fail/errors/skips,
2inheritedwarnings112.82s, allseven Task2 regressions included. Task1v2 and fresh
integrated review approved/noC/I; allsix Ruff/format/strictthree-source mypy passed.
Task2 source/test exactly match reviewed task-2-v1. Cross-task obligations resolved;
earlier pending and failure entries below are preserved history, not current state.

## Current cross-owner correction

Task1runner correction nowfrozen; workeractualpipeline7pass and allfiveprovider
modules102pass. Task2two source/testfiles unchanged since task-2-v1packet. Own
independentreview Speccompliant/QualityApproved oninspection; reportMinorhistorical
wordingfixed. Stable root32340 had3realcross-ownerfailures, unlike transitional
71517; those drove Task1owner-side exceptionpropagationrepair. Rootfresh43211
broader12suite nowrunningincludesallTask2cases,85719allstaticsdonepass. Task1v2
rereviewApproved. Finalwholeincrement gate/reviewstillopen; earliernotes history.

## Implemented, frozen Task2 source/test

Root71517 two-pipeline-suite run TERMINAL9fail7pass1warning3.92s. It collected
Task1's intermediate source while that refactor was active: old _aclose still
referenced the isawaitable import already removed. Full trace/JUnit preserved in
privacy-stream-close-task-2.xml. This is not a final source gate. Root stopped
covering runs until Task1 source freeze; new unique covering XML will be used.
No change was made to worker-owned files, and no test outcome is hidden.

Pipeline now retains the actual segment runner, forwards inside try/finally, and
joins close via Task1's exact private helper API. No wrapper changes real runner
behavior. Root1561 TERMINAL7focusedpass1warning0.48s. Includes source close failure
and repeated cancellations at separate source-close/settlement gates. Root82621
TERMINALRuff/format bothownedfiles and strictoutput_pipeline mypy pass (inherited
unusedLocalAuthentication/Quartz/Security config note). Initial formatter detected
one pre-existing HEAD segmenter linewrap, confirmed by git show; root collapsed
only that expression as formatter-only change, no behavior change.

The Task1 runner refactor is still in progress. Root Task2 tests currently prove
its own owner boundary and actual composition with the existing runner; whole
four-module gate and final exact-byte integrated test will run after Task1 freezes.
No broader helper/runner acceptance is claimed from Task2 evidence alone.

## Historical RED-stage preparation

At this earlier stage only the behavioral RED and complementary tests existed;
pipeline source was waiting for the Task1 helper. The implemented state is above.

Root76697 TERMINAL exit1. Command:
`.venv/bin/pytest 'tests/integration/providers/test_output_stream_cleanup.py::test_outer_exit_joins_actual_nested_streams[payload]' -q --tb=short`

Expected behavioral failure: after real outer.aclose returned, retained actual
AttemptRunner generator ag_frame was not None (suspended at payload yield388).
1failed,1inheritedwarning0.64s. Captures return original generators unchanged;
strong references prevent GC from satisfying cleanup. Finally explicitly closed
all retained actual runner/provider generators. No fixture/import failure.

Root added tests for payload/final/injected-error outer exit, complete three-segment
sequence, never-started outer close, repeated caller cancellation through Event
gated provider close and settlement, and observable provider-close failure without
false completion/next segment. They use actual pipeline/runner, with synthetic
provider/budget boundaries. Existing fixture is imported under an alias and its
wrapped construction reused via a local fixture; initial Ruff F811 alias issue
and long lines were corrected; current test-file Ruff passes.

There were no source edits at the RED stage. New test module owned only by root;
helper/runner/new runner test owned by worker. No Git/install/live actions.
