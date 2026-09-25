# Independent remaining sequential-A owner-approval views applied review

Verdict: **SPEC — PASS. QUALITY — PASS.** No applied-source blocker or actionable finding was found. Runtime evidence remains separate.

Reviewed applied views source `e5469a59bdfd9e36bda24f158a7c42b41b716bc080183faef95daa6e57253b7c` against frozen post-opening baseline `b440aacc942467a3f42129d4f805d6ef6f10b441e3d7c6a08ae1a19387a1d919`, exact proposal `7ae5055b58de3c0b3609198bac9030b1ab0c0e85d527893798a611761e1340f3`, and verifier `/private/tmp/tuntun-approval-views.uUCZTk/verify-remaining-a.py` (`043093318b7d0fbaaba98b167200625834193637eab575e64b37e507c17fc5b4`).

## SPEC

- The baseline/current diff is confined to the seven reviewed definitions and their fixture decorators. Accepted harness/helpers, the opening-four definitions, imports, fixtures, neighboring definitions and production code remain unchanged.
- All seven applied blocks match the exact proposal. Six singleton definitions remain singletons and the original ordered guardian/authority matrix remains two cases, preserving seven definitions/eight cases.
- Status-change denial still issues the hint before genuine `_decide_child`, whose real preparation, signed WebAuthn verification and owner mutation execution remain unchanged. Its stale resolver uses one owned original, retains narrowly scoped `PermissionError` and unconditional rollback, and adds only rolled-back/exit/release proof.
- Guardian insertion/reassignment and authority-generation increment preserve their original branch SQL, arguments, transaction grouping, exactly-one-row assertion and historical oracles. Their resolver remains a separate owned interval with the original denial and unconditional rollback.
- Captured-operation conflict retains exact `replace`, target UUID, target version one and proposal-version-one predicate, followed by the original production-reader `(PermissionError, ValueError)` scope.
- Both large-generation definitions retain `2**53 + 1`, distinct authority versus guardian columns, exact rowcount assertions and their distinct consent-health/history results.
- Schema preservation is exact. The snapshot still materializes the same ordered tuple of tuples from the same UNION query and parameters. The version-two UPDATE remains alone inside `pytest.raises(IntegrityError)` plus a `commit=True` owned sync connection. Failure does not claim or add an explicit rollback: the helper retains the primary, closes the actual connection, and the unchanged after-snapshot equality proves the failed transaction left the version-one graph intact.
- Both forged version-two model negatives remain literal and narrowly scoped to `ValueError`. The pre-issued valid version-one handle still resolves successfully in a fourth owned original and rolls back unconditionally before terminal proof.
- Consent revocation retains the original bound revoke command/auth helper, current consent, real `ConsentService.revoke`, cascade/audit/commit graph, `granted is False`, clock substitution, needs-attention history and stale-handle denial. No receipt, cascade, enrolled fence or authority result is fabricated.
- All seven direct SQL call sites retain their original literals, arguments and order. Mutations use committed owned sync connections; snapshots return only detached tuple data from noncommitting owned connections. Exactly four direct resolver originals remain, all on `h.factory` with unconditional rollback and release proof.
- Each definition runs one canonical exercise on `case.factory` and finishes with custody observation. No source adds registration after first original, a second factory/scope authority, installation transition, overlapping original, engine/path close or cleanup policy.

## QUALITY

- Direct inspection of the applied diff found only the reviewed fixture/canonical wrappers, owned seam substitutions and post-exit assertions. No unrelated formatting or semantic drift was found.
- The saved verifier compares each complete original body after only the declared ownership normalization, preserves original decorator matrices, checks exactly four owned intervals and exact equality of all other top-level nodes. ROOT reports the verifier plus Ruff check/format passing at GREEN chunk `11bb77`; its prior RED `4a7084` correctly detected the legacy unowned fixture.
- Failure attribution stays precise: schema rejection is caught at the owned sync interval and proved by snapshot; resolver denials remain inside their originals; custody observation occurs after canonical worker settlement. No live row/cursor/connection crosses an ownership boundary.

## Execution and source-pin audit

- Saved native evidence `approval-views-sequential-remaining-a-native19.json` (`00c6112125506e387b53986c9d256ce9306735aee93942177063f57f1e96f032`) records the explicit 17-node command: the eight newly migrated remaining-A cases, the prior opening eleven cases (including their parameter expansion), and the three established controls with intentional overlap rather than additive counting. The terminal chunk is `ead671`, session `77561`, exit code 0, with `19 passed, 2 warnings in 17.85s`; the artifact pins source `e5469a59bdfd9e36bda24f158a7c42b41b716bc080183faef95daa6e57253b7c`.
- Saved static evidence `approval-views-sequential-remaining-a-static.json` (`8d8adae024a50ed8066a653ee791406ec0a278825de2bfc0edb0abb1a4b4b6f5`) preserves the expected RED `4a7084` and successful GREEN `11bb77`, including the seven whole-body/matrix, four-owned-interval, other-top-level, Ruff-check and format checks.
- Saved manifest `approval-views-sequential-remaining-a-final103.json` (`1db210582313b60212eb68a3bdc945f586d4eafb856a0b94b63e648a5cd471da`) contains 103 before and 103 after paths. I independently rehashed all 103 current files with `shasum -a 256 -c`: all matched. Recomputing the before/after delta yields exactly `tests/integration/storage/test_owner_approval_views.py`, from `b440aacc942467a3f42129d4f805d6ef6f10b441e3d7c6a08ae1a19387a1d919` to `e5469a59bdfd9e36bda24f158a7c42b41b716bc080183faef95daa6e57253b7c`; the other 102 entries are unchanged.

These bounded execution and pin artifacts close the runtime-evidence portion of this review without making a whole-repository or home-directory claim. Review activity was limited to shell/JavaScript source, artifact and hash reads plus this Markdown write. No Python/import, static, native/test, network, installed-tool, Git, or application-source action was performed.
