# Memory closure history — isolated pure-stage release

2026-09-22. Root main-read full12path brief9ff1d3, independent plan review88bc33,
and actual source/schema-free evidence interfaces768908/e5ffbb/e93bef. Both P2
review amendments are incorporated: canonical storage-time domain before read,
and explicit non-exact signer constructor tests. Three new paths absent88bc33.

ONLY these three new paths are released to the assigned fresh implementer:

- apps/core/src/tuntun_core/services/actions/approval_closure_port.py
- apps/core/src/tuntun_core/services/actions/approval_closures.py
- tests/unit/actions/test_approval_closures.py

Implement Task1 of owner-approval-memory-closure-implementation-brief.md with
its Global Constraints and review amendments. This is an internal same-Tx
history component, no public authority/policy/schema change. Scalar cycle-free
port imports no approval model or identity runtime. Concrete signer-backed
writer validates exact inputs before port access, authenticates existing request,
derives its own commitment, and delegates truthful first-closure preservation.
Canonical legacy None is no-op; malformed selected request is not suppressed.
Cause/actor mappings are fixed; consent/profile actor may differ from requester.

Pure tests use actual frozen signer/model and a narrowly scripted interaction
port, with returned request independent of expected call arguments. No scripted
test proves real current authority, SQL first-slot retention, or rollback.
No SQL/integration fixture imports/collection. Only isolated --noconftest pure
module, exact three-path Ruff/format and strict two-source mypy are permitted.
Observe genuine callable RED with minimal raising scaffold, implement, GREEN,
self-review, final hashes/report/freeze. Do not create successful no-op scaffold.

Child writer owns sole SQL lane and all child files. Other NINE paths in the full
closure brief remain unreleased; no shared bootstrap/identity/lifecycle/fixture
edit or consuming suite. Direct full integration is separate and unreleased.
Dependencies used by new pure modules are frozen and do not import child bootstrap.

Use apply_patch. No edits while own gates consume source. No Git writes, installs,
network/listeners/live systems/real credentials/VPN/robot actions. Follow exact
returned handles to terminal; no discovery or kill. Report full commands/results,
RED reasons, warnings, exact3hashes and scope qualifications to
owner-approval-memory-closure-report.md. Freeze and wait for shared source release.
