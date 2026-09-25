# Child-memory accepted ownership implementation plan

> For agentic workers: use superpowers:subagent-driven-development. ROOT alone applies Python and runs statics/native checks.

Goal: migrate the remaining original child authority rollback definition, retaining both k2/n1 cases and the genuine signed-consent, persisted-receipt, verifier/mapper and public staging chain.

Architecture: existing guest_identity_services_only_inputs sole factory; actual full identity True/full action-memory with original child clock; original seed in first canonical phase, synchronous observed receipt commit/restoration interval, then second canonical phase for genuine mapping and original poison/rollback oracles. No new native owner or production change.

Tech stack: existing Python/pytest/SQLCipher/.venv. No install or Git writes.

## Global constraints

Requirements are the complete child-memory-design.md, child-memory-design-review.md and approval-child-memory-root-decision.md; exact code proposal230fe4c6 is in approval-child-memory-proposal.md. Keep every original oracle, child class, SQL field/order, real signer/receipt/mapper, public stage transaction, five executed seed SQL statements and16 receipt values. Original shared child helper module and all other producer definitions remain untouched. No installed data, credentials, VPN/network/listener/robot or HTTP lifecycle work.

## Task: single complete producer slice

Files:
- Modify only tests/integration/storage/test_owner_approval_evidence_producers.py (baselinef181d2f9).
- Reference unchanged tests/owner_lockout_support.py17f33038 and tests/fixtures/owner_lockout_custody.py329785fb.
- Preserve tests/integration/memory/test_child_memory_proposal_authority.pyae043d51.

Interfaces: the four complete helpers and original two-case replacement are supplied in proposal230fe4c6. Synchronous _accepted_child_store_receipt(custody, receipt) uses actual owner_sync_connection; accepted provider-output helper invokes it outside both async canonical phases. Explicit same-name aliases preserve the two now-unused legacy imported helper exports.

- [x] Read original/design/actual ownership code; ROOT-approved minor test choices saved.
- [x] Preserve existing failing/legacy test semantics without launching uncontrolled legacy native or manufactured missing-helper RED.
- [x] Snapshot original source and fresh86 reference pins; previous78 all unchanged.
- [x] Eight finite pure-flow controls cb9acf: success/body failure/rollback/restore/close combinations; no native acceptance.
- [x] Independent exact review8d57e186 accepted; coherent slice applied with same-name import aliases.
- [x] ASTdb6407, Ruff5d24e5 and format197eb8 passed.
- [x] Focus2 f4a9f5 exit0:2passed,2warnings,1.86s.
- [x] Final52 b6acf4 exit0:52passed,2warnings,24.64s (all51producer+1regression).
- [x] Final source/command audit a785ab8f ACCEPT, fresh86 pins and four checkpoints updated (ROOT full read d9b8a3).

Execution uses existing180second process-group supervisor,512MiB freefloor,no bytecode/pytestcache and nativealone. Scratch: /private/tmp/tuntun-child-memory.XvulBP. New native basetemps focus2 and final52; no whole unsafe legacy module selection until source proves every test has migrated. Pure control compiles AST-extracted exact test helper/context with modeled connection failures, never imports SQLCipher; it cannot prove actual FK/receipt/runtime behavior.

All genuine failures remain visible and must be diagnosed before broader execution. No timeout increases, fake provider-call rows, facade/authority substitutions or easier per-row count oracles.
