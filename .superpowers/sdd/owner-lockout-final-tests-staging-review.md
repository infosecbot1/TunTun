# Owner-lockout final test modules — independent staging review

## Disposition

Accept this bounded source staging. No actionable P1/P2 finding was found. The three actual files preserve the accepted terminal/readback four-case and closed-scope fifteen-case recipes. This is not collection, runtime, connected Tasks 1–3 acceptance, public recovery authorization or Task 4 qualification.

Only this report was written. No Python, imports, collection, tests, runtime, lint, Git, network or source edits were performed by the reviewer. ROOT's AST/lint/format and retention runtime results are separate evidence, not checks executed by this reviewer.

## Independently checked identities

| Artifact | SHA-256 |
| --- | --- |
| `tests/integration/storage/test_owner_lockout_terminal_readback.py` | `58b0c4c7560a2b19b0f1e3c202aff52749396d9fdf050475bd3f2eef4b9b8a0c` |
| `tests/fixtures/owner_lockout_terminal_probe.py` | `eb862959aba338cf4dda57ab9619d8603f6f67f2b71ccf31e2eb4aeeae770da3` |
| `tests/integration/storage/test_owner_lockout_closed_scope.py` | `014150c5c7357df91e0d8393a1e3edd45e609d19879317320d7b2a31b59a6cfc` |
| `owner-lockout-final-tests-staging-source.json` | `e4c5e995baacce117c2759c035dfbd360604e42b521cb07f776196bc51379ced` |
| Accepted terminal/readback plan | `2d942391a8364245bad059d96164334ebba615b76800041439753301d606dc9b` |
| Accepted closed-scope successor | `96eba2f1e304a1ae78891ee349f2889d731b00aaf0214b33bf4827a4a5d6d3ff` |
| Current shared custody helper | `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956` |

Read ROOT's complete staging release, the complete terminal/readback appendix and its independent review, and the previously reviewed complete closed-scope successor. Extracted the three exact Python blocks read-only and compared each to its staging-packet source: all three are byte-identical. Read every packet-source/current-file diff. Differences are formatting and import ordering only; imports retain their names/aliases, and test/helper statements, arguments, constants, SQL and assertions remain unchanged. Import-order normalization is not represented as proof of import success with missing prerequisites.

## Preserved acceptance seams

- **Finite inventory:** Static inspection retains three terminal test functions expanding to four cases (held-original child, entered readback unavailable/conflicting, commit-before-effect) and five closed-scope functions expanding to fifteen (eleven hostile finish variants and four controls/composition negatives). The probe is a child module, not an added collected case. No original recipe case is removed or new matrix added. These are authored counts, not a collection result.
- **Held original:** The explicit `_PROBE_MODULE = "tests.fixtures.owner_lockout_terminal_probe"` is retained; launch does not use pytest's potentially shortened `__name__`. Fixture/service imports remain child-local in `_probe`. The exact real commit/native-close/async-close forwarding hooks, three same-owner attempts, zero readback, original primary identity, committed-but-incomplete outcome, factory/lease/native/guard/registry roots and actual fixture teardown refusal are intact. Parent requires normal child exit and the exact report with `cleanup_complete: False`; a timed-out child is failure. No observer SQL, flag assignment, hold clearing or repair finalizer is added while the original remains held.
- **Readback and rollback:** Both entered-readback variants first forward the real committed-effects checker. One performs a real unavailable SQL read; the other changes only the replacement credential's origin inside the actual readback transaction and re-invokes the real checker. Exact primary/secondary diagnostics, committed first original, rolled-back second original, whole-database comparison and same-run idempotent replay remain. The commit-before-effect test still raises before forwarding commit, then requires two genuine rolled-back/released originals, exact pending state restoration and one fresh successful same-run retry; Python attempt counters are not mistaken for durable effects.
- **Closed installation/scope:** Genuine signed fixture provenance, closed projection and pending epoch positive control, eleven exact hostile exception oracles, passive forwarding observer, same primary/original identity, zero final-factor/replacement calls, actual rollback/full release and whole-database equality are preserved. The previously corrected wrong-factory case now contains `pytest.raises(TypeError)` at actual line 399 and `type(caught.value) is TypeError` at 401, plus the exact message and no-original/native/file assertions. The different target and never-entered genuine original retain their real adapter/identity checks and same-task cleanup.
- **Current custody:** All three files import the existing helper; none embeds or restores the rejected colliding SQLAlchemy receiver. Current `830098bf…` changes only that previously reviewed receiver-name compatibility fix relative to `32856b6a…`; interfaces used here, allocation observation, same-task original close, primary retention, guarded synchronous connection and release-gated cleanup remain unchanged. The future shared support must consume this actual helper and its accepted amendments rather than the historical pinned bytes.
- **Honest scope:** The fixture's synthetic internal candidate/evidence is not presented as a production enrollment/qualification ceremony. The held-child scenario ends by normal process exit without pretending native cleanup succeeded. Missing composed support, records, repository, closed authority and committer remain explicitly identified prerequisites; their absence is not behavioral RED.

## Handoff boundary

The staged source matches the two accepted appendices and is suitable for ROOT's later coherent composition. Do not import/collect/run these modules until those already-required dependencies are composed and independently released. Existing retained controls and the finite future runtime gates remain required; the unrelated seven-case retention GREEN does not satisfy any of these nineteen cases. No production or installed-system action is authorized by this staging review.
