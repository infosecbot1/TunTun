# Signed-history metadata correction — root acceptance

ACCEPTED SOURCE/OFFLINE, uncommitted and undeployed. Exact eight-file correction
only; no full history verifier, event writer, approval GET, installed or home claim.

Root read the entire before-relative packet, actual affected source and tests,
full final author report c4962a and independent review f8c12c. Review is Spec
Compliant / Quality Approved, no findings. Its final-gate condition is now closed.
The brief's source-backed target-version correction supersedes the old design
review's mistaken assumption that MemoryProposalDraft permits unsafe JSON integers.

## Fresh root verification

```sh
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py -q --tb=short
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_producers.py tests/unit/api/test_owner_approval_tokens.py tests/integration/storage/test_owner_approval_locator_compatibility.py tests/integration/storage/test_child_memory_approval_locator_migration.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/memory/test_child_memory_end_to_end.py -q --tb=short
```

- Pure98815 ->8c8b32, exit0:383 passed15.10s, no warnings.
- Actual producer plus complete final Task4B compatibility75262 ->2eb828,
  exit0:223 passed253.21s, one existing LangGraph allowed_objects warning.
- `.venv/bin/ruff check` exact eight manifest files:6562 ->613582, exit0.
- `.venv/bin/ruff format --check` same eight:82561 ->5b7787, exit0,8formatted.
- `.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-history-metadata-root-mypy`
  with the five production manifest files:69206 ->1ab63c, exit0,5sources pass.
  Existing unused LocalAuthentication configuration note remains.
- Full working-tree `git diff --check`:f3cecb, exit0.

All root and author gate handles are terminal. No source edits occurred during or
after final gates. The two root pytest selections cover606 distinct cases; no
whole-project percentage or installed readiness follows from that count.

Author's additional required eight-module SQL/compatibility gate28104 ->3a170a
passed271cases in688.48s with the same existing warning. Full command and results
are in its main-read report. Genuine three-case SQL drift regression was RED
58637/5d2c0c then GREEN36927/e04110. The initial377pass/4invalid large-draft fixture
failures are separately disclosed, not product RED; no contract bypass was used.

## Reviewed behavior

Actual called request producers sign exact raw memory sensitivity/target version;
repository rejects same-band/raw-version drift in the caller transaction. Action
requests explicitly carry None for these memory-only members. Mandatory original
grant time is separate from memory transition time and equal for action acceptance.
Primitive action rows carry exact key/32-byte commitment envelope, not private data.
Safe target integer domain matches inherited ContractModel1..2**53-1. Actor
generation's distinct decimal-string extension and full-draft HMAC implementation
remain unchanged. Missing new unreleased format1 fields fail closed without backfill.

## Exact artifacts and preservation

- Packet SHA256:fec8806cbb605487bba6388d62b62253e300f1d3a5499f8bdfb631606facf3eb.
- Final author report:a27184b026332af1ac903e73332e450e17c1b188c16d01d74f9ee4f0a3b71ef2.
- Independent review:e32d52f6588cf6e9a9b58fa0ee6584ce28daad10299b238b6c4174c60a7ed3d0.
- All eight beforecopies rehashed unchanged; all eight final bytes match the
  reviewed packet and the new owner-approval-history-metadata-accepted.sha256.
- Other32accepted paths reverified unchanged (896c0c). Final baseline audit:
 489files,465unchanged,24previously authorized overlaps,0missing; no new unexpected
 drift. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09 and index empty.

Affected pure/producers/normalization accepted manifests are updated to these
reviewed current bytes. Their earlier root-final evidence remains historical and
is supplemented by this correction; unchanged members retain prior acceptance.

Full Phase1 goal remains ACTIVE. Next Task3C2 pure verifier/selection brief has an
independent approved review994dc3 with source-local timing/status clarifications.
Only its new tests are authoring-authorized until root preserves four new before-
copies and releases exact source ownership. The later real event writers, direct
grant integration, enrollment provider/result carrier, SQL selector and owner GET
still require implementation and their own production evidence.
