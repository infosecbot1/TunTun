# Next bounded bulk diagnostic — profile synchronous authentication only

Source-only plan; **not executed or applied**. ROOT alone may add/remove temporary diagnostics and run the selected case. ROOT reports native31 terminal `f8051f` passed, including observer/FK3 and excluding bulk3. No further phases, deadlines, counts or repairs are approved.

## One diagnostic question

The measured first-data→authenticated-selection interval was about6.13s. Determine whether its synchronous authentication work is dominated by evidence decode/reseal/canonical encoding, repeated exact field/type validation, or snapshot normalization. Source does not establish which dominates.

Use the genuine already accepted cumulative **extra_receipt=False** case, same factory/custody/seed and all original assertions. Temporarily profile only the existing synchronous `approval_history_support_selection(initial, keys=_keys())` call inside `_accepted_snapshot_read`. Do not profile SQL, replay exported envelopes, construct synthetic signatures, run a standalone fixture, alter the timer, or move work to another worker.

The earlier elapsed marker may include the preceding `approval_history_snapshot_from_data(first)` depending on its precise placement. Keep that reconstruction unchanged and outside this first profiler window; report that scope accurately rather than equating profile duration with the entire6.13s interval.

## Exact temporary instrumentation shape

ROOT may temporarily import only standard-library `cProfile` and `pstats` in the test module. After `initial = approval_history_snapshot_from_data(first)`, replace only the existing selection assignment with the following diagnostic wrapper. No production function is edited:

```python
profile = cProfile.Profile()
profile.enable()
try:
    selection = approval_history_support_selection(initial, keys=_keys())
finally:
    profile.disable()
    profile_rows = pstats.Stats(profile).stats
    ranked = sorted(
        profile_rows.items(),
        key=lambda item: item[1][3],
        reverse=True,
    )[:20]
    print("approval_selection_profile_top20", flush=True)
    for (filename, line, name), (primitive, total, own, cumulative, _) in ranked:
        print(
            filename.rsplit("/", 1)[-1],
            line,
            name,
            primitive,
            total,
            round(own, 6),
            round(cumulative, 6),
            flush=True,
        )
```

Print only code-file basename/line/function name, call counts, own/cumulative times. Never print `initial`, selection, evidence payloads, parameters, keys, locals, return objects, caller mappings or full profiler structures. Do not `dump_stats`, pickle/save inputs or export signed data. The profile object holds timing/call metadata; it does not require serializing input evidence.

`cProfile` observes this synchronous current-thread call graph; there is no await/native callback inside the profiled operation. Enable immediately before that call and disable in finally before later support SQL. The original surrounding owned reader finally rollback remains unchanged.

ROOT should run exactly the one existing False case once through its established native lane after source/preservation checks. The unchanged10-second worker may still time out, and deterministic profiler overhead may worsen elapsed time; this run is diagnostic only, not acceptance or a valid performance comparison. Await real terminal settlement and native release. Remove the temporary imports/wrapper afterward and verify restoration before any later acceptance run.

## Source-supported competing costs

1. **Decode and canonical reseal:** `ApprovalEvidenceCommitments._open` verifies commitment, parses JSON with duplicate-key checks, calls typed `_decode`, then invokes `_seal` and compares exact canonical payload bytes. `_seal` repeats value post-init checks, recursive `_encode`, `canonical_mapping_bytes`, and a commitment computation. For cumulative first selection, the original2050 request+decision envelopes are each genuinely opened. These are mandatory correctness paths, not redundant work established safe to remove.
2. **Field/type normalization:** `_decode` reconstructs nested keys/commitments, UUIDs, times and dataclasses. Their post-init/`_exact`/`_text`/`_time` checks recur; `_text` performs normalization and per-character category checks. `_canonical_value` recursively normalizes strings/Mapping/list values before RFC8785 encoding. Counters and own time can distinguish these loops from their callers.
3. **Snapshot normalization:** `_authenticate` begins by rebuilding a validated snapshot from `_snapshot_data`, then indexes source/evidence rows and matches typed request fields. `approval_history_support_selection` adds source/relationship validation and exact sorted ID vectors. This phase is pure Python over the genuine detached loader output; profiling it does not require opening another original.
4. **Commitment derivation/model construction:** each `_commit` reaches `PrivateCommitmentService.commit_private`, purpose-key derivation, framed HMAC and validated `Commitment` creation. The reseal path computes commitment again. Profile rather than assume cryptography or model construction is dominant.

A later cumulative full verifier repeats authentication, but it is **outside this requested first diagnostic**. Do not add a second profiler window/run automatically.

## Required source map

- `tests/integration/storage/test_owner_approval_snapshots.py`: original accepted reader callsite and exact False selector; only temporary diagnostic location.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py`: `approval_history_support_selection`, `_authenticate`, snapshot reconstruction and matching; pin `47c2c491cace2945f8576f7e150bff637ed9090f5dfad1362788b62e6c595fd3`.
- `apps/core/src/tuntun_core/services/actions/approval_evidence.py`: `_open`, `_seal`, `_decode`, `_encode`, dataclass validators; pin `7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa`.
- `packages/contracts/src/tuntun_contracts/base.py`: `_canonical_value`, `canonical_mapping_bytes`, Commitment validation; pin `312f687974cf11f13fd0cd2e7a225a300fb37b2207141961f5a4e21f8efeba1b`.
- `packages/contracts/src/tuntun_contracts/commitments.py`: purpose-key derivation and framed HMAC; pin `812bc39bffbad7a0a18cad04fb5b3de29ccc9c93f2025ac05af9fff2ee7f19e6`.
- `apps/core/src/tuntun_core/services/identity/runtime.py`: genuine commitment service delegation.
- Existing `tests/owner_lockout_support.py` and custody remain unchanged: same canonical cap, settlement and native proof.

The next decision should follow top cumulative **and own** times/counts. Cumulative rows overlap and must not be summed. A high caller cumulative time alone is not evidence that its own implementation is slow. No cache, validation bypass, canonicalization rewrite, signature shortcut, production optimization or phase repair is proposed here.

