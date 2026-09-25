# Cleanup failure/cancellation implementation plan

> For agentic workers: subagent-driven development, ROOT-only source/Python/native.

Goal: preserve all rollback/exit/cancel no-publication oracles and repair accepted ownership.
Architecture: existing canonicalharness + actual injecteddelegates; one tracked reader and cancel-only tracked ownedprobe; once-settlement and identity-aware C/O/S.
Tech stack: Python3.12/pytest/SQLCipher.

Global constraints: ordered rollback/exit/cancel matrix, actual rollback-beforeexit / error-after-realexit / argument-freecancel+same-taskrescue, exact gate errors/notes, original2s waits+canonical10s unchanged; samefactory/solecustody/genuineauthority. No production/sharedhelper/newlifecycle changes; no Git/install/installed/VPN/provider/audio/robot actions.

Exact replacement .superpowers/sdd/approval-views-cleanup-failure-cancellation-proposal.md9bd25842; independentreview4d8016c6, ROOTcomplete reads3ccbba/34c485. Initial broadRuntimeError classifier rejected: exactargs sentinel now deliberately narrower than pytest note-awareregex; original finalmatcher unchanged.

- [x] ROOT review complete original design/proposal/correction/independentreview.
- [x] Source-extract wholeexerciseactualwrappers/controllers/workerhelpers beforecode; realtasks/events/argument-freecancel/two-secondprobetimeout, explicit fake UoW/reader/proof. Testwrongargs+matchingnote O+S and controller/settlement matchingRuntimeError neveraccepted asoperation. Independentmodelreview.
- [x] StructuralRED then exacttargetonlyapply against freshpostpreexitbaseline; originalmatrix/wrapperprefix/messages/cancelargs/finaloracle/2s waits and allneighborAST preserved.
- [x] Ruff/format+applieddiff independent spec/qualityreview.
- [x] Explicit3nativecases + bounded acceptedcontrols, same180s/512MiB preflight/no cachebytecode/private scratch. No source/Python/static while native live.
- [x] Save terminal/pins/evidence, broader remainingmodule regression after all accepted.

No native/outercanonical proof from syntheticmodel. No failedsettlementretry, foreigncleanup, expectederror swallowing or timeoutgrowth.

Completed bounded slice: correctedmodel39 e2b61e + review7f417242; REDc2a0f0/GREEN8dc8d3; appliedcc537f; native7 d7bfef exit0,7.86s; finalreview88676a85 ROOTread6b4e04/d552ca with all103 currenthashes match, soleee697→dc491. Seven includes4 repeatedcontrols. Broader finalmodule regression pending queued singleton.
