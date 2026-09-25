# Event-storage observers applied review

## Verdict

- **SPEC: PASS.** The frozen after-snapshot applies the approved two-definition/three-case observer proposal `9ef00ef0678d684b419a080afe7cf10267c7ff0401583a1d6c50d14085d0645c`.
- **QUALITY: PASS.** No blocking or advisory source-quality findings.

## Independent findings

The complete frozen diff from before `d56aab0b115e7c4d701700174511b381cf0ea319f1f4003f4c256848745acda3` to after `0fe5a111f3e30139f849b58bc7837cb6b9c4ab2cc74961d8f423c08981c74a0f` changes only the two named definitions and decorators. The prefix, span between definitions, and suffix compare byte-for-byte unchanged; helpers, imports, the other 24 tests, and cancellation code are therefore outside this application. The singleton indirect case does not multiply the preserved `1 + 2` matrix.

The async-pair observer retains all six original assertions in order. Accepted staging and both committed event writes finish before the observed original is allocated. Its watcher captures and delegates to that exact owned original's bound `run_sync`; no fake worker or repository replaces the read. Signer hooks delegate to the exact captured opener methods. Caller identity, opener records, SQL statements, and the watcher all live inside the canonical worker. The SQL listener targets the actual custody engine only for the reader interval, and cleanup remains exactly `event.remove(...)` followed by `await uow.rollback()`; no stronger cleanup wrapper or changed error precedence was introduced.

The clean-format observer also retains its six original assertions and both namespaces. It authenticates the accepted request, snapshots the complete request envelope and source scalars before observation, delegates through the real owned `run_sync`, and checks `len(calls) == 1` before the deliberate same-original `_rows` control adds a second call. The request opener remains exactly once on the canonical caller thread. Explicit rollback precedes full post-rollback request-byte and source-scalar equality checks.

The accepted `_accepted_stored_pair_source_scalars` dependency is present and unchanged between snapshots. It uses `owner_original`, the existing native scalar callback, unconditional rollback, detached tuple return, and transaction/terminal-release assertions. Each applied case uses one accepted full production, one canonical await, directly owned observed originals, and final custody observation. No import, helper, factory, engine, facade, authority, lifecycle primitive, timeout, retry, cleanup rule, or cancellation behavior was added.

Saved static chunk `a796a9` exited `0` and reports two exact normalized original bodies/matrices, 12 assertions, two explicit originals, exact proposal blocks, unchanged helpers/imports and 24 other tests, plus passing Ruff and format checks. This review used only frozen source/diff/hash reads and the saved static record; it makes no runtime or native-execution claim.
