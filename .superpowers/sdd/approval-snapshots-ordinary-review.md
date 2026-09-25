# Independent ordinary snapshot SPEC and QUALITY review

**SPEC: ACCEPT. QUALITY: ACCEPT.** No blocking source finding was identified in the complete five-definition/nine-case proposal. This accepts the proposed source shape for application and bounded verification; it does not claim application, import, static, collection, SQLCipher, native or runtime success.

Reviewed complete proposal `approval-snapshots-ordinary-proposal.md`, SHA-256 `1863bcf9789467cea6fc24b64be7cd34c5494ea43da7ef71792700a9a5eda829`, against current snapshot source and exact ordinary beforeimage, both SHA-256 `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493`. I read all five complete original definitions, the already applied accepted snapshot wrappers, actual accepted action-memory composition and attachment helpers, canonical worker/SQL wrappers, custody ownership, and the public action/memory and snapshot authentication paths.

## Exact inventory, matrices and oracles

The proposal replaces exactly these five definitions:

1. `test_stage_one_does_not_filter_supported_action_kinds`
2. `test_elapsed_request_and_inactive_actor_are_not_silently_dropped`
3. `test_reachable_evidence_corruption_denies_whole_snapshot`
4. `test_noncanonical_source_uuid_is_not_coerced`
5. `test_source_timestamp_storage_cannot_hide_invalid_calendar_time`

The original matrix values and order are preserved exactly: `budget`, `provider`, `identity_enrollment`; and `missing`, `legacy`, `cross_link`. Adding one indirect `guest_identity_services_only_inputs` value changes only fixture ownership, not cardinality. The total remains **3 + 1 + 3 + 1 + 1 = 9 cases** under the unchanged module async mark.

Independent source/proposal extraction confirms the same four explicit assert statements, the same three `pytest.raises(ValueError)` scopes, the same eight relevant full-reader calls, the same ordered SQL fragments, and one occurrence each of the exact malformed UUID and datetime literals. The kind case keeps its exact staged request-ID and singleton verified-request assertions. The elapsed case keeps its exact expired-status and singleton verified-request assertions. Each denial case still requires the real full reader itself to raise `ValueError`; no precheck, alternate exception, narrowed parser or substitute oracle is introduced.

The `identity_enrollment` parameter retains the original helper behavior: `_action` maps it to the same pending `identity.enrollment.cancel` draft. The proposal does not execute enrollment or cancellation authority and does not reinterpret this matrix value.

## Positive controls, staging and authentication

Every original coherent full-read positive control remains before the corresponding mutation. Each proposed control uses `_accepted_snapshot_read`, which performs real source loading, authenticated support selection, support loading, combined snapshot reconstruction and final verification. Therefore the later denial cannot be satisfied by setup, staging, signature, selection or baseline-coherence failure.

The kind case still stages one real action of each selected kind. Elapsed, UUID and timestamp cases each stage one real default action. Corruption stages the first action before the second action, then verifies the coherent two-request snapshot before mutation. All action staging uses the already reviewed accepted local source receipt attachment and public action stage; the proposal adds no fake evidence, direct proposal insert or alternative provenance path.

The accepted production helper still composes accounting, full identity with `action_authorities_installed=True`, and full action-memory on the sole guest-phase factory, followed by its existing generation-seven seed. The proposal neither edits nor duplicates that helper, seed, clock, scope authority, facade registrations or service identities.

## Exact SQL mutations and transaction semantics

The four original synchronous `engine.begin()` regions become four local `mutate(connection)` callbacks passed to `_canonical_sql(production.factory, mutate, commit=True)`. Their bodies preserve original statement order, SQL text, values and branches:

- Elapsed: update the original subject to `active=0`, then update the original action to `status='expired'`.
- Legacy: update only the first action's `approval_evidence_format` to `0`.
- Missing: delete only the first action's request-evidence row.
- Cross-link: perform that same delete, then insert under the first request ID by selecting the second request's version, payload, key ID and MAC in the same original order.
- UUID: write exact uppercase `AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA` to the staged action's `turn_id`.
- Timestamp: write exact impossible month `1900-99-01T00:00:00.000000Z` to the staged action's `created_at` while retaining the original lexical CHECK premise.

Each callback returns only `None`; no Row, Result, connection or original escapes. `_canonical_sql(..., commit=True)` runs the callback through an owned original, commits, exits, proves committed outcome and terminal release, and only then returns. This is transactionally equivalent to each original successful `engine.begin()` block while strengthening explicit ownership evidence. Mutation execution and commit remain outside each expected-`ValueError` block, so a SQL or commit failure cannot masquerade as the intended reader denial.

The final elapsed read retains `action.expires_at + timedelta(seconds=1)` and does not change or rewind the case clock. Each rejecting read starts only after the committed mutation has released. `_accepted_snapshot_read` retains its unconditional rollback on success and verification failure; a cleanup/ownership failure is not accepted as the expected `ValueError`.

## Worker ownership and scope

Each case has exactly one tracked canonical exercise. Accepted composition, real stage operations, positive reader, `_canonical_sql` mutation, and final reader all execute on that current worker and the same registered factory. `_canonical_sql` opens an owned original on the current task; it does not create a nested canonical worker. Explicit `require_owner_observation` runs only after canonical worker settlement and checks retained originals, native/path registrations and SQLAlchemy connections.

The proposal requires no import, plugin or helper change. Both already accepted opening definitions and the remaining 14 deferred definitions stay untouched; shared legacy fixtures/helpers remain available to their existing consumers. No engine, factory, authority, owner, lease, finalizer, task/cancellation path, manual close, second seed, FK window, grant/provider/enrollment support or production-policy change is introduced.

## Evidence boundary

Reviewer activity was limited to shell source/Markdown reads, JavaScript text inventories and SHA-256 checks plus this Markdown report. No Python command, import, static checker, collection, native/runtime test, Git command or source edit was performed. ROOT must still apply the exact proposal and obtain authorized structural/static and genuine nine-case native evidence before claiming implementation or runtime acceptance.

## Applied-source addendum

**Applied SPEC: ACCEPT. Applied QUALITY: ACCEPT.** No blocking applied-source finding was identified. The actual snapshot module is SHA-256 `e590568ebc3b1728655e0bde7af8fc6cb9ac68cd8d5e71cc4092774edc54433d`, 49,724 bytes. The complete ordinary beforeimage `/private/tmp/tuntun-direct-composition.SPfLAR/ordinary-before.txt` freshly matches the reviewed pre-application source SHA-256 `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493`, 47,267 bytes.

I read the full ordinary beforeimage-to-actual diff and independently reconstructed the entire actual file by replacing exactly the proposal's five complete definition blocks in the beforeimage. With the existing module separator retained after the final replacement, that reconstruction equals the actual file byte-for-byte at all 49,724 bytes. There is no import, plugin, helper, neighboring-definition or formatter delta.

The applied definitions retain the exact two original matrices and nine-case cardinality, the four original assertions, three reader-only `ValueError` scopes, all coherent pre-mutation positive reads, exact stage order, exact elapsed observation time, and exact malformed UUID/time values. Across the five definitions, mutation-callback counts are exactly `0/1/1/1/1` and SQL-expression counts are exactly `0/2/3/1/1`, with original condition branches, SQL statement order and parameter values preserved. Each `_canonical_sql(..., commit=True)` remains outside the denial scope and completes before the final reader.

The actual source therefore carries forward the complete accepted semantics above: each case has one canonical worker; composition, public staging, positive read, owned committed mutation and final read use the same factory/current worker; observation follows settlement; and no native value or ownership capability escapes. No second factory, engine, authority, seed, lease, finalizer, cleanup path or production change was introduced.

ROOT separately reported AST `52b513`, Ruff `0e1ead` and format `92ba32`; this source-only reviewer did not execute or substitute for those checks. The exact 14-case native selection was running and is not inferred by this applied-source addendum.
