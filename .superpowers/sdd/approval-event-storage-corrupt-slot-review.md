# Corrupt event-slot batch: independent source review

## Verdict

**ACCEPT.** The proposal is an exact and appropriately bounded migration of the one existing corrupt-slot definition / 36 existing parameterized cases onto the accepted production graph and custody boundary. I found no SPEC or QUALITY issue. Application, static verification, and native execution remain ROOT responsibilities; this review makes no runtime claim.

## Reviewed pins

- Proposal: `.superpowers/sdd/approval-event-storage-corrupt-slot-design.md` — `fa94a05de6f897487cbb4fe5301ac58f23bd586d20357f5b01fa2c0b5d37764e`
- Frozen accepted-helper/current-source baseline: `/private/tmp/tuntun-event-storage-opening.4EtHjf/validation-before.py` — `d2a20f544575cba011159a508661182fd05164bc164cc9ecfbed37f5113cdfbc`
- Exact original source oracle: `/private/tmp/tuntun-event-storage-opening.4EtHjf/before.py` — `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`
- Custody implementation: `tests/fixtures/owner_lockout_custody.py` — `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`

The later working source may contain a concurrent migration of other definitions; the frozen `d2a20f...` image is the correct baseline for this proposal review.

## Exact case and oracle inventory

The original matrix is unchanged: two namespaces (`action`, `memory`) x two slots (`decision`, `closure`) x nine damage modes (`mac`, `key`, `purpose`, `noncanonical`, `outer_kind`, `inner_owner`, `inner_key`, `request_commitment`, `time`) = 36 cases. The added accepted fixture axis contains one indirect case and therefore does not multiply that count.

The complete payload and corruption logic is preserved:

- genuine decision and closure are constructed before choosing the damaged slot;
- owner and request-key UUID substitutions remain in their original branches;
- the action-decision `decision_action_id` follows the altered inner request ID exactly as before;
- the invalid request commitment remains `"A" * 43 + "="`;
- the invalid timestamp remains one microsecond before request creation and updates the same slot-specific fields;
- signing occurs before selecting the outer record kind;
- opposite outer-kind selection and its `outer_kind` exception are unchanged;
- `_damaged` remains unchanged, retaining the invalid MAC, unknown key, opposite-purpose genuine commitment, and noncanonical indented JSON cases;
- `_insert_raw` remains unchanged, retaining the exact six columns and request ID, version, kind, payload, key ID, MAC value order.

The original test oracle inventory remains exactly two `assert` statements and one syntactic `pytest.raises(INVALID)` scope. That raises scope still executes twice, in original decision-then-closure order, for every matrix case. It encloses only the direct repository operation; raw insertion, initial row capture, exact readback after each rejection, explicit rollback, and final empty-store check remain outside it. Both rejected candidates must leave the raw corrupt bytes unchanged, and the independent post-rollback read must remain empty.

## Transaction and custody semantics

Using `owner_original(production.factory)` for the corruption transaction preserves the original transaction shape while adding the accepted custody proof. Raw insertion, the initial detached row capture, both repository attempts, and both exact readbacks remain in one genuine original UoW. The proposal correctly does not call `_accepted_event_put`, which would allocate another UoW and destroy this oracle.

Each repository exception is caught by the unchanged narrow raises scope before the owned context exits. Consequently the same transaction stays active for the immediate `_rows` comparison, exactly as in the original. The `finally` then performs the original explicit rollback; only after that does `owner_original` complete real exit, native close, ownership release, and custody proof. The separate `_accepted_event_stored` call uses its own rolled-back read transaction to prove that no event survived. There is no synthetic rejection, commit, retry, transaction split, or merged observation.

The native raw-insert callback and repository callbacks return no domain/native handle, while `_rows` returns detached tuples. Decision, closure, signed evidence, and accepted production models stay within the canonical exercise. One canonical await and one final custody observation surround each case.

## Scope conclusion

The proposal replaces only the named definition and reuses `_accepted_event_stage`, `_accepted_event_stored`, `_damaged`, `_insert_raw`, `owner_original`, and existing custody imports unchanged. It adds no helper, import, shared export, owner, factory, registry, authority, timeout, lifecycle capability, production behavior, or SQL change. Neighboring definitions are explicitly outside the change.

Review method was source text, SHA-256 reads, and JavaScript-assisted counting only. I did not run Python, import modules, run static checks or native tests, use Git, or edit implementation source.

## Applied-source review

**ACCEPT.** I compared the complete applied source at `68af05889211754af8e736055565537a248b0c4f5988be1107a181c68d8ebf5c` against the exact pre-application image `/private/tmp/tuntun-event-storage-opening.4EtHjf/corrupt-slot-before.py` at `38ff34743592f3cd6f7d5b4a1b167a6d9c3867b7fc42d03ad136a802ed1a635d` and the accepted proposal at `fa94a05de6f897487cbb4fe5301ac58f23bd586d20357f5b01fa2c0b5d37764e`.

The ordinary diff is confined to `test_corrupt_present_slot_blocks_other_slot_and_same_slot_retry`. Everything before that definition and everything from `test_async_storage_uses_one_real_run_sync_and_returns_none` onward is byte-for-byte identical to the pinned before-image, preserving all earlier accepted event cases and every neighboring helper/definition. The applied replacement is proposal-exact after whitespace normalization, with the exact 36-case matrix, two assertions, one syntactic raises scope, one accepted fixture axis, one canonical await, and one final custody observation. No import, helper, SQL, production, or lifecycle delta is present.

This applied verdict is source-only. I did not run Python, imports, static checks, native tests, or Git, and I make no execution claim.

## Final saved-evidence audit

**ACCEPT.** I independently audited the saved artifacts without rerunning any check:

- `.superpowers/sdd/approval-event-storage-corrupt-slot-final95.json` — `cb083cd0d65154763c2e402caf13dc85f6c340baf6c5ae09097020ce82a992e7`
- `.superpowers/sdd/approval-event-storage-corrupt-slot-static.json` — `b2b40b60e498d5d17ced73c0ee91be1ac6e890ac111e50ffc84558a4c6e39c32`
- `.superpowers/sdd/approval-event-storage-final99.json` — `4b27ecc26cab3ab81077746acde685950b7de5b629691f5f7cd6db065f006745`

The native command contains 16 unique named selectors: 13 event-storage definitions expanding to 92 cases plus three composition controls, for 95 executed cases. Terminal chunk `509b8a`, session `23520`, exited `0` with `95 passed, 2 warnings in 68.66s (0:01:08)`. The warnings are the same known LangChain pending-deprecation and already-imported pytest-plugin rewrite warnings; the terminal record contains no test or teardown failure. Opening16, boundary38, and validation59 are correctly recorded as contained subsets rather than additive totals.

The native artifact's source pin, the saved static artifact's final source hash, and the current event-storage source all exactly equal `68af05889211754af8e736055565537a248b0c4f5988be1107a181c68d8ebf5c`. Static chunk `1250fd` exited `0`, recording one exact normalized original body/matrices, two asserts, one raises scope, one explicit original, 25 other tests and 40 existing helpers/tests unchanged, unchanged imports/helpers, passing checks, and already-formatted source.

The fresh final manifest contains 99 before entries and the same 99 after entries. I recomputed every current source hash named by its `after` map: all 99 match exactly. Its sole before/after delta is `tests/integration/storage/test_owner_approval_event_storage.py`, from original `6a464e96...` to final `68af0588...`; the other 98 entries are unchanged, matching both `delta` and `unchanged` metadata.

This is a saved-result and source-hash audit only. I did not rerun Python, static checks, native tests, or Git operations.
