# P1R0 async/synchronous evidence-verifier boundary — source diagnosis

2026-09-20; initial read-only source inspection. Updated by the separate synthetic diagnostic in p1r0-loop-boundary-diagnostic-report.md. No production or existing-test mutation for this issue and no real release run.

## Confirmed call chain

- scripts/approve_p1r0.py:155 defines async approve_p1r0. At:185 it directly calls synchronous verify_evidence_set before requesting owner approval.
- _cmd_approve at:332 enters approve_p1r0 via asyncio.run; composition.close is in its outer finally after that run returns.
- scripts/release_evidence_gate.py:239 and:258 synchronously invoke soak/family verification; family verify_trial receives the production family consent verifier at:266.
- scripts/record_family_stage.py:1020-1041 invokes that synchronous consent verify directly.
- The repaired _PersistedFamilyConsentReceiptVerifier rejects a running event loop before creating a coroutine. This guard is intentional: its synchronous API owns a Runner and the factory is bound to that Runner.
- Before the Task2 repair, verify already called Runner.run inside its per-call Runner; invoked from approve_p1r0's running event loop, that also failed. Thus this is a pre-existing call-context incompatibility, not a reason to remove the new guard.
- Other synchronous persisted release verifiers may share the same caller constraint. Inventory those concrete dependencies before selecting a repair.

The ordinary family assemble/verify CLI paths and production run_acceptance composition path are synchronous and put composition.close in finally; they fit the repaired family-verifier contract. No missing-close change was made.

## Current proof boundary

Root dynamically reproduced the actual async approval -> evidence gate -> signed family trial -> production SQLCipher consent failure after the same evidence passed synchronously. Unrelated semantic gates and family-review/unused approval services are explicit test doubles; this is not a full-production ceremony. A separate real runtime read also demonstrates wrong-loop close reporting runtime.closed while its factory remains open. See p1r0-loop-boundary-diagnostic-report.md for the exact command, controls, manual diagnostic cleanup and proof limits. The earlier158 passing tests do not prove this boundary fixed.

## Next bounded work

Promote the synthetic real-SQLCipher diagnostic into a positive failing regression after the ownership design is approved, and cover the other concrete evidence dependencies plus approval runtime cleanup. Preserve the invariant that all evidence is fully verified before prompting/signing/consuming an owner action. Keep the family verifier's synchronous loop guard and current-consent rereads.

Choose an explicit ownership boundary between the async approval flow and synchronous evidence verification. Bare asyncio.to_thread does not provide a function-level cancellation/lifetime guarantee: independently awaited callers can return while work remains. The ordinary CLI asyncio.run does join its default executor on teardown, so no CLI disposal race is claimed solely from that source pattern. An owned worker must finish/drain before verifier/runtime cleanup on success, denial, cancellation or failure; alternatively use a fully consistent async verification interface across the exact dependency graph. Do not reset factory loop bindings or cache successful authority. The existing wrong-loop flow-factory shutdown defect is independent and dynamically demonstrated.

Do not expand Task2 to fix this incidentally, bypass verification with a supplied success object, or claim release readiness. Prepare a separate reviewed implementation plan after reproducing the boundary and inspecting existing non-abandoning worker patterns. No new public ceremony, policy or live authority is authorized by this note.
