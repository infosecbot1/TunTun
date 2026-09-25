# Event-storage worker/failure applied review

## Verdict

- **SPEC: PASS.** The applied source implements the approved two-definition/six-case replacement at proposal SHA256 `3648c982a9d02813f3fe92e67e839853bf24d3a7f3ec8c450f35386ab4ea036d`.
- **QUALITY: PASS.** No blocking or non-blocking source-quality findings.

## Independent findings

The supplied diff is exactly the diff from frozen before-image `68af05889211754af8e736055565537a248b0c4f5988be1107a181c68d8ebf5c` to current event source `c0ea347af6d6693df4555dae4ecd88ff6cf21950b02a4f25ee1fe4b12792829f`. Bytes before and after the single hunk compare unchanged, so imports, plugin registration, helpers, neighboring tests, and cancellation behavior are preserved. The hunk changes only the two named definitions; matrices remain 2 observer cases plus 4 failure cases.

All seven original assertions remain. The observer captures the exact owned original's bound `run_sync`, delegates to and awaits it once, records its genuine `None` result, and asserts `[None]`; the monkeypatch is an observer, not a fake worker or repository. The post-observation read uses the existing accepted read helper and a separate owned original.

The failure cases still stage two genuine accepted requests, commit the unrelated closure, and capture its complete stored row tuple before opening the failing original. The synchronous callback performs the real `put_*_in_tx`, proves its `None` result and inserted row, then raises the same `RuntimeError`. The single `pytest.raises` encloses only `uow.run_sync(fail)`; unconditional rollback remains in `finally`. Postconditions prove target absence and exact preservation of the unrelated stored tuple, including payload, key id, and MAC bytes.

Lifetimes use the existing `owner_original`, `_canonical_await`, and final custody observation. No new factory, task, mock, timeout, helper, import, or cleanup path is introduced. Existing explicit rollback behavior is retained, and callbacks return only `None` or raise.

ROOT's saved static evidence reports AST exactness plus Ruff and format passing. This review performed source/diff/hash inspection only; it makes no runtime or native-execution claim. The approved six cases and composition controls remain for ROOT execution.
