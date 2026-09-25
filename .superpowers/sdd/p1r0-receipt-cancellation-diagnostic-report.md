# P1R0 persisted-receipt cancellation diagnostic — 2026-09-20

## Result and proof boundary

The existing async PersistedReleaseActionReceiptVerifier.verify returns caller cancellation while its worker's real SQLCipher transaction is still active. This is now dynamically demonstrated, not merely inferred from bare asyncio.to_thread.

```text
PYTHONPATH=. .venv/bin/python .superpowers/sdd/p1r0-receipt-cancellation-diagnostic.py
```

Final command exit0 with the existing LangChain pending-deprecation warning:

```text
POSITIVE CONTROL: real persisted P1R0 authority validates
CANCELLATION REPRODUCED: caller finished while real SQLCipher UoW is active
OWNERSHIP: retained verifier Runner is still running on its worker thread
DRAIN: actual receipt worker completed before verifier cleanup
CLEANUP: factory closed, no transaction, Runner reference cleared
```

Exit0 means the diagnostic confirmed current defects; it is not a repaired-feature passing test. No production file or existing test changed.

## Diagnostic construction

- Uses the existing real SQLCipher migrated_database fixture and executed-release-authority helper with synthetic local owner credentials, keys, proposal, consumed auth, claim and persisted receipt.
- A synchronous positive control first validates the exact real P1R0 receipt chain.
- The proposal-reader wrapper delegates to the original reload_validated_in_uow and then holds at an event inside that real transaction. It does not replace authority checks, return a fake proposal, alter the factory loop guard or mock the UoW.
- The main async caller waits for an explicit worker-start event carrying the actual loop/thread identities, then cancels the verify task.
- Before releasing the worker gate, it asserts caller cancellation is terminal, worker completion has not occurred, the real factory still has an active transaction owner, and the factory is not closed.
- Cleanup releases the worker using call_soon_threadsafe and waits for a real completion marker. It inspects the underlying worker result/error explicitly: one authentic binding-matched result and no worker error.
- Only after the actual worker completes and its transaction owner clears does the diagnostic close the verifier, assert factory closure and cleared Runner reference, and dispose/remove the private synthetic fixture.

Timing uses event synchronization; the 1/5/10/12-second bounds are failure guards, not evidence based on sleeping for an assumed race window. Only one cancellation scenario was executed. Repeated cancellation, worker failure, shutdown failure and actual concurrent close remain future regression cases, not verified here.

This is a function-level lifetime observation. It does not claim a race after the ordinary CLI's asyncio.run returns: that outer Runner normally joins its default executor. Independently awaited verify calls must still have an explicit no-abandon contract if callers may clean up as soon as they finish.

## Impact on the repair

Draining only the new evidence-gate worker cannot establish safe whole-P1R0 lifetime: the persisted P1R0 receipt bridge itself is reached repeatedly after the owner action. Repair planning must cover this bridge and the separately demonstrated flow-runtime wrong-loop shutdown along with the three synchronous evidence dependencies.

The separate caller-context audit expands the central boundary beyond approval:
- async candidate assembly invokes the default synchronous evidence gate and invokes synchronous composition.close while its own loop is running.
- async candidate verification in the publication gate has the same latent verifier boundary.
- the current publication driver supplies composition itself instead of VerificationDependencies, lacks the referenced p1r0_receipt_verifier composition method (falling back to object), and omits composition cleanup. These latter findings are source-audited, not dynamic real publication runs.

See release-evidence-caller-context-audit.md for exact entry points and independent evidence. A repair of approve_p1r0 alone would leave required Ceremony E entry points incomplete. Keep the original full goal intact and the manual publication boundary unchanged.

## Status and preservation

The prior goal turn was progress; this turn also produced evidence changing the repair scope. The requested design choice remains unanswered. The brainstorming review gate still prevents production implementation before the architecture is approved; the continuation prompt is not an answer to the pending choice.

Recommended direction remains preserving the existing async entry points with explicit serialized, cancellation-drained verification ownership and owner-loop cleanup. A synchronous outer wrapper is the alternative, not silently selected.

Diagnostic Ruff check, format check, py_compile and git diff --check pass. All17 accepted storage files and all3 accepted family-runtime files retain their accepted hashes. The inspected previously clean approval/release-action/latency/evidence-gate/factory sources remain unmodified; index empty and HEAD unchanged. No network/install/new venv, real database/key/Keychain/provider/hardware, staging/commit, activation, tag or publication occurred.
