# Task 2 — faithful EOF and installed delayed startup

IN PROGRESS. Source repair owned independently by Task1.

RED EOF: `.venv/bin/pytest -q tests/integration/test_offline_reachy_ptt_boundary.py::test_offline_pipe_retains_eof_after_draining_queued_bytes`
85208 terminalexit1,1failed0.90s1inheritedLangChainwarning. Second read after EOF
timed out because its only empty sentinel had been consumed.

RED installed: `.venv/bin/pytest -q tests/integration/test_installed_guest_ptt_offline.py::test_installed_startup_timeout_preserves_received_safety_proof --tb=short`
53814 terminalexit1,1failed8.68s1inheritedwarning. RealEdge expired beforefactoryopen;
actualmanagedruntime raised ReachyTalkError with safety-release+managedRuntimeError
notes. Registry faultNone/entries0, actualcoordinatorSAFETY_BLOCKED. Not typo/setup
failure. No production timeout reduced and no manufactured bridge receipt.

Edits: pipe reader-side EOF latch (only after queued bytes consumed), regression
for data-before-EOF plus repeatEOF and rejectedlatewrite; existing rehearsal body
extracted into private shared sync helper with inner async run unchanged. New
installedtest uses realfactory/SQLowners/supervisor/bridge/Edge, eventclock watches
actualhandshakedeadline, expiresit, waitsactualEdgeoutcome, thenopensrealfactory.
RequiresEdgeSESSION_TIMEOUT, completeexactproof, singleacceptedACK, no providercalls,
IDLE/no trackerturn/entry/fault/waiter and originalownerteardownassertions.

GREEN EOF / continued installed RED: `.venv/bin/pytest -q tests/integration/test_offline_reachy_ptt_boundary.py tests/integration/test_installed_guest_ptt_offline.py::test_installed_startup_timeout_preserves_received_safety_proof --tb=short`
33016 terminalexit1,3boundarypassed/1installedfailed3.48s1inheritedwarning. Actual
bridge still loses proof under faithful persistentEOF, not solelyfixtureartifact.
All3files Ruff check and format --check passed. task-2-v1 packet frozen before
sourcefix. Full covering/integrationGREEN/independentreviewpending.

First post-source check50302 terminal7pass1fail10.45s: previous cleanup exception
gone; shared realresource/taskclosure checks pass. Newtest's exact CoreSESSION_TIMEOUT
expectation was incorrect: session_supervisor._cleanup attransport_unusable branch
around1780 explicitly returnsCLEANUP_INCOMPLETE whenpeerclosed, regardlessof bridge's
separatephysicalproof. Corrected test to assert that existingconservativeoutcome;
Edge stillmustSESSION_TIMEOUT, bridge mustnotCLEANUP_INCOMPLETE, acceptedACK andall
ownerreleaseproofunchanged. No production/safety assertionrelaxed; specclarified.

GREEN covering79372 terminalexit0: `.venv/bin/pytest -q tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_offline_reachy_ptt_boundary.py tests/unit/reachy/test_live_ptt_safety_authority.py tests/unit/poc/test_reachy_a05_talk_runtime.py tests/unit/poc/test_session_supervisor.py --tb=short --junitxml=.superpowers/sdd/ptt-retained-receipt-root-covering-v1.xml`
140passed35.18s1inheritedLangChainwarning. This includes actual delayedstartup and
normal successfulinstalledturn, boundaryshutdown, Reachysafetyauthority and
supervisor regressions. All3Task2Ruff/format recheckedpass. Filesfrozen forreview;
Task1 is adding protocol-decode negatives, so finalcombinedgate mustrunafterfreeze.
