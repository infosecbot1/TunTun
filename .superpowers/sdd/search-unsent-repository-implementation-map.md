# Current-only owned route removal: repository implementation map

2026-09-23. This source-only map applies
`docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md` to
`SqlSearchStatusRepository` and the existing strict search-accounting helpers.
It describes only the actual live, owned, ordinary current-operation path. It is
not an implementation or release, and it does not complete historical/legacy,
consent, receipt/terminal, startup, API/UI, or full Phase 1 work.

## 1. Repository boundary and authority

Add the two repository operations required by the owned lifecycle, using the
final private preparation/permit names chosen by the bridge implementation:

```python
def capture_route_removal_in_uow(
    self,
    db: UnitOfWorkProtocol,
    *,
    preparation: _RouteRemovalToken,
) -> None: ...

def remove_route_source_in_uow(
    self,
    db: UnitOfWorkProtocol,
    *,
    ownership: SearchStatusMutationPermit,
) -> None: ...
```

The capture entry accepts only the opaque `_RouteRemovalToken` and worker UoW. It must
not accept a caller-supplied turn, admission, cursor, descriptor, or substitute
authority. The token's read scope authenticates the exact preparation and bound
real transaction, then conveys the actual admitted turn, admission facts, and
acknowledged cursor retained by the facet-scoped attempt. A preparation made by
another bridge/repository therefore fails before SQL access or mutation.

The capture entry returns only `None`. It validates and gives its worker facet one
closed immutable primitive capture, which the bridge retains before worker
return. The event loop seals with only the exact preparation token and obtains
`SearchStatusMutationPermit | None`: unsent and preserved targets receive the
corresponding immutable permit; a proved empty capture returns `None`. The writer
returns only `None`.

Before its first write, `remove_route_source_in_uow` asks the writer facet for
the sealed capture scope from `ownership`, reopens the entire target set and all
accounting proof in the same original transaction, constructs a local
`observed_capture`, and calls
`claim_route_removal(ownership, transaction, *, observed_capture=...)`. The facet
deep-compares it to the retained capture and checks exact owner, original,
transaction, and permit identity under its lock. Claim precedes call,
reservation, marker, canonical, index, current, and outbox writes. No SQL/native
property access occurs under the bridge lock.

## 2. Exact current persisted facts

Preserve the existing strict readers and validators in
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`:

- `_coverage` proves the unique complete schema/coverage marker.
- `_household`, `_index`, `_same_copy`, and `_validate_index_owner` prove the
  household pointer, current/index mirror, discriminator, and owner uniqueness.
- `_route`, `_match_route`, `_accounting`, `_state`, and `_prove` establish the
  canonical source, finance, receipt, session, and phase relationships.
- `select_in_uow` remains a reader; it must not be used to infer a latest
  revision or removal authority.

The capture must retain exact values from these stores:

- `runtime_settings`: `key`, the exact stored `value_json` UTF-8 bytes
  (`stored_raw.encode("utf-8")` from the returned text),
  `version`, and `updated_at`.
- `search_status_route_index`, exactly 12 fields in schema order:
  `route_authorization_id`, `household_id`, `turn_id`, `reservation_id`,
  `issued_at`, `receipt_id`, `ordering_kind`, `operation_id`,
  `admission_sequence`, `revision`, `phase`, `validation_entered`.
- `search_status_household`, exactly four fields: `household_id`,
  `last_sequence`, `current_operation_id`, `current_sequence`.
- `search_status_current`, exactly 15 fields in schema order:
  `household_id`, `operation_id`, `admission_sequence`, `turn_id`,
  `context_session_id`, `revision`, `phase`, `validation_entered`,
  `cleanup_complete`, `admitted_at`, `transitioned_at`, `reservation_id`,
  `route_authorization_id`, `receipt_id`, `decision_audit_receipt_id`.

Extend the private removal row/type to retain `cleanup_complete` and the
`ordering_kind` discriminator if the current `_StatusRow` drops them. Do not
weaken or duplicate the existing status-row validation.

Keep the existing finance predicates unchanged. The budget tuple has the exact
13 selected values: `request_id`, `attempt_id`, `provider`, `model`, `category`,
`pricing_version`, `outcome`, `state`, `gateway_ordering_version`,
`transport_phase`, `charged_micros_sgd`, `settled_at`, `reconciled_at`. Provider
call capture retains the existing exact 19-field row. Receipt proof must retain
every field and identifier used by the strict signature/binding check, including
the receipt ID, and preserved proof must retain any verified cost-ledger and
provider-call IDs.

Consumed-marker capture is exactly six fields, not the current helper's smaller
projection: `id`, `operation`, `scope`, `idempotency_key`, `state`, `expires_at`.
Read it with a deterministic exact query and preserve cardinality 0 or 1 as
required by the strict unsent proof.

## 3. Closed primitive capture

Use one pure private collector from both capture and writer revalidation. Its
logical output is a bounded nested tuple containing only `str`, `bytes`, `int`,
`bool`, `None`, and tuples:

```text
(
  disposition,                    # empty | unsent | preserved
  admission_scope,
  acknowledged_cursor_or_none,
  canonical_inventory,
  index_inventory,
  target_or_none,
)

admission_scope := (
  household_id_bytes,
  operation_id_bytes,
  admission_sequence,
  turn_id_bytes,
  admitted_context_session_id_bytes,
  admitted_at_text,
)

target := (
  canonical_key,
  stored_value_json_utf8_bytes,
  source_version,
  source_updated_at_text,
  index_tuple_12,
  household_tuple_4,
  current_tuple_15,
  budget_tuple_13,
  marker_tuples_6,
  provider_call_tuples_19,
  receipt_proof_tuple_or_none,
  classification,
  proof_provider_call_id_bytes_or_none,
  proof_cost_ledger_id_bytes_or_none,
  already_released,
)
```

`acknowledged_cursor_or_none` retains its exact key, revision, phase,
validation/cleanup state, and all source IDs. `canonical_inventory` and
`index_inventory` retain the complete bounded scan for the exact admitted turn,
not only the chosen target. UUIDs become 16-byte values. Times remain validated
exact storage strings. Retain no row mappings, models, closures, UoWs, mutable
containers, or new serialized bytes envelope.

The empty form is the same complete tuple with `disposition='empty'` and
`target_or_none=None`. It still retains the exact admission scope, exact
acknowledged current cursor (if one exists), and complete canonical/index
inventories. Never collapse it to `('empty', turn_id, None)`, because that loses
the admission, current, session, and source fence required for exact proof.

Validate every leaf, tuple length, cardinality, enum, UUID-byte length, integer,
and string bound outside the bridge lock. Repeated capture and repeated claim
reject even when values compare equal.

## 4. Exhaustive current-only target proof

The collector must use the facet-derived admission scope and perform these
checks in order:

1. Require complete coverage and the exact admitted operation/turn/session.
2. Exhaustively enumerate canonical `search.route.authorization.*` settings and
   route-index rows for that admitted turn. Parse canonical JSON only to validate
   and relate the route; separately retain the exact raw UTF-8 bytes read from
   SQLite.
3. Reject malformed, missing, extra, other-operation, legacy, and retained
   non-current targets. This ordinary specialization permits zero or one exact
   current target only. `ordering_kind` must be `admission_sequence`.
4. For the one-target case, require household/current/index identity and exact
   captured operation key, admission sequence, turn, admitted session, revision,
   phase, validation, cleanup, timestamps, reservation, route, and null/current
   receipt/audit relations. SQL's newest revision never replaces the cursor's
   captured revision.
5. Reopen canonical route, budget, marker, provider call, and optional receipt
   through the existing strict proof chain before classifying the target.

For an authentic preserved answered/rejected current, the terminal current row
has `context_session_id IS NULL`; the retained canonical route still binds the
original admitted session. Prove both facts in their proper stores and do not
reject preservation by comparing the terminal current's required null session
to the original admission UUID.

The canonical route contract has no revision. Parsed-model equivalence is not a
write fence: the capture retains the stored raw text as UTF-8 bytes and writer
revalidation requires those exact bytes, `version=1`, and exact `updated_at`.

Legacy (`ordering_kind='legacy_issue_time'`), historical, retained non-current,
multiple, and mixed targets are hard rejections in actual-live owned cleanup.
They remain required future workflows and must not receive a writer branch,
candidate, fixture migration, or fallback in this task.

For a checked-empty result:

- With an acknowledged cursor, require that exact current/admission context,
  prove it expects no route or receipt, and prove no canonical/index target for
  that same admitted scope.
- Without an acknowledged cursor, prove absence for the facet's admitted
  operation and turn. Do not borrow an unrelated preceding/current completed row
  as a starting revision or cursor.
- A cursor/current that expects a route, a missing canonical/index counterpart,
  an extra target, or incomplete coverage is corruption, never empty.

Checked empty makes no finance, source, status, marker, or outbox write. It is
sealed without a permit and the original deliberately rolls back.

## 5. Unsent and preserved classification

Reuse the shared strict proof rather than reproducing a weaker classifier:

- Unconsumed unsent is exact reserved/not-claimed with no consumed marker and no
  provider call.
- Consumed unsent is exact reserved/claim-begun with exactly one authentic
  six-field consumed marker and exactly one matching 19-field
  started/claim-begun provider call with no usage material.
- Already-released replay is exact released/finished with both
  `charged_micros_sgd` and `settled_at` NULL/`None`, non-null reconciliation, and
  either no call/marker or the exact consumed marker plus matching
  cancelled/finished call.

Any inconsistency remains an integrity error. A phase name does not turn a
validating/sent route into unsent, and `search_route_budget_not_proven_unsent`
is not positive preservation proof.

The preserved branch exists only after the full repository accounting, receipt,
call, cost, session, current/index, and canonical proof establishes authentic
sent/settled state. Its retained target includes all strict proof facts and IDs,
including receipt, provider-call, and cost-ledger IDs. It makes no source, index,
current, call, reservation, marker, or finance change.

Preservation records a distinct preservation-completion candidate used only to
acknowledge this original after commit/full release. The acknowledged cursor is
left byte-for-byte unchanged; it is not rebuilt or refreshed from SQL source
IDs. After claim and candidate recording, the new ownership effect getter returns
the checked `(subject, revoked_route_ids)` effect with an empty revoked-ID tuple.
Only that checked effect feeds the genuine reconciliation outbox.

## 6. Exact atomic unsent writer

After successful deep-equality claim, execute in one original transaction:

1. For consumed proof, close only the captured begun provider call with the
   existing exact rowcount-one CAS. For unconsumed proof, skip call closure.
2. Release only the captured reservation with the existing exact rowcount-one
   CAS. Already-released proof follows the strict replay branch without a broad
   update.
3. When the retained proof contains a consumed marker, delete it by all six
   captured predicates and require one affected row:

```sql
DELETE FROM idempotency_receipts
WHERE id=?
  AND operation=?
  AND scope=?
  AND idempotency_key=?
  AND state=?
  AND expires_at=?
```

4. Delete the exact 12-field current index and require one affected row:

```sql
DELETE FROM search_status_route_index
WHERE route_authorization_id=?
  AND household_id=?
  AND turn_id=?
  AND reservation_id=?
  AND issued_at=?
  AND receipt_id IS NULL
  AND ordering_kind='admission_sequence'
  AND operation_id=?
  AND admission_sequence=?
  AND revision=?
  AND phase=?
  AND validation_entered=?
```

5. Delete the canonical setting by its captured raw bytes, version, and time;
   bind the retained `stored_raw.encode("utf-8")` bytes directly:

```sql
DELETE FROM runtime_settings
WHERE key=?
  AND CAST(value_json AS BLOB)=?
  AND version=?
  AND updated_at=?
```

The captured version is already proved equal to `1`. Do not call
`canonical_bytes(parsed_route)` to form this delete predicate; reserialization
cannot prove the exact stored bytes observed during capture.

6. Apply one surviving-current CAS and require one affected row:

```sql
UPDATE search_status_current
SET route_authorization_id=NULL,
    phase='closing',
    revision=revision+1,
    transitioned_at=?
WHERE household_id=?
  AND operation_id=?
  AND admission_sequence=?
  AND turn_id=?
  AND context_session_id=?
  AND revision=?
  AND phase=?
  AND validation_entered=?
  AND cleanup_complete=0
  AND admitted_at=?
  AND transitioned_at=?
  AND reservation_id=?
  AND route_authorization_id=?
  AND receipt_id IS NULL
  AND decision_audit_receipt_id IS NULL
```

The predicates include the exact captured `context_session_id`, `admitted_at`,
and prior `transitioned_at`; none may be merely checked in an earlier SELECT.
Do not update `search_status_household`. Preserve reservation, validation,
admission/session, pointer/watermark, and pending cleanup. Do not invoke strict
mirror proof in the temporary state between index deletion and current CAS.

7. Reopen the surviving household/current, released accounting, and absence of
   the canonical/index target. Require the same key, revision `r+1`, phase
   `closing`, unchanged validation/reservation/admission/session, null
   route/receipt/audit, cleanup still false, and unchanged household watermark.
8. Record the immutable surviving-cursor candidate before worker return.
9. Invoke the ownership effect getter only after successful claim and candidate
   recording. It returns the checked `(subject, revoked_route_ids)` effect, with
   the actual removed route ID as the sole revoked ID for this current target.
10. Enqueue the genuine reconciliation outbox from that checked effect.

The current unsent candidate is exact: same operation key; `revision=r+1`;
`phase='closing'`; unchanged validation; `cleanup_complete=False`; reservation
ID retained; route, receipt, audit, and cost-ledger IDs absent. Its provider-call
ID is the authentic proof-derived call ID for consumed/released-consumed proof,
even if the pre-consume acknowledged cursor had none; otherwise it is absent.
Its effect is `cursor`, its terminal source/cause fields are absent, and
`removed_source_fence` is `None`. The immutable lifecycle permit—not the generic
candidate—retains the exact removed-source fence. Do not change or weaken the
generic candidate validator to accommodate route removal.

Every predicate failure, rowcount mismatch, proof drift, or outbox failure rolls
back call, reservation, marker, canonical source, index, current, outbox, and
candidate together.

## 7. Whole-set read-only guard for old destructive callers

The old generic
`release_and_delete_proven_unsent_search_routes_in_transaction` path must not
silently delete an indexed/current-linked route. Before its first financial,
marker, canonical, privacy, or outbox mutation, it must perform a complete
read-only preflight of the entire selected target set:

- Parse and strictly prove every selected canonical route and finance record.
- Enumerate the corresponding complete index/current relationships.
- Reject the whole call if any removable target is current/index-linked, if any
  source/index counterpart is missing, or if coverage is incomplete.

This task claims only that the preflight rejects unsafe targets before mutation.
It does not establish a positive unowned deletion path. Under complete current
coverage, indexed legacy/historical evidence may therefore fail closed until a
separately authenticated historical owner and policy are implemented. Do not add
a bypass or treat a missing index/coverage defect as permission merely to retain
old helper-test success.

This guard is an interim bypass rejection, not live ownership and not completion
of legacy/historical removal. It must not mint fake outer lifecycle authority,
make a turn ID authoritative, or change consent/privacy policy.

Concrete integration guard points:

- `SearchRouteTurnLifecycle.close_owned_turn` is the only actual-live ordinary
  path and uses capture/seal/claimed repository removal.
- The unowned `_direct`/generic close remains separate and is subject to the
  whole-set read-only preflight; it does not acquire current write authority.
- `SqlSearchRouteAuthorizations.invalidate_subject_purpose_in_uow` remains an
  unowned caller. It gets the same full-set preflight and rejects before any
  mutation when a selected target is current/index-linked.
- `PrivacyRouteReceiptRepository.revoke_turn` does not receive fabricated owner
  authority or changed consent policy. If its transaction made earlier writes,
  a later helper rejection must roll back those writes with the transaction.
- Profile destruction retains its distinct evidence-destruction policy and is
  not redirected through ordinary owned removal.

Add a mixed-set regression proving the preflight detects a later indexed/current
target before any earlier target's call, budget, marker, canonical, privacy, or
outbox row is changed.

## 8. Genuine fixtures and tests to reuse

Reuse the existing real infrastructure rather than manufacture positive SQL:

- `tests/fixtures/search_status_owned.py::_owner` provides the genuine status
  owner and bridge/facet plumbing.
- `tests/integration/search/test_search_route_persistence.py::_real_route`
  provides the signed route, reservation, adapter, and real lifecycle source.
- In that persistence file, migrate both consumed/unconsumed variants of
  `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity`
  to the owned current path. Preserve all finance/marker/outbox assertions and
  add exact `r3 -> r4`, unchanged admission/session/validation/reservation and
  household watermark, source/index absence, strict reopened selection, and
  cause-neutral pending-cleanup assertions.
- Reuse
  `test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release`
  for the authentic preserved sent case. Assert source/index/current/finance
  unchanged, empty revoked IDs, unchanged acknowledged cursor, and the distinct
  preservation completion.
- `tests/integration/search/test_search_status_bridge_transactions.py` supplies
  real original ownership, claim one-shot, cancellation, known/unknown outcome,
  missing candidate, cause-generation, and clean/drain ordering cases. Extend it
  for opaque capture, exact deep comparison, empty-with-context, and current
  unsent/preserved candidates.
- `tests/integration/search/test_search_revocation.py` contains strict genuine
  finance faults: unconsumed release, consumed marker/call proof, already-released
  replay, claim anomalies, and call/budget/delete rollback. Route them through a
  real owned current target without weakening their proof.
- Reuse migration/status fixtures only for malformed/missing/extra source,
  discriminator, mirror, session, revision, timestamp, and coverage negatives.
  Do not add a legacy producer, legacy removal candidate, legacy writer test, or
  fixture migration in this current-only task.

Fault injection should cover call close, reservation release, six-field marker
delete, raw-byte canonical delete, 12-field index delete, 15-field current CAS,
outbox, and result-loss/cancellation. Each failure asserts complete rollback.
Add wrong owner/bridge/token/original, duplicate capture/claim, stale cursor,
changed raw bytes with parse-equivalent JSON, changed version/time, changed
context/admission/transition time, extra/missing target, legacy/historical
target, and target-disappearance rejection.

## 9. Implementation order and self-review

1. Add RED capture tests proving opaque facet-derived scope and complete empty,
   unsent, and preserved primitive capture; make legacy/historical cases reject.
2. Add RED current writer tests for exact claim-before-write, raw-byte fencing,
   finance/marker/index/current CAS, rollback, and candidate construction.
3. Align the bridge capture/claim/permit/candidate methods; keep SQL and native
   access outside its lock.
4. Implement the current-only collector and writer with unchanged strict finance
   kernels, then add preserved and checked-empty behavior.
5. Add the whole-set read-only preflight at every remaining unowned destructive
   helper caller and prove mixed sets cannot partially mutate.
6. Run repository/route/bridge native gates only when the runtime owner releases
   them. This map itself performs no Python, tests, statics, Git, or network work.

Final checks for implementation review:

- Capture accepts opaque preparation only and derives admission/cursor from its
  facet; writer claims an exact re-opened deep-equal capture before writes.
- Index/current capture schemas are exactly 12/15 fields; marker proof/delete is
  exactly six fields.
- Empty retains exact admission/current context and receives no permit.
- Canonical deletion compares `CAST(value_json AS BLOB)` with retained raw bytes,
  plus version/time; it never uses reserialized JSON as its fence.
- Current CAS includes exact session, admission time, and prior transition time.
- Preserved completion leaves the acknowledged cursor unchanged and retains all
  strict receipt/call/cost proof.
- Current unsent candidate has `removed_source_fence=None`; only its permit holds
  the fence, and the generic candidate validator is unchanged.
- Legacy/historical targets reject; there is no legacy writer, candidate, or
  positive fixture migration here.
- Old callers get whole-set read-only rejection, not invented authorization or a
  consent-policy change.
- No claim is made for terminal completion, authentic historical/consent flows,
  or full Phase 1 release.
