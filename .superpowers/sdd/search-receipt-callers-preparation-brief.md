# Original receipt callers — isolated source preparation

2026-09-23. Parallelize the existing B2+C caller migration without changing any
currently importable helper or racing the sole writer. This is not new scope or
permission to waive any existing receipt/lifecycle assertion.

The writer confirms `tests/integration/search/test_search_receipts.py` is wholly
unedited and can be reserved. Root observed SHA-256
`3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0`
(6fef8f). Root and preparer MUST NOT edit that actual module during preparation:
other callers import its helpers. Writer must preserve that module until handback.

## Exclusive NEW artifacts

`/root/receipt_financial_drift_preparation` may author only:

- `.superpowers/sdd/search-receipt-callers-prepared.patch` — a complete applicable
  apply_patch-format delta for the one existing test module, NOT applied;
- `.superpowers/sdd/search-receipt-callers-preparation-report.md`.

No existing source/test/helper/report/ledger edits. No runtime, Python/import/
collect/SQL/tests/statics, children, Git writes, installs/downloads/network/
installed DB/credentials/Keychain/robot/native capture/VPN/process action/cleanup.
Use apply_patch to author these artifacts. Sole runtime remains the implementation
writer. The pending patch has no authority for imports/collection/application.

## Required reading and actual migration

Read the entire existing module and its complete before-image, the existing
answer-path implementation brief, adopted receipt root adjudication/signing
amendment, and current actual record/preparation/resume signatures. Read current
`test_search_status_answer_shells._case`, genuine signing helpers, and actual
owned lifetime/validation helpers completely enough to use their real contracts.
TDD/testing-anti-patterns applies; preparation cannot claim RED/GREEN.

Migrate the nine original tests to authentic same-graph ANSWERING ownership,
retained validation fence and sealed preparation, real source finance/native
original/commit/exit/ack. Reuse existing helpers; no copied parallel authority
stack, optional owner fallback, fake candidates, positive verifier doubles,
unsigned finance or invented slot retirement. Preserve all original decisions,
parameterizations, sentinel nonpersistence, real accounting/route/source checks,
expiry and forged-usage cases. Exact tests/names and assertion mapping belong in
the report. Constructor/signature failures are not behavioral RED.

Preserve `_settled_route` BYTES UNCHANGED, including signature/body; it is shared
with predecessor/deletion paths. Preserve public fixture helper `_draft` and
`_excerpt` semantics used by other modules. The actual module remains unchanged
while you author the held patch so existing imports are safe.

Replace obsolete implicit repeated record/equality adoption with the adopted
explicit same-owner sealed rollback/committed continuation. Preserve original
idempotency/conflicting-result intent: genuine lost-delivery/rollback authority,
no replacement draft/preparation/provider call/time, exact original receipt and
rejection of changed answer/first-pass input. Do not assert an obsolete error type
or public retry API as if still contractual. Explain the mapping explicitly.

The original successful ordinary-close test must retain its actual lifecycle
requirements. If it reaches the known unimplemented D completion instead of a
genuine clean close, leave that real failure visible and report the precise
prerequisite; no skip/xfail, new graph, fabricated retirement, catch-and-pass,
fake cleanup success or weakened expectation. Do not change its claimed success
into a narrower cleanup-failure test merely to obtain green.

The record-signature test must require mandatory handoff/record/ownership fields
without permitting caller-supplied settlement/cost/signatures. This is a real API
migration; it must not become a loose subset check accepting optional ownership.

## Handback

Read back the full patch and report. Verify by source comparison that all nine
tests and original parameterizations remain and shared `_settled_route` is absent
from edit hunks. Record source/helper hashes, exact intended command and all
known D/unfulfilled requirements. Do not apply even for syntax checks. Freeze and
hand back. Root reads/authorizes; writer verifies original hash, captures its
before-image, applies with apply_patch, and owns all runtime/classification/fixes.
No other current held draft or production scope is released by this preparation.
