# Wake handoff implementation brief

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`

Finish the existing uncommitted Edge-to-Core wake-handoff contract/parser slice using TDD. Own only these files unless a directly covering existing test requires a narrowly scoped adjacent edit:

- `packages/contracts/src/tuntun_contracts/poc/wake_handoff.py`
- `apps/core/src/tuntun_core/services/poc/wake_handoff.py`
- `apps/edge/src/tuntun_edge/bootstrap/wake.py`
- `tests/contract/test_poc_wake_handoff_contract.py`
- `tests/unit/poc/test_wake_handoff_receiver.py`
- `tests/integration/test_wake_handoff_contract.py`

Required behavior:

1. Define a bounded, canonical, length-prefixed JSON wire contract for exactly PCM16, mono, 16 kHz canonical WAV captured only after wake acknowledgement.
2. Bind every frame to a canonical UUID turn ID and a nonnegative, JSON-safe-integer handoff generation.
3. Core must require the expected current generation (or equivalent current binding) and reject stale as well as future frames. Do not discard the generation when producing the Core-domain result.
4. Reject malformed, duplicate-key, noncanonical, oversized, truncated, wrong-format, and extra-data inputs fail closed.
5. Never expose base64 audio, raw audio, reader exception text, or other private payload details in exceptions, causes, reprs, or tracebacks. Use content-free public errors and suppress private causes with `from None`; consider `repr=False` for audio-bearing fields.
6. Keep services free of concrete adapters and side effects.
7. This is a wire contract/receiver slice only. Do not claim or invent a deployed SSH production lifecycle.
8. Preserve Python 3.11 compatibility and existing behavior outside this boundary.

Verification:

- Prove RED then GREEN for each new behavior in the report.
- Run the focused new tests plus all directly adjacent wake/bootstrap tests.
- Run Ruff check/format and strict mypy on touched files.
- Inspect `git diff --check`.
- Stage and commit only the owned files with a focused commit.

Write the full report, including exact commands and outputs, to `.superpowers/sdd/wake-handoff-report.md`. Return only DONE/DONE_WITH_CONCERNS/BLOCKED, commit SHA, one-line test summary, and concerns.
