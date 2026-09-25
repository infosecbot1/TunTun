# Retained PTT receipt reviews

Final-v4: independent reviewer SpecApproved/QualityApproved, no actionable findings.
Whole decoded batch is validated before acquired receipt can produce ACK. All3
poison cases plus fragmented valid control reviewed; earlier finish-once, retained
proof and sticky failure still hold. Packaging review verified7 current hashes,
Task2-v2's3 hashes unchanged, and only reviewed2path delta from final-v3.
Root49338 final914pass and6759statics terminal, original750IDs retained, exacthashes
and both preservation audits pass. Bounded source/offline acceptance recorded;
no original initiating-cause, home, globalprivacy or fullPhase1 completion claim.

Task1-v1 independent ptt_retained_receipt_task1_review: Spec Needs revision;
Quality Needs revision. One P1: public send awaits actual ACK write then publishes
COMPLETED unconditionally at ssh_ptt.py:172 and cancellationbranch:178. Concurrent
receive/close can already set CLEANUP_INCOMPLETE (including processclosefailure),
then late ACK overwrites that terminal failure. Actual supervisor separates
reader/sendtasks. Require stickyfailure with deterministic normalcompletion and
cancellation-committed race regressions. Same implementer dispatched all findings;
report/covering/statics/rereview required. No other findings. No reviewer edits/reruns.

Task2-v2 and fresh integrated review pending slot. Task2 root140covering and3file
statics pass, but finalgate must use amended frozen Task1 source.

Task1-v2 independent rereview: SpecApproved/QualityApproved, no remaining findings.
Synchronous helper used by both normal and cancellation-as-COMMITTED branches
preserves establishedCLEANUP_INCOMPLETE. Deterministic failedclose/lateACK cases
both RED thenGREEN; implementer287covering/statics pass. No revieweredits/reruns.

Task2-v2 independent ptt_retained_receipt_task2_review: SpecPASS/QualityPASS,
noactionablefindings. Reviewer verifiedreader-observedpersistentEOF afterdrain,
actualEdgehandshakeclockeventgate, conservativeCoreoutcome vscompletebridgeproof,
singlepositiveACK/noProviderRequests/IDLE, actualownerteardownbeforeloopshutdown.
Remaindercrossgate: latestTask1fullgate + preservation. No edits/reruns.

Freshfinal-v2 seven-path integratedreview ptt_retained_receipt_final_review active.
Oldroot36270 final-v1TERMINAL907pass192.46s1inheritedwarning was pre-P1fix.
Postfixexpandedroot82185 live; do notinferpassuntilterminal. Nooverallacceptance.

Root82185 subsequentlyTERMINAL909pass0fail/errors/skips92.09s1inheritedwarning.
Root79868TERMINAL19Ruff/format8strictmypy/diffcheckpass. Sevenfinal-v2hashesmatch;
prioroperation-drain-sourcehashesunchanged, onlyinstalledtestdelta.

Freshfinal-v2: SpecNeedsrevision/QualityNeedsrevision. OneP1 ssh_ptt.py:300:
validcachedreceipt then10-byte trailingframe fragment thenexplicitclose skips
decoder.finish, emitspositiveACK/non-incompleteoutcome despitepartialinput.
Reviewer boundedactualbridge diagnosticconfirmed; EOF-onlycheckdoesnotcoverclose.
Sameimplementer dispatchedallfindings, RED/GREEN+covering/statics/rereviewrequired.
NoCritical/Minor. No acceptance; passing909doesnotcoverthiscase.

Final-v3 independentrereview: SpecApproved/QualityApproved, no remainingC/I/Minor.
ssh_ptt.py:311 validatesdecoder beforecached orfreshproof; :369 ownsfinish-once
state withoutmistakingpoison forcleanEOF; exactregressiontest_ssh_ptt.py:421.
Earlierstickyfailure/ACK/ownerproofstrengthsretained. ImplementerRED1fail,
GREEN4focused/288covering/staticsverifiedinreport. Reviewer noedits/reruns.
Boundedacceptanceconditionalonroot910gate36970terminalandpreservation. Itdoesnot
itselfacceptparentoperationdrain orclaimoriginalcause/home readiness.

Rootpostreviewdiagnostic: originalv3gate910pass71.45s, but `_read_until_receipt`
returnsfirstreceipt insideforloop. Actualpublicclose withreceipt+wrongturnERROR in
one syntheticread producespositiveACK/non-incompleteCANCELLED. Wholealreadydecoded
batch mustbevalidatedbeforeproofacceptance. SameimplementerdispatchedRED/GREEN
batchwrongturn/duplicate/badsequence andfragmentedvalidpositive; sourceacceptanceheld.
This is a concrete root finding, not original-v1 cause attribution.
