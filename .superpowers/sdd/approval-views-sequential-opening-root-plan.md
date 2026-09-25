# Sequential approval views opening implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development. ROOT source/execution only.

**Goal:** Migrate four existing definitions/five cases without changing behavioral contracts.
**Architecture:** Reuse accepted full-owner harness and canonical custody. Sequential direct originals use owner_original; synchronous read/write uses owner_sync_connection. No helper/import or production/shared lifecycle changes.
**Tech stack:** Python/pytest/SQLCipher.

## Global constraints

- Exact code: approval-views-sequential-opening-proposal.md SHAa6c8309993e6962cb72200babfea6430ed003d8b13d6eb3d26bc9d5c2fb53213, four complete blocks.
- Target tests/integration/storage/test_owner_approval_views.py only, baseline0fb4bcca.
- Preserve every original assertion, whole body order, SQL/value, original reject matrix, real WebAuthn preparation/execute/replay, closure callbacks and scopes; listener remains reader-only.
- Genuine one factory/bound scope, canonical worker; fixture owns closure. No manual cleanup, second factory, registrations, fake authority or new primitive.
- ROOT-only source/Python/static/native; native alone180s supervisor/512MiB floor/no bytecode-cache/unique scratch.
- No Git writes/dependencies/installeddata/secrets/VPN/network/provider/robot actions.
- User authorizes small internal changes; major home-PTT isolated-process approval remains separate and unanswered.

## Task

- [x] ROOT read complete proposal/original bodies, accepted current graph, inventory; sourcebaseline freshly verified.
- [x] Save /private/tmp/tuntun-approval-views.uUCZTk/opening-before.py and write verify-opening.py. Structural RED3f70f6 proves unownedfixture, no unsafe native RED.
- [ ] Independent exact spec+quality review, resolve findings.
- [ ] Apply only complete four proposal definitions/decorators; helper/imports and neighbors unchanged.
- [ ] Run PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B /private/tmp/tuntun-approval-views.uUCZTk/verify-opening.py. Expected normalized wholebody/originalmatrices/threeownedintervals/allothernodes PASS. Ruffcheck/format no-cache.
- [ ] Save before/current applieddiff; independent appliedreview may overlap frozen-source native.
- [ ] Bounded pytest11: five newcases + twoacceptedviews + passkeysingleton + threecontrols. Basetemp /private/tmp/tuntun-approval-views.uUCZTk/opening11.
- [ ] Save terminal/static/sourcepins/review; update checkpoints. No wholeviews/Phase1/homeclaim. No need to rerun unchanged event149/revocation19 for each local batch; prior174 remains historical separate.
