# Memory staging repair — ROOT execution report

## Outcome

Independent final source/execution audit bcf28019487ff5350432729946661138f391b5d716b279e1bbbba428305f491a ACCEPT; ROOT read full report b3f17a. Successor source review fd7ebf67 also ACCEPT. All four continuation checkpoints updated.

The migrated memory singleton passed; the containing eleven exact selectors passed **20 cases, two warnings, 10.64 seconds**, exit 0 (44ae13, session50092 terminal). Focus c91451 passed one overlapping case in 1.60 seconds. No ROOT runtime is live. These are 20 DB-backed cases in a mixed 50-case module, not full-module or home-readiness acceptance. Historical overview140 and action82 were not rerun or added.

## Change and verification

Only tests/integration/storage/test_owner_approval_evidence_producers.py changed: 7af45948 / 43,082 characters to e033346f / 45,353 characters. Complete candidate9079b89e; the only formatting normalization collapsed the ProfileCrypto constructor before application. All 32 other top-level non-import nodes are AST-identical. Original same-UOW stage_in_uow, both read callbacks/assertions and rollback remain exact. One canonical worker first commits the original household/two-adult seed, then owns the staging original; no staging commit, new factory or local close.

Independent review rejected v1 before application because its 25-byte label violated the actual Profile minimum. ROOT's explicit minor test-data correction uses real ProfileCrypto and the existing profile keys to seal the original label text separately for both original subject/version bindings. Other seed fields and SQL remain exact; ciphertext bytes deliberately differ. The fixed original memory clock remains separate and case.clock is untouched. The existing real scoped-profile facade remains enabled. This proves neither family qualification nor memory approval/authentication/execution.

Actual pure model/AEAD control ce2248 confirms old-label rejection and corrected validation/round-trip, not DB success. ROOT AST ce345a verifies original statements, normalized seed and exact eleven-selector/twenty-case expansion. Ruff99af83 and format535633 exit0. Final68 source pins show only the producer change; other67 unchanged. Source/beforeimage at /private/tmp/tuntun-memory-stage-evidence.lwp3a2; complete commands/results in approval-memory-*.json/txt.

The two pytest warnings are retained: LangChain pending allowed_objects default change and already-imported owner_lockout_support assertion rewrite. They were also present in prior accepted runs; no pristine-output claim is made. No shared helper, production policy or custody phase changed.

## Separate major design gate

HTTP full-runtime custody design9cdd3321 incorporates independent reviewf861f888's offline-ASR proof amendment. Provenance review738f97bb establishes only source-feasible normal auth/read/preparation paths; unchanged seed cannot prove enrolled installed scope. All original twelve HTTP cases remain unimplemented on accepted custody. The new pre-facade/full-runtime process-lock and partial-build cleanup responsibilities require explicit approval. ROOT requested that approval through the async question; no response or implementation authority is assumed.

Goal ACTIVE/incomplete. Installed home audio/Reachy/Stop checks, full controlled search, GateB decisions and wider Phase1 delivery remain open. No VPN/network/robot/listener/installed DB/credential changes, installs, Git writes or deletion.
