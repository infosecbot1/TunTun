# Pre-exit cancellation implementation plan

> For agentic workers: use subagent-driven development; ROOT alone source/Python/native execution, reviewers source/Markdown only.

Goal: migrate all three existing pre-exit cancellation cases without altering named cancellation, actual same-task exit, post-cancel acquisition or failure identity.
Architecture: accepted harness/canonical owner; one registered real reader plus later registered probe; existing gate helper and once-only settlement; inline C/O/S identity reducers.
Tech stack: Python3.12/pytest/SQLCipher.

Global constraints: wrapper_shape exactly deadline/contender/cleanup_error; original named Task.cancel and error/note/event oracles; both original2s waits; canonical10s unchanged; same factory/genuineauthority/solecustody; no shared production/helper/time/lifecycle/registration changes. No Git/install/installed/VPN/provider/audio/robot operations.

Files: only tests/integration/storage/test_owner_approval_views.py target decorated definition. Exact complete replacement .superpowers/sdd/approval-views-pre-exit-cancellation-proposal.md SHA3d29d282. Accepted source-only review4e16e22b already ROOT-read. /private/tmp/tuntun-views-concurrency.dzudZp holds model, frozen beforeimage and verifier; evidence saved .superpowers/sdd.

- [x] Explore original/current28a source, existinghelpers, exactproposal and independentreview; retained small-design authorization, no UI or extraapproval needed.
- [x] Before source edit build/run source-extracted whole exercise + actual gated/delegated wrappers + actual _exit_after_gate/_tracked_worker/_settle_worker. Synthetic harness/UoW/reader/proof only; real asyncio tasks/events/cancel/wait_for. Required normal3shapes, wrong/absentcancel, early/late controller failure, same-owner realexit/probe, proof/lookup/interruption combinations, retainedworkers/rescue-negative. No native/outercanonical proof claimed.
- [x] Independent model review. Structural RED rejects legacy fixture before applying exactproposal; compare literal original wrapper prefix, orderedmatrix/cancelmessage/notes/oracles, one ownedprobe, two tracked+settle sites, all other nodes unchanged.
- [x] Apply only complete reviewed singleton; AST/Ruff/format; independent appliedreview with saved diff.
- [x] ROOT explicit3case native first under existing180s processgroup supervisor/512MiB freepreflight/no cachebytecode/unique scratch. No source/Python/static while live. Any cleanup/timeout failure remains failure.
- [x] Save terminal/source/fresh103 evidence; broader regression after acceptance. Do not infer fullPhase1/home readiness.

Completed bounded slice: model32 GREEN60d020 + independent02cbad; REDc5a62d/GREENbf8bfb; appliedreviewec4ad4c4; native3 terminal4b89aa exit0,3.30s; savednative27822b0a and final1035af61d1b sole28a→ee697. Broader finalmodule regression pending queued singleton.
