# Direct memory decisions — root final acceptance

2026-09-22. ACCEPTED SOURCE/OFFLINE for exactly the six paths in owner-approval-direct-memory-event-accepted.sha256. Uncommitted and undeployed. This is not closure/reader, installed/home, or full Phase 1 acceptance.

## Evidence and review

Root read the implementation brief including the expiry-integrity refinement (4e3664/6304a5), complete independent review and final formatting rereview (6304a5/69c198), final author evidence (defc27), final complete fixture delta (821ec6), and final source admission/persistence code (77e626). Earlier full production/test packet reading is retained in the preceding checkpoint. Final fixture delta b2120d contains only two line-wrap collapses; exact reviewed da843a57 bytes were reconstructed from the preserved beforecopy plus original packet and hash-verified before comparison.

Independent Spec, Quality and Task Quality are Approved, no C/I/M implementation findings. Review inputs are original packet SHA34fc3fc61f31caa4eb4902dc1d2de3a89823b8091006a34fb9c647b0aac45887 plus owner-approval-direct-memory-event-format-delta.diff. Root resolves the review's pending-gate qualifications with the evidence below.

Author genuine connected two-test RED a8af8a -> GREEN0360d6; expiry-integrity three-case RED8ab9d8 -> GREENd598f3. Final production focused100passed556b6b; pure37passed48485d; companion269passed744a1d (child decisions, evidence producers, owner memory mutations and dependency direction). These precede two mechanical fixture wraps only; root fresh final-byte gate follows.

Root final command:

```sh
.venv/bin/python -m pytest tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py tests/unit/memory/test_direct_approval_history.py tests/contract/test_dependency_direction.py -q --tb=short
```

Session85399 terminal677ea0: exit0, 139 passed, 2 warnings in76.50s. Earlier67823 became terminal but its final text was omitted by combined tool-output truncation; it is NOT counted as verified evidence. The fresh85399 run supplies the retained final output. All root runtime handles are now terminal.

Warnings are fully retained: inherited LangChainPendingDeprecationWarning about allowed_objects, and expected PydanticSerializationUnexpectedValue for deliberately forged nested proposal_id='forged'. No warning suppression or production relaxation was added. Author companion has only the inherited warning.

Root exact-six Ruff check and format --check36b967: All checks passed;6files already formatted. Root strict mypy command on direct_approval_history.py, local_memory.py, action_memory.py with /private/tmp/tuntun-direct-memory-root-final-mypy: session80725 terminal7f2157 exit0,3sourcefiles clean; inherited unused LocalAuthentication config-section note remains. Author matching statics323f75/28d1e2 retained.

## Scope and preservation

Actual persisted consumed authentication, strict input/returned-context reconstruction, authenticated initial request/empty event slots, source/current-authority re-admission, original transition and direct signed decision share the original owned UoW. Expiry authenticates integrity but remains eventless. No grant freshness/reconsumption, child authority relaxation, fabricated deciding action, schema/public field, or installed operation.

Root final-six hashesfd16a4 match the accepted manifest. Original child/direct/closure beforecopies all verifyfd16a4. Preacceptance auditdc4741 found23manifests130entries74unique, zero unexpected errors and exactly7known direct overlaps. Those7entries alone advance to the final reviewed direct hashes; immutable original copies remain unchanged. Closure's future baseline must preserve this final bootstrap and test fixture.

Goal remains ACTIVE. Previous ETA-only turn classified NO PROGRESS; this turn supplies fresh verification, review resolution and acceptance. Remaining closure, reader/UI, other Phase1 integrations and attended acceptance are not complete. No Git writes, installs, network, listener, credentials, VPN, provider or robot operations.
