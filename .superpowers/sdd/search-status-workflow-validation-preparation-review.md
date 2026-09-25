# Workflow/validation preparation — independent source review

2026-09-23. Spec compliance: compliant for the bounded preparation task.
Task quality: approved as a source-backed dependency map for root adjudication.
Critical 0 / Important 0 / Minor 0. No implementation, runtime, acceptance or
release verdict is implied.

The reviewed report is
`search-status-workflow-validation-preparation-report.md`, SHA-256
`5a0c1be8e7e0aa514a90e190a3116f3f23f6c98c2c0866b4d905bab247e2d780`.
The supplied whole-new-file delta is SHA-256
`aede5acb2f17b4a36a930858ce31625027e731f121118bd58a0d21236832b34b`.
Its declared 653 added lines compare exactly to the report; the patch also has
one trailing separator newline outside that declared hunk.

## Evidence-backed checks and strengths

Paths below abbreviate `apps/core/src/tuntun_core/services/search/` as `search/`,
`apps/core/src/tuntun_core/bootstrap/container.py` as `container`, and
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py` as
`repository`. Document paths are relative to `.superpowers/sdd/`.

1. Process lifetime and epoch risk: report 65–160 distinguishes actual existing
   composition from its proposed retained graph. Current `container:2470–2518`
   acquires the process lease, creates the optional privacy authority with the
   existing epoch source, and constructs the genuine shared guard.
   `privacy/authority_store.py:137–153,185–193` retains the epoch and exposes it
   through a read-only observation without requiring open authority.
   `container:2872–2898,3050–3150,3506–3513` confirms one successful search
   composition and reuse of its exact workflow. `_SearchStatusBridge:439–488`
   owns one slot and returns its same worker facet. The report's pure graph
   placement, disabled-privacy prerequisite and absence of an engine-local
   replacement owner are compatible with those sources. The three private
   fields remain explicit proposals; construction alone supplies no installer,
   admission or readiness proof.

2. Start/error-boundary and replay risk: report 225–312 matches source-writer
   report §3/adjudication and blueprint §§4,6,10.2. Actual `workflow.py:802–838`
   calls begin outside the outer try, then authority preparation under narrower
   exception mapping; inserting start/decision inside the outer try but outside
   those narrow catches preserves owned failure close. `operation_handoff.py:
   133–145,297–338` supplies actual owner checks and same-plan resume.
   `status_writes.py:128–142,450–477` retains the original start token separately
   from the latest acknowledgment and committed cursor. Consequently the proposed
   committed-start lookup can remain valid after later same-operation phases
   without retaining a second history or requiring the latest ack to be start.
   The report requires original admission/session proof, exact current key,
   read-only verification and a second owner lookup after exit, and rejects
   replacement/removal/closure/retirement. It correctly labels both lookup and
   repository verifier as absent prerequisites, not working APIs.

3. Original-UoW and typing risk: report 204–216,261–279 preserves lexical producer
   shells, callback data boundaries, complete original exit, primary cancellation,
   actual bound acknowledgment and unresolved fencing. Native
   `adapters/sqlcipher/async_unit_of_work.py:318–359` can fail during entry after
   acquiring ownership; its factory at :598 returns the real adapter.
   `services/transactions/protocols.py:65–72` does not promise context-manager or
   aclose methods. The proposed local structural intersection therefore describes
   required producer operations without expanding the base protocol or replacing
   the original object. Partial-entry recovery is correctly independent of the
   successful-entry flag. No automatic retry follows from these shells.

4. Consumed-route/first-pass ordering risk: report 314–366 is consistent with
   actual `workflow.py:939–974`, factory :716–742 and
   `two_pass.py:301–326`. The shared pure route-binding predicate checks the
   request/claim/route/session relations without dispatching. Actual
   `route_authorization.py:1705–1748,1807–1850` creates the started provider call
   and claim_begun accounting during consume, then commits before authorize
   returns. The report correctly permits that consumed-but-undispatched state;
   it does not invent a no-call prerequisite. First-pass transaction exit/ack
   precedes run, and the captured key/r+1 flows through the real mandatory run
   port without placing the owner on the shared factory. Repository :598–696
   currently rejects first-pass/validation events; the report calls that out.

5. Settled-success and unchanged-fence risk: report 368–437 follows adopted
   source-writer §4. Actual `provider_execution.py:528–556` settles before normal
   success return. `receipts.py:128–155` verifies accounting, while :157–190
   separately checks the exact turn receipt source and can establish absence.
   Thus report 394–406 correctly requires both in the same read snapshot.
   It returns only call/ledger primitives, exits before issuance, and compares
   the issued permit with the original first-pass fence before mutation entry.
   The mutation reopens exact sources and receipt absence, compares the complete
   tuple, CASes both projections and acknowledges before validation. Repository
   :706–735 hard-codes validation=False in its existing candidate helper, so
   identifying that helper as insufficient is a concrete prerequisite.

6. Receipt branch and signing risk: report 432–495 retains validation key,
   revision and full sources through normal output and both actual limitation
   calls (`two_pass.py:214–219,245–261,270–294`). Its helper/store signatures match
   receipt preparation §3, and its additional preparation read does not replace
   validation preflight. The root receipt adjudication's adopted signing
   amendment requires the same complete expected-receipt baseline, configured
   signer rebuild, and three-way committed equality described in the map.
   Current unowned `SearchReceiptWriterPort.record -> object` (:49–50) and
   factory `receipts: Any` (`workflow.py:677`) are expressly assigned migration
   work. Existing citation dismissal and escaped answer failure close remain
   intact; no second public invocation or automatic continuation is proposed.

7. Scope/acceptance risk: report 497–620 inventories direct caller paths and
   preserves the wider source-writer suite, genuine settlement setup and sole
   migration0022 kernel exception. Focused source search confirms the listed
   direct facade/orchestrator callers in search and privacy integration tests.
   Report 560–600 keeps actual completion, cleanup, replacement, lifecycle,
   restart, publication/owner/API/UI and Gate B work outstanding. The retained
   terminal failure artifact records the 39 missing-status failures; the map
   neither converts them to unrun tests nor claims constructor wiring fixes the
   lifecycle. No source/audit policy is invented by the three §8 proposals.

## Findings and bounded verification limits

Critical: none. Important: none. Minor: none.

The proposed container fields/constructor keywords, lexical shell typing and
names, committed-start tuple/private counterpart, and shared binding helper
remain for root adjudication. This review finds them consistent with the
controlling design; it does not adopt or implement them.

The report is a preparation artifact. Runtime behavior, static typing of the
future protocols, all genuine failure/cancellation/race tests, complete caller
migration and full lifecycle acceptance cannot be verified from its delta.
They remain required by report §§7–8 and the existing contracts. No new tests
were appropriate under the explicit source-only boundary.

Concurrent route edits changed source identities and shifted container anchors
by 140 lines relative to the preparation report. Its §9 expressly marks that
ledger provisional. Refresh accepted final route sources before turning this
map into an implementation brief; this is a verification limit, not a defect
in a report that already requires that refresh.

Observed source SHA-256 identities (not frozen route acceptance inputs):

```text
container.py f3a0b3054a2685273ece7cd6c99487d3edc88f522b6819b54511884c5f9e8ec5
workflow.py 6eb80b324c172c528981b5921e6b617364074837ba8e728c61b4d04812d5952a
two_pass.py 3557a007a1216f61e901e806928e3a6b0bbbbfdef7ccec442f33a252b1826a8f
operation_handoff.py 2b301695502e70d95e4433ee34343e93ad13700cfd6306d900fdc59254b60734
status_writes.py a8bae1745ac9a19d6df00f69e87279091955d279a48e6606430b75ed3f09ec2a
repository 2d91c25b980ec39e3ef2ca87000a7a7cae93908fb33154433cd7111de6dad914
route_authorization.py aa17a24c685863ebf75f64b73891afbea257ec34bfa93b7169a90d8be2de627f
receipts.py 68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5
privacy/authority_store.py d0ee84b9dec8bd23b6b808eb9d99f9af619733a9b6f83c2622e02cd2f48ec935
```

Checks used only source reads/searches, SHA-256 and a declared-hunk comparison.
The task-reviewer spec/quality and severity rubric was applied within the brief's
explicit sole-report-write exception. No production/test changes, Python/SQL,
imports, collection, static/runtime checks, children, Git operations, external
access, credentials, process discovery or cleanup occurred. The sole write is
this review report.
