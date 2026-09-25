# Provider stream close root verification

## Accepted source/offline — 2026-09-21

Root43211 is TERMINAL exit0 (final poll chunk ce9451): 246 passed, zero
failures/errors/skips, two inherited warnings, printed elapsed112.82s. JUnit
privacy-stream-close-root-final-v2.xml independently parsed246/0/0/0. The exact
12-suite command is the v1 command below with final-v2.xml output. Root85719
TERMINAL exit0: six-file Ruff/format, strict three-source mypy, full diff check.
All eight reviewed final-v2 hashes matched before acceptance. Fresh independent
integrated review approved source/offline with no Critical/Important; its sole
Minor was three stale plan counts, now corrected to five suites/six source-test/
eight packet files. All task reviews and cross-task obligations are resolved.
384 prior dirty paths unchanged, eight new=392, HEAD unchanged/index empty.
Six source/test files remain frozen; final-v3 documents only16 checked acceptance
items and the three reviewed count corrections. Historical failed gates below
are retained, not current status. No root test process remains live.

No global privacy, installed/home, merge or full Phase1 acceptance is claimed.
The next work remains actual provider/PTT/search lifetime and global integration.

## Historical v2 pending status

Cross-owner correction frozen. Task1v2rereviewApproved/nofindings; updated worker
report records7pipeline and102combinedpasses. Original errors nowrethrowonlyin
owninggenerator aftercleanupreturns; no specialGeneratorExitreturnneeded.
Root85719TERMINALexit0: sixfileRuff/format,strictthreesource mypy,full diffcheck.
Root43588artifactgenerationTERMINAL;8final-v2hashesmatched. Root43211fresh12suite
LIVE privacy-stream-close-root-final-v2.xml; pollsamehandle, donotrestart. Fresh
integratedreviewactive. No wholeincrement acceptance yet. v1failures belowhistory.

Not accepted. Root source-frozen gates found a real cross-owner failure; fix pending.

## Source-frozen v1 results

Root32340 TERMINAL exit1:3 failed,99 passed,1 inheritedwarning0.58s.
JUnit privacy-stream-close-task-2-stable.xml parsed102tests/3failures/0errors/0skips.
Command: `.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py tests/integration/providers/test_stream_protocol_cleanup.py tests/integration/providers/test_attempt_runner.py tests/integration/providers/test_output_stream_cleanup.py tests/integration/providers/test_output_pipeline.py -q --tb=short --junitxml=.superpowers/sdd/privacy-stream-close-task-2-stable.xml`.

Actual pipeline payload close and injected-error tests propagate GeneratorExit from
_finish_stream_attempt child task, leave generators ag_running, and subsequent
finally close reports alreadyrunning. Repeatedcaller cancellation test receives no
CancelledError and likewise leaves runner running. These are real stable failures,
not the earlier partial-import issue. Both root and Task1 reviewer identified the
child raising original body/control exceptions as the structural issue. Worker
verified cause read-only, then received source GO only after both root gates ended.

Root57931 TERMINAL exit1:3 failed,243 passed,2 inheritedwarnings18.98s.
Command: `.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py tests/integration/providers/test_stream_protocol_cleanup.py tests/integration/providers/test_attempt_runner.py tests/integration/providers/test_output_stream_cleanup.py tests/integration/providers/test_output_pipeline.py tests/unit/poc/test_openai_poc_voice.py tests/integration/test_live_voice_sql_sessions.py tests/integration/test_installed_guest_context_lifecycle.py tests/integration/providers/test_native_privacy_routes.py tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/budget/test_turn_cancellation_drain.py -q --tb=short --junitxml=.superpowers/sdd/privacy-stream-close-root-final-v1.xml`.
Same three failures; no new failure class. Root dispatched this full run before
inspecting the preceding failed result; retained evidence, no acceptance inference.

Root9384 TERMINAL exit0: allsixfile Ruff/format, strictthree-source mypy and full
git diff --check. Mypy printed inherited unusedmoduleoverride note. Static success
does not negate the behavioral failures.

Warnings: inherited LangChain allowed_objects pendingdeprecation; fullgate also
provider_routes assertion-rewrite-after-import. Neither suppressed. Earlier67test
baseline and root7focused passed before runner refactor; root71517transitional
9fail7pass removed-import issue is historical and recorded in Task2report.

## Preservation and next gate

384prior dirty paths ALL unchanged,8newdirty=392; HEADsame/indexempty. v1packet
freezes sixsource/test+twodocs. No Git/install/live actions. No root test process
live now; neverrestart oldhandles. Worker fixes only its assigned source/helper/
test and report. Root Task2 and protocol test frozen; fresh v2combined/rootgate,
Task1rereview and freshintegratedreview remain required. FullPhase1goalactive.
