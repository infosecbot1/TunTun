# Event-storage ordinary read/mutation proposal review

- **SPEC: PASS**
- **QUALITY: PASS**

No blocking or advisory findings. This accepts the six supplied code fences as an exact source proposal for ROOT's application and verification gate; it is not an applied-source or runtime verdict.

## Pins

- Proposal: `38f622ea1beb5f91b72777c5e30017eddbac61a55b0fda1aac2a41d3c0b68797`
- Current event module: `ea07b15c4bff15ea884be101a485a4ae2be5083cf6aaae2c68b4386cf0b5207a`
- Frozen original `/private/tmp/tuntun-event-storage-opening.4EtHjf/before.py`: `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`
- Remaining design: `fa9923a3511dbc8cd73279ac1d74beefdc1e4a60710ad34611b2939e6df6368c`
- Accepted production provider: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`
- Custody / canonical support: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` / `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`

The five current target bodies and the existing `_pair_source_scalars` / `_stored_pair_source_scalars` bodies are byte-for-byte identical to the frozen original. The unapplied state is therefore intentional and the comparison baseline is clean.

## Exact preservation

The original decorator values and order remain `4 + 4 + 14 + 1 + 16 = 39` cases. The added indirect `lockout_case` axis is a singleton and does not multiply the matrix. There are exactly five new lockout decorators, five canonical awaits, five terminal custody observations, and no proposed import change.

Per definition, the original/proposed source counts match exactly for assertions, `pytest.raises`, SQL calls, explicit rollback, `_rows` readbacks, `_pair_source_scalars` readbacks, and `uuid4()` construction: respectively `4/0/0/1/1/0/0`, `5/0/2/1/0/1/0`, `6/1/2/1/2/2/1`, `1/0/1/1/0/0/1`, and `7/1/4/1/2/2/1`.

The proposal preserves the authenticated async pair equality and the synchronous native callback's bool-only result; no request or decision model crosses `run_sync`. It also preserves legacy `None`, both narrowly scoped `INVALID` reads, the two event-tolerant controls, the source-change polarity, and executed-parent success.

All real mutations remain: request/event deletion, marker update, raw decision/closure insertion, payload corruption, commitment cross-linking, action/memory source drift, and executed status/receipt update. Formatting-only string splits produce the same SQL text and parameters. The inlined cross-link construction still performs one fresh `uuid4()`, seals the same replaced request, and installs its commitment into the same decision.

Every local mutation/read sequence remains inside one `owner_original(production.factory)` with unconditional `finally` rollback. Same-transaction event/source readbacks remain after the repository read or rejection. The original post-rollback oracles are all present: event bytes, authenticated request-envelope bytes, and source scalars where originally required, including the empty-event oracle for all 14 initial-request cases and committed-event bytes for all 16 fail-closed cases.

## New helper and scope

The only new local definition is `_accepted_stored_pair_source_scalars`. It retains the exact native callback `lambda tx: _pair_source_scalars(tx, key)`, whose existing implementation materializes `tuple(row)` in the callback; it then unconditionally rolls back, exits the owned context, proves rolled-back outcome plus exit/terminal release, and returns a detached `tuple(scalars)`. No row, cursor, transaction, connection, UoW, repository, or model escapes the native/owned boundary.

The six Python fences contain exactly that helper plus the five target definitions. Existing source-scalar helpers, accepted event helpers, constructors, repository factory, imports, and unrelated definitions remain outside the proposal. No new factory, authority, lifecycle primitive, observer, timeout, retry, cleanup rule, production seed, or other capability is introduced.

Review method: shell source reads/hashes and JavaScript-assisted text counting only, followed by this Markdown patch. No Python, import/static/native/test execution, Git operation, or source edit was performed.
