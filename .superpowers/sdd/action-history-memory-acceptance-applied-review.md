# Action-history memory acceptance: applied review

**SPEC ACCEPT; QUALITY ACCEPT. No blocking applied-source finding.** Scope is exactly the one memory-acceptance test, allowed imports and plugin declaration. Native execution has not been performed by this reviewer and remains a separate gate.

Independent full-file shell reads and JavaScript text comparisons establish:

- The complete applied target equals the reviewed proposal's replacement, with **only** the formatter's folding of the three-line `parametrize` decorator into one line.
- All neighboring fixture/helper/test bodies are byte-identical to the frozen baseline.
- The entire import/configuration prefix equals the baseline after precisely the authorized changes: remove migrated-database and legacy runtime aliases; add lockout support, final observation and accepted views-harness imports; add the explicit lockout plugin declaration. No other import or module behavior changed.
- Both original and applied target contain exactly six assertion statements.

The original public `_prepare` → real WebAuthn `_verify` → `owner.mutations.execute` sequence is literal unchanged. Five decision assertions are literal unchanged; persisted grant-consumption equality remains the sixth, now using a detached scalar from the exact original consumed-time SQL and grant UUID parameter. Event evidence still comes from unchanged `_event_data` and unchanged `_decision`/signer, preserving ordered SQL, nested tuple conversion and authenticated receipt-bound decision interpretation.

The two awaited `_canonical_sql` callbacks use the same accepted factory, return only closed tuples/scalars, and each completes its own rollback/exit before returning. The full exercise uses one unchanged canonical envelope followed by the accepted global observation gate; no new timeout, engine/factory, recovery task, fake authority, direct close, commit or publication substitute appears.

The imported views helper remains the previously reviewed sole-factory/full-owner-graph composition. Existing facade/signal registration and exact bound authority precede first consent originals; the full public graph precedes target preparation/verification/execution. Genuine consent/service ordering and the historical orphan receipt/public stager boundary are not changed. The explicit target plugin and narrow underscore-helper import retain the source-level cycle/collection assessment from the exact review, subject to fresh target-first runtime verification.

Read the prose-only amended proposal `7890a4d0…`: the prior nonblocking Core-proof overstatement is resolved. It now correctly assigns original/native/sticky-error observation to `require_owner_observation` and final factory/engine shutdown to fixture finalization. Exact code is unchanged from reviewed `bf43ae6d…` apart from the applied decorator formatting.

ROOT reports exact-AST/Ruff GREEN `818f65`. This review independently checked text preservation and exact allowed changes; it did not execute static tools or read a saved terminal transcript. Next evidence remains the authorized native singleton, then the precise seven-case set (target, two accepted views child-decision cases and four selected accepted custody controls), with terminal exit, teardown/release proof and final source pins. No full legacy action-history module or broader readiness claim follows.

## Pins

```text
78f78279b7d29ee07efa16c39831a901b5743200d5fefa0fde53107f59963515  tests/integration/actions/test_owner_approval_action_history.py
90a48efb957e95309594196fae67f8dfa59209db48ae50c0ab83f4c3a0234f41  /private/tmp/tuntun-action-history.VKgcC4/before.py
7890a4d041f722068d413739753b677156adaf5d8a7b36e78ab0f72e22515db7  .superpowers/sdd/approval-action-history-memory-acceptance-proposal.md
98a9129b2ff03d2f37aaefeb85501b37d9d8de60df32d3d4a08cbc381271318e  .superpowers/sdd/approval-action-history-memory-acceptance-proposal-review.md
```

Only shell/source/hash reads, read-only JavaScript text comparisons and this Markdown review. No source edit, Python/import/static/model/native/test/Git/network/installed execution.

## Final artifact-observed evidence audit

**Bounded applied/native evidence accepted.** Read all four saved JSON artifacts and independently rehashed every one of the **104** paths in `final104.after` with shell SHA-256. All 104 fresh hashes match the saved after map. Comparing those fresh hashes to its before map yields exactly one delta: action history `90a48efb…` → `78f78279…`; the other **103** paths are unchanged. This confirms only that explicit manifest, not every unlisted workspace file.

Static evidence preserves the genuine structural RED (`ce582c`, exit 1: legacy migrated-database target) and GREEN (`818f65`, exit 0), including exact proposal/public calls/six oracles/literal SQL/two rollback reads/approved imports/unchanged neighbors, Ruff success and formatter success. These results are now artifact-observed, superseding the earlier reported-only qualification.

Fresh-process target singleton: session `1355`, terminal `e9e1a7`, exit 0; **1 passed, 2 warnings in 2.51s**. Bounded selection: session `85296`, summary `3f1ebb` reports **7 passed, 2 warnings in 8.96s**; separate final terminal `bf7991` confirms exit 0. The summary alone was not treated as process termination. Both artifacts pin action-history source `78f78279…` and retain their exact commands/private scratch roots.

Verified each saved selector against current source parametrization:

| Exact selected node | Cases |
| --- | ---: |
| `tests/integration/actions/test_owner_approval_action_history.py::test_actual_local_memory_action_records_receipt_bound_acceptance` | 1 |
| `tests/integration/storage/test_owner_approval_views.py::test_actual_child_decision_uses_consumed_grant_and_is_immutable_after_closure` | 2 (`reject=False, True`) |
| `tests/integration/storage/test_production_owner_passkeys.py::test_subject_revocation_closes_webauthn_credentials_challenges_and_proofs` | 1 |
| `tests/integration/storage/test_owner_approval_evidence_producers.py::test_production_composition_shares_exact_signer_repository_and_factory` | 1 |
| `tests/integration/memory/test_direct_memory_approval_history.py::test_production_composition_shares_real_authentication_and_history_graph` | 1 |
| `tests/integration/identity/test_subject_revocation_handlers.py::test_task1_identity_services_container_composes_without_provider_workers` | 1 |

Thus six selectors expand to **1 + 2 + 4 = 7 cases**. The seven-case run includes the earlier singleton; do not add them into eight distinct cases. Saved output contains no test/teardown failure. Both runs retain the same two visible warnings: LangChain's pending `allowed_objects` deprecation and pytest's already-imported lockout-support assertion-rewrite warning. This is not a warning-free claim or permission to modify plugin behavior.

The fresh target-first run and bounded controls supply the previously pending runtime/import/fixture gate for this exact slice. They do not execute or qualify the remaining legacy action-history module, all approval tests, home-PTT, installed state, network/provider/hardware activity or general readiness. No additional runtime was launched by this audit.

Artifact SHA-256 pins:

```text
d56eeb3f2919035c75da661190aa8f4c3d95096b7a07d7bd2df62e1c50c2eac6  .superpowers/sdd/action-history-memory-static.json
d8967387d8cf086dc21160f3f484b10a7488d726bed0e7535587f006ecc02e4d  .superpowers/sdd/action-history-memory-native1.json
015bbd820f820926128313dd6308dadb71c1be4dd3cc7baed61b00d27eec7f83  .superpowers/sdd/action-history-memory-native7.json
ebf6cf906b8b9d9703b5b6e3f172ffb9338a1d682326f17086feff08c4c2940e  .superpowers/sdd/action-history-memory-final104.json
```
