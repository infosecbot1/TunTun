# ROOT action-memory async repair report

## Verified outcome

All selected regression cases passed: **50 passed, 2 warnings in32.33s**, exit0, terminal63ebf1/session12596. Selection is exactly49 producer cases (previous20 +new29) plus one unchanged identity-services-only fixture regression. Focus4 (a300f2,3.61s) and cancellation2 (c2fb40,3.12s) overlap the final50 and are not added. All ROOT test processes are terminal.

Corrected inventory: the producer module has21 definitions and51 fixture-expanded cases, not50. Earlier inventories missed the second child_runtime fixture parameter. The earlier20-pass result remains valid. This batch leaves one original child definition /two cases(k2,n1) untouched and unselected. No full-module, full-suite or home readiness claim.

## Exact source changes

- tests/owner_lockout_support.py:06f6850f →17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc,107587bytes. Four reviewed selection edits add the empty guest services-input view to the existing solefactory/authority/finalizer. No lifecycle/factory allocation/cleanup change.
- tests/integration/storage/test_owner_approval_evidence_producers.py:e033346f →f181d2f92a6c8a96438b34c44676b3b4eb3af2776d3fefb5955d2e9651c2bc83,59140bytes. One real full-composition helper and nine existing definitions/29cases migrated. Original identity action_authorities_installed=True, full action-memory builder, original32-byte ownerlabel, exactbudget root/id, fiveSQLseed/onecommit and original assertion/SQL/commit boundaries retained.
- Clock adaptation is explicit: samecase.clock throughout, capturedT, retry+1second and exactexpiry. Fixed source-mismatch literal stays exact. No second operational clock in this ordinary batch.
- Cancellation keeps actual method/publicstage/cancel/5secondwait/rollback oracles; tracked child release is proved before independent patch restoration. R1 creation failure retains actual coroutine/observedstate and unknown ownership rather than falsely undoing or closing.
- Initial lint found now-unused imported_NOW and formatting. Preserve original exported constant with explicit_NOW as_NOW in its own sorted import; real formatter only wraps lines. No original neighboring definition changed.

AST1018f1 confirms23 neighboring namednodes unchanged, all original target assertions preserved, matrices29, service/SQLcallcounts unchanged, normalized five-seed SQL AST exact, fullTrue and solecommittedseedawait. Ruff6eb605 and format9bc3ff both exit0. Basecontrol125363 confirms all21 oldselectioninputs and originalfinalizer preserved. Final78manifest has exactlytwo expectedsource deltas and76unchanged references, including all production/custody code.

## Review and execution evidence

Base621227eb/ac456b02; ordinary7001ffb8 with independent specd78387b4 and qualityfdd25052; cancellationce59c979 with final independent0df3db65. ROOT read every complete candidate/review. Applied/final execution audit ded2755c ACCEPT; ROOT read its complete added evidence in61c34a. Saved selectors/results and all78 current hashes were independently reconciled, with no rerun or broader readiness claim.

Artifacts in this directory: approval-action-memory-root-plan.md, source-patch.txt, before78-manifest.json, final78-manifest.json, astfinal.json, rufffinal.json, formatfinal.json, focus4.json, cancel2.json and final50.json. Beforeimages, expected source and AST control are in /private/tmp/tuntun-action-memory-batch.CwnGoE. Two initial apply_patch construction attempts failed without changing either source; corrected ordered/full-line hunks then applied successfully. Do not confuse those patch-tool failures or initial lint failures with native failures; all three native runs completed successfully.

Each native run used existing.venv and the unchanged180second process-group supervisor,512MiB freefloor,no bytecode/pytestcache,unique basetemp and nativealone. Two known warnings are LangChain allowed_objects pending deprecation and already-imported pytest support assertion rewriting. No installeddatabase/credentials/VPN/network/listener/robot/Git/dependency/productionpolicy changes; no material deletion.

## Remaining work

Child2 designfc561986 and independentreview87e4730b are source-only; ROOT read76b2d1/da1e41 and relevant actualsources4c2a9d/f13865. ROOT approved the bounded minor test choices in approval-child-memory-root-decision.md. Complete exact proposal is being authored. Original fixed childclock and genuine signed-consent/receipt/mapper chain stay intact with explicit owned synchronous orphanreceipt FKrestoration; no child code is applied and runtime acceptance is NOTdone.

The separate full-runtime HTTP custody extension remains a major test-infrastructure decision awaiting the prior explicit user answer. User's space availability message does not authorize that design or GateB choices. Fullsearch/GateB/installedaudio/Reachy/Stop/CoreEdge/UI/family/soaks/release remain incomplete. Goal staysACTIVE/PROGRESS; no credible whole-projectETA or homeplaytest readiness claim.

Disk check: user-freed space confirmed3.3GiB before tests; latest0ed952 shows1.6GiB, fluctuating. No files deleted by this batch.
