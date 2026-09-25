# Retained PTT receipt repair checkpoint

ACCEPTED 2026-09-21: retained PTT receipt repair and connected provider-operation
drain are SOURCE/OFFLINE accepted, uncommitted. Root final-v4 session49338 terminal:
914 passed, 0 failures/errors/skips, 1 inherited warning, 69.12s; XML retains every
original750 case plus164 additional cases. Session6759 terminal:19 Ruff/format,
8 strict-mypy sources and full diffcheck pass (only inherited config note).
All7 final-v4 hashes match; original parent source hashes unchanged. Independent
task/final/acceptance reviews Approved, no actionable findings. Final-v4 package
review confirms exact approved2path batch delta and unchanged Task2-v2 hashes.
Repair401baseline:398 unchanged/3 scoped overlaps/4 newly dirty; parent392baseline:
382 unchanged/10 scoped overlaps/13 newly dirty; total405, HEAD unchanged/indexempty.
Receipt proof reuse, sticky failure, partial-input finalization and whole decoded
batch validation have actual RED/GREEN evidence. Original initiating timing remains
a release risk, not a proven sole cause or unmet provider-drain requirement.
Full Phase1/home/globalprivacy remain open,13/19owner reads. Next: connected actual
PTT execution/resource-close/retained-child lifetime; three contract inputs are
main-read, capacity/eager and phase-order read-only reviews dispatched. No next
source implementation yet. All root test/static handles terminal; do not repoll.
No Git/install/live actions. This goal turn accepts verified work: progress.

Historical checkpoints below are superseded by the accepted state above.

LATESTROOTFINDING:36970TERMINAL910pass71.45s1warning;25521TERMINALfiveRuff/format,
eightstrictmypy/diffcheck/auditpass. Final-v3reviewApproved. Rootadditionalactual
bridge diagnosticfound `_read_until_receipt` returnfirstreceipt skipslaterdecoded
completeframes in samebatch: receipt(seq0)+wrongturnERROR(seq1) -> positiveACK,
outcomeCANCELLED. SameTask1agentfixingwhole-batchvalidationwithRED/GREEN/negatives;
acceptanceheld. No rootprocesslive. Parentoperationdrainfreshacceptancereview
Approved/no findings conditionalcurrentgate/statics/hash/preservation; original
initiatingtiminguncertainty isrelease-risk notoperationdrainnonconformance.
Bothnextcontractnotes150lines MAINREAD; no nextspec/sourceimplementationyet.

CURRENTFINALREVIEWFIX:82185TERMINAL909pass92.09s,79868TERMINAL19Ruff/format8strict
mypy/diffcheckpass,all7v2hashesmatch. Freshfinal-v2reviewfoundP1 explicitclose
skipsdecoderfinishaftercachedreceipt+partialtrailingframe; actualdiagnosticpositive
ACK despitefragment. SameTask1implementer fixingwithRED/GREEN. No rootprocesslive;
do notpoll/restartterminalhandles. Needpostfixcovering/statics/rereview/finalgate.
Nextretained-ownercontractinput completed150lines, mainread; noimplementationyet.

LATEST: Task1P1fixed with actual2caseRED/GREEN; fresh287covering/statics; Task1v2
independentreviewApproved/nofindings. Task2v2independentreviewApproved/nofindings.
Root36270TERMINAL907pass192.46s butpre-P1fix. Freshroot82185 full35suite909cases
LIVE; followhandletofinish. Freshfinal-v2reviewactive; 19file/8sourcefinalstatics
started. No acceptanceyet. Oldpending_init ghostagents finallyfinished viaexplicit
no-workfollowup, slotsfreed. Parallelptt_retained_owner_contract preparingbounded
nextAPIinput only; notsource/specimplementation. FullPhase1/home remainactive.

CURRENT REVIEWFIX: Task1 initial21focused/285covering/statics passed, frozen;
independentv1review found P1 late publicACKcompletion overwrites concurrentcleanup
failure. Sameagent ptt_retained_receipt_implementation fixingwithRED/GREEN normal/
canceltie interleavings. Root36270 finalgate usespre-fix source; evenifpass neednew
post-fixgate. Root82268 fiveRuff/format/strictone/diffcheckterminalpass. Task2v2
frozen,140coveringpass. Readreviews/task1report beforecontinuing. Notaccepted.

2026-09-21. Active, not accepted. Full Phase 1/home/global privacy remain active.
Previous goal turn was status-only/no progress; this turn has deterministic new
causal evidence and actual regression/fixture implementation progress.

Root scratch delayed-factory probe 75157 terminal1pass4.25s reproduced the exact
ReachyTalkError + additional safety-release + managed RuntimeError shape with
healthy operation registry and retained complete receipt. Traced probe18364
terminal1pass5.16s proves receive consumed ERROR and receipt, then EOF entered
cleanup, which requested another receipt; supervisor teardown cancelled reread.
Independent classifier review Approved/no findings; reviewer reproduced3pass0.90s
and confirmed frame-contract support for receipt reuse, with guard-valid ACK.
This does not establish the original combined-run initiating cause.

401-path preservation baseline captured under prefix ptt-retained-receipt.
Existing linked branch feat/live-cloud-production-composition, no superproject,
HEAD/index untouched. Baseline11bridge/boundary tests pass3.68s1inheritedwarning.
Spec/plan2026-09-21-ptt-retained-receipt written/self-reviewed; user standing
small-design approval applies. No Git/install/live authority.

Task1 agent ptt_retained_receipt_implementation owns ssh_ptt.py/test_ssh_ptt.py
and task1report. Agent instructed RED before source, then negative guard/ACK/close
controls and statics. Root integrated RED is captured, source may proceed.
Task2 root owns offline fixture/boundary test/installedGuestPTT test.
EOF regression85208 terminalexpectedFAIL0.90s at second EOF read timeout.
Installed delayed regression53814 terminalexpectedFAIL8.68s exact cleanupnotes,
healthy registry. Shared rehearsal helper extracted without logic changes.
Fixture now retains reader-observed EOF after queued bytes drain.
33016 TERMINALexit1:3boundaryPASS/1installedexpectedFAIL,3.48s1inheritedwarning.
Thus persistentEOF correction alone does not repair actualbridgeproofloss.
Task2 all3Ruff/formatpass; task-2-v1 reviewpacketgenerated; independentreviewpending.
Task1agent confirmedRED2fail9pass actualbridge zeroACKafterretainedproof, nowfixing.
No root testprocess live. Do not poll terminal handles.
Postsource50302 terminal7pass1fail: missing-proof exception gone, actualownersclosed;
test incorrectly expectedCoreSESSION_TIMEOUT. Sourcetrace shows existing unusable
transportbranch deliberatelyreturnsCLEANUP_INCOMPLETE. Testnowpreservesthatoutcome,
stillrequiresEdgeSESSION_TIMEOUT, bridgevalidproof/singleACK/realownerrelease.
79372 coveringTERMINAL140pass35.18s1inheritedwarning; Task2all3staticsrecheckedpass.
Task1addingcachedproof+malformedlocal/truncatedinputnegativesbeforereportfreeze.
IndependentTask2reviewspawnhitagentlimit(2oldpending_init slots), usefreshreviewer
afterTask1done. No processrestarts; no rootprocesslive.
No root acceptance or claim that current changes fix original v1 failure.
