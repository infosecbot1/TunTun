# Live receipt repository completion implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans after ROOT releases the coherent plan. This artifact is source/plan only; no implementation or runtime is authorized by it.

**Goal:** Add receipt-preserving close and durable completion CAS, then admit an adjacent same-household operation only from the bridge's exact acknowledged live completed predecessor.

**Architecture:** Extend the existing claimed-original repository; reuse its pointer/current/index, subject, route, financial and canonical receipt proofs. Compare every retained receipt to the genuine producer's immutable fingerprint before mutation. Use the same transaction for both revision CAS writes or for deletion of only A's current summary, insertion of B's independent subject/current, and the exact pointer/watermark CAS.

**Tech Stack:** Existing Python, SQLAlchemy/SQLCipher, native asynchronous UoW worker callbacks, private Search Status bridge.

## Global constraints

- Base: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Planning ownership: only this Markdown file. Production target after release: `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`.
- No Python source/test edits, imports/runtime, tests/collection, lint/format, Git, uv/install/network/listeners, installed DB/auth/native/robot/VPN, deletion or cleanup during planning. ROOT performs all runtime and review.
- Preserve UNKNOWN73 as accepted historical evidence. Ordinary-close2 remains the supplied real RED; the three answer success contracts intentionally migrate under their separate plan.
- Receipt-only live capability: no audit/no_web/failure/interruption/restart/historical adoption, schema/signature/key/version policy, single-household assumption or unbounded household witness cache.
- No repository-created original, commit/rollback, loop task, lease, permit, subject, witness or retry. No SQL-derived authority and no UNKNOWN bypass.
- Existing native claim/candidate/commit/full-exit/ack controls remain authoritative. Same-token affirmative rollback retry retains the same bridge-pinned predecessor; SQL rereads cannot replace it.

## Evidence and interface checkpoint

Read the binding root design, current source map, live-proof assessment and applicable writing-plans/systematic-debugging skills. Read normative blueprint344–401,549–600,962–1051 against current source. The source cause is specific: current `start_in_uow`431–436 rejects every existing current row; `transition_in_uow` allows only four active body events; no completion writer exists. Existing `_prove` validates receipt/accounting bindings but cannot detect changed well-formed result commitments. The new bridge witness fills only that equality gap.

Witness planner confirmed these exact private interfaces (its own plan owns implementations):

- `_ReceiptWitness`: frozen slots with `issuer_id`, `process_epoch`, `owner_nonce`, `key`, `turn_id`, `context_session_id`, `binding_revision`, `sources`, `phase`, `fingerprint`.
- `_CompletedReceiptWitness`: frozen slots with `receipt: _ReceiptWitness`, `cursor: _Cursor`.
- `_WorkerFacet.receipt_witness(permit, transaction)`: requires the real existing claim; validates current live start/permit issuer/process/owner nonce/key/turn/original session, source/phase, exact cursor revision, terminal receipt, validation=true and cleanup=false.
- `_WorkerFacet.start_predecessor(permit, transaction)`: requires the genuine B claim; returns only the proof pinned in B's actual start, or None. Validates A issuer/process/household/source/terminal/completed cursor. A's old owner nonce is intentionally not B's nonce.
- `_receipt_fingerprint(canonical_receipt: bytes) -> bytes`: SHA-256 with domain `b"tuntun.search.receipt.live-equality.v1\x00"`; repository imports it, never duplicates the algorithm/domain.
- Neither witness is returned through `run_sync`; repository consumes it only inside the actual worker.

ROOT owns lexical handoff/workflow shells, actual finish/full-exit/ack, direct answer migration, ordinary-close retired assertion migration, native-fault/cause tests and new same-graph reuse selectors. This plan owns only repository code and the assertion/fault contract for those tests.

## Beforeimage inventory and exact anchors

```text
bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242  apps/core/src/tuntun_core/services/search/status_writes.py
c7014a60fa27ab58140985b9f58b7a85971c647176da07e61d7a04205606da05  apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py
4b094dec81fd0e78c5813c7bc034704e675572d364372331f8a32c3ccce7e169  .superpowers/sdd/search-receipt-completion-root-design-adjudication.md
bc00b2bef3e3cec6e7a089383e32232fc4ff3263b703fd654b2d9f8e87096e91  .superpowers/sdd/search-receipt-completion-current-source-map.md
0a5ec5196c07533dacf8a3e5d342d882df1a495d5e3e72941064c2e5d608da6f  .superpowers/sdd/search-receipt-completion-live-proof-assessment.md
d966af299a95e792038e564ffb7bd313eaa0fa7a7515c68fd021e42f31a12728  .superpowers/sdd/search-receipt-completion-repository-plan-brief.md
```

Exact newline-preserving range hashes in the repository file:

```text
f14e3b4c0ab6141d75a7ee37e5c302fe14ec67917432c4877addfd21ffb20e40  378–522 (start)
1cf9ea863a6a34074654258a9560a4117ee3895c079e355982494804801bcee8  808–965 (transition)
076590b000cff64de2b18ca289ba52c5cc775221d979cf75d4516df7c47f51ad  1697–1836 (_prove/_state)
```

Other anchors: imports3–73; constructor354–364; receipt bind967–1098; existing verification-only receipt1100–1144; `_write_one`1146–1148; `_record_active_candidate`1150–1178; `_same_copy`1485; `_household`1512–1560; `_validate_index_owner`1562–1597; `_receipt`1662–1695; canonical stored receipt metadata pattern1993–2020. Existing source methods and active transition body stay unchanged except the explicit close branch below.

## Task 1: Receipt-only close/completion writers

**File:** modify only the repository target above.

**Consumes:** genuine witness facet and fingerprint helper; actual native original/permit ownership. **Produces:** existing `transition_in_uow(..., event="close_requested", phase="answered" | "rejected", validation_entered=True, ownership=actual_cleanup_permit)` and new `mark_cleanup_complete_in_uow(uow, *, key, expected_revision, ownership) -> int`.

- [ ] ROOT first stages the real positive/fault cases from its test plan, preserving original receipt/accounting assertions. Expected pre-implementation RED: unsupported close and absent completion writer; never replace those failures with a fake cursor/candidate or suppress them.
- [ ] Revalidate/save the repository beforeimage. Add `import hmac` after future annotations; add `from tuntun_contracts.base import canonical_bytes` alongside contract imports. Add `_ReceiptWitness`, `_CompletedReceiptWitness`, `_receipt_fingerprint` to the existing `status_writes` import group.
- [ ] Insert these complete private methods immediately before `bind_receipt_in_uow` (current967). Their single clock sample comes from the caller; source reopens do not mint authority.

```python
    def _prove_live_receipt(
        self,
        uow: UnitOfWorkProtocol,
        row: _StatusRow,
        witness: _ReceiptWitness,
        now: datetime,
    ) -> SearchStatusEvidence:
        if (
            type(witness) is not _ReceiptWitness
            or row.key != witness.key
            or row.turn_id != witness.turn_id
            or row.phase != witness.phase
            or row.phase not in {"answered", "rejected"}
            or row.validation is not True
            or row.session_id is not None
            or row.receipt_id != witness.sources.receipt_id
            or type(witness.binding_revision) is not int
            or not 1 <= witness.binding_revision <= row.revision
            or type(witness.fingerprint) is not bytes
            or len(witness.fingerprint) != 32
        ):
            raise SearchStatusWriteConflict("live_receipt_mismatch")
        proof = self._prove(uow, row, now)
        sources = _SourceIds(
            reservation_id=proof.reservation_id,
            route_authorization_id=proof.route_authorization_id,
            receipt_id=proof.search_receipt_id,
            provider_call_id=proof.provider_call_id,
            cost_ledger_id=proof.cost_ledger_id,
            decision_audit_receipt_id=proof.decision_audit_receipt_id,
        )
        _require(sources == witness.sources, "source_binding")
        _require(row.route_id is not None and row.key is not None, "source_binding")
        assert row.route_id is not None and row.key is not None
        route = self._route(uow, row.route_id, now)
        _require(route.session_id == witness.context_session_id, "source_binding")
        subject = self._subject_bindings.require(
            uow, key=row.key, turn_id=row.turn_id, admitted_at=row.admitted_at, route=route
        )
        _require(subject.process_epoch == witness.process_epoch, "source_binding")
        raw_row = _read_one(
            uow,
            "SELECT value_json,version,updated_at FROM runtime_settings WHERE key=?",
            (f"{_RECEIPT_PREFIX}{row.turn_id}",),
        )
        _require(raw_row is not None, "source_missing")
        assert raw_row is not None
        raw, version, updated_at = raw_row
        _require(type(raw) is str and type(version) is int and version == 1, "source_binding")
        _require(_stored_time(updated_at, now) == proof.receipt_occurred_at, "source_binding")
        try:
            encoded = canonical_bytes(parse_persisted_search_receipt(raw))
        except (PermissionError, TypeError, ValueError, UnicodeError):
            raise SearchStatusSourceUnavailable("source_corrupt") from None
        _require(
            hmac.compare_digest(_receipt_fingerprint(encoded), witness.fingerprint),
            "source_binding",
        )
        return proof

    def _write_receipt_progress(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
        expected_phase: SearchOperationPhase | None,
        complete: bool,
    ) -> int:
        self._status.require_claim(ownership, uow)
        expected_event = "mark_cleanup_complete" if complete else "close_requested"
        expected_owner = "finish" if complete else "cleanup"
        if (
            type(ownership) is not SearchStatusMutationPermit
            or type(key) is not SearchOperationKey
            or type(expected_revision) is not int
            or not 0 <= expected_revision < _MAX_INT
            or ownership._key != key
            or ownership._expected_revision != expected_revision
            or ownership._event != expected_event
            or ownership._owner_kind != expected_owner
        ):
            raise SearchStatusWriteConflict("captured_cursor_mismatch")
        _uuid(key.household_id)
        _uuid(key.operation_id)
        _integer(key.admission_sequence, 1)
        witness = self._status.receipt_witness(ownership, uow)
        if (
            witness.issuer_id != ownership._issuer_id
            or witness.process_epoch != ownership._process_epoch
            or witness.owner_nonce != ownership._owner_nonce
            or witness.key != key
            or witness.turn_id != ownership._turn_id
            or witness.context_session_id != ownership._context_session_id
            or witness.sources != ownership._sources
            or (expected_phase is not None and expected_phase != witness.phase)
        ):
            raise SearchStatusWriteConflict("live_receipt_mismatch")
        now = self._now()
        self._coverage(uow)
        _, current = self._household(uow, key.household_id, now)
        if (
            current is None
            or current.key != key
            or current.revision != expected_revision
            or current.cleanup_complete is not False
        ):
            raise SearchStatusWriteConflict("current_cursor_mismatch")
        self._prove_live_receipt(uow, current, witness, now)
        assert current.route_id is not None and current.reservation_id is not None
        assert current.receipt_id is not None
        cleanup_assignment = ",cleanup_complete=1" if complete else ""
        self._write_one(
            uow,
            "UPDATE search_status_current SET revision=revision+1,transitioned_at=?"
            + cleanup_assignment
            + " WHERE household_id=? AND operation_id=? AND admission_sequence=? "
            "AND revision=? AND phase=? AND validation_entered=1 AND cleanup_complete=0 "
            "AND context_session_id IS NULL AND turn_id=? AND reservation_id=? "
            "AND route_authorization_id=? AND receipt_id=? AND decision_audit_receipt_id IS NULL",
            (
                utc_storage(now), key.household_id.bytes, key.operation_id.bytes,
                key.admission_sequence, expected_revision, current.phase, current.turn_id.bytes,
                current.reservation_id.bytes, current.route_id.bytes, current.receipt_id.bytes,
            ),
        )
        self._write_one(
            uow,
            "UPDATE search_status_route_index SET revision=revision+1 "
            "WHERE household_id=? AND operation_id=? AND admission_sequence=? AND revision=? "
            "AND ordering_kind='admission_sequence' AND phase=? AND validation_entered=1 "
            "AND turn_id=? AND reservation_id=? AND route_authorization_id=? AND receipt_id=?",
            (
                key.household_id.bytes, key.operation_id.bytes, key.admission_sequence,
                expected_revision, current.phase, current.turn_id.bytes,
                current.reservation_id.bytes, current.route_id.bytes, current.receipt_id.bytes,
            ),
        )
        revision = expected_revision + 1
        _, refreshed = self._household(uow, key.household_id, now)
        assert refreshed is not None
        if refreshed.revision != revision or refreshed.cleanup_complete is not complete:
            raise SearchStatusWriteConflict("receipt_progress_mismatch")
        self._prove_live_receipt(uow, refreshed, witness, now)
        self._status._record_candidate(
            ownership,
            uow,
            candidate=_Candidate(
                effect="cursor", key=key, revision=revision, phase=witness.phase,
                validation_entered=True, cleanup_complete=complete, sources=witness.sources,
                terminal_source_kind="receipt", terminal_source_id=witness.sources.receipt_id,
                removed_source_fence=None, removed_operation_key=None,
                removed_operation_revision=None,
            ),
        )
        return revision

    def mark_cleanup_complete_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
    ) -> int:
        """Persist completion from the actual successful finishing owner's permit."""
        self._status.claim(ownership, uow)
        return self._write_receipt_progress(
            uow, key=key, expected_revision=expected_revision, ownership=ownership,
            expected_phase=None, complete=True,
        )
```

`_prove_live_receipt` is not a general read adapter: callers already hold a genuine facet-returned witness. It checks the original admission's session through the canonical retained route even though terminal SQL session is NULL, and checks the durable subject's process epoch. It neither asks for still-current consent/provider review nor invents a new authentication policy. Comparing canonical receipt bytes also preserves the intentional whole-receipt equality boundary.

- [ ] In existing `transition_in_uow`, immediately after `_integer(key.admission_sequence, 1)` and before the existing active-event validation, insert exactly:

```python
        if event == "close_requested":
            if (
                type(event) is not str
                or ownership._event != event
                or ownership._owner_kind != "cleanup"
                or type(phase) is not str
                or phase not in {"answered", "rejected"}
                or validation_entered is not True
            ):
                raise SearchStatusWriteConflict("unsupported_transition")
            return self._write_receipt_progress(
                uow, key=key, expected_revision=expected_revision, ownership=ownership,
                expected_phase=phase, complete=False,
            )
```

Change its docstring only to `Apply an owned active-body or receipt-preserving close relation.` Keep every original active-body check/write/candidate path unchanged. No receipt means the new branch fails before mutation; other terminal variants remain unsupported. No second claim is made by the helper. Claim-time cause-generation and finishing-task checks remain in the bridge/native producer, rather than being reconstructed from SQL.

- [ ] ROOT verifies both close CAS writes and both completion CAS writes atomically on actual native originals, then runs the exact positive partition below. Do not advance to replacement acceptance on SQL-only cleanup flags.

## Task 2: Exact adjacent completed-predecessor replacement

**File:** same repository file. **Consumes:** bridge's `start_predecessor`, old receipt witness and final cursor; B's unchanged genuine subject/process capture. **Produces:** existing start return key at sequence+1 and revision0 with A's retained index/source/accounting/subject unchanged.

- [ ] ROOT stages real same-graph A→B positive and held negative cases before this edit. Before implementation the genuine positive must fail `current_operation_exists`; a random-household test does not qualify replacement.
- [ ] Insert the following complete helper immediately before `start_in_uow` (current378):

```python
    def _prove_completed_predecessor(
        self,
        uow: UnitOfWorkProtocol,
        *,
        current: _StatusRow,
        watermark: int | None,
        previous: _CompletedReceiptWitness | None,
        ownership: SearchStatusStartPermit,
        admitted_at: datetime,
        now: datetime,
    ) -> None:
        if type(previous) is not _CompletedReceiptWitness:
            raise SearchStatusWriteConflict("current_operation_exists")
        receipt, cursor = previous.receipt, previous.cursor
        if (
            receipt.issuer_id != ownership._issuer_id
            or receipt.process_epoch != ownership._process_epoch
            or receipt.key.household_id != ownership._household_id
            or current.key != cursor.key
            or cursor.key != receipt.key
            or current.revision != cursor.revision
            or current.phase != cursor.phase
            or current.validation is not True
            or current.cleanup_complete is not True
            or current.session_id is not None
            or current.turn_id != receipt.turn_id
            or cursor.sources != receipt.sources
            or cursor.phase != receipt.phase
            or cursor.validation_entered is not True
            or cursor.cleanup_complete is not True
            or cursor.terminal_source_kind != "receipt"
            or cursor.terminal_source_id != receipt.sources.receipt_id
            or receipt.binding_revision >= cursor.revision
            or watermark != cursor.key.admission_sequence
            or current.transitioned_at is None
            or admitted_at < current.transitioned_at
        ):
            raise SearchStatusWriteConflict("completed_predecessor_mismatch")
        self._prove_live_receipt(uow, current, receipt, now)
```

The watermark equality deliberately proves the immediately completed A's allocation, not an arbitrary older completed row under a later watermark. B's start permit pins this A across affirmative rollback. A missing/changed A after pinning is not converted to a fresh empty start.

- [ ] Replace only the current start block from `watermark, current = self._household(...)` through `raise SearchStatusWriteConflict("current_operation_exists")` with:

```python
        watermark, current = self._household(uow, household_id, now)
        predecessor = self._status.start_predecessor(ownership, uow)
        if current is not None:
            self._prove(uow, current, now)
            self._prove_completed_predecessor(
                uow, current=current, watermark=watermark, previous=predecessor,
                ownership=ownership, admitted_at=admitted_at, now=now,
            )
        elif predecessor is not None:
            raise SearchStatusWriteConflict("completed_predecessor_missing")
```

All existing process/subject freshness checks before this block remain, including missing subject, current generation/class, exact turn/session and process authority. The existing current `_prove` remains before replacement eligibility, preserving its rejection of corrupted sources even when no predecessor witness is available; the later live-proof reread is intentional. Keep the operation UUID checks across all three existing tables, retained-index proof, prior receipt-key absence, sequence exhaustion and all other prewrite guards unchanged.

- [ ] Immediately after `key = SearchOperationKey(household_id, operation_id, previous + 1)` and before the existing `if watermark is None:`, insert:

```python
        if current is not None:
            assert current.key is not None
            assert current.reservation_id is not None and current.route_id is not None
            assert current.receipt_id is not None
            self._write_one(
                uow,
                "DELETE FROM search_status_current WHERE household_id=? AND operation_id=? "
                "AND admission_sequence=? AND revision=? AND phase=? AND validation_entered=1 "
                "AND cleanup_complete=1 AND context_session_id IS NULL AND turn_id=? "
                "AND reservation_id=? AND route_authorization_id=? AND receipt_id=? "
                "AND decision_audit_receipt_id IS NULL",
                (
                    household_id.bytes, current.key.operation_id.bytes,
                    current.key.admission_sequence, current.revision, current.phase,
                    current.turn_id.bytes, current.reservation_id.bytes, current.route_id.bytes,
                    current.receipt_id.bytes,
                ),
            )
```

Leave the existing optional household-row insert, B's subject-sidecar insert and B's current-row insert exactly as they are. Those writes happen after all prechecks and in this same original. No source/route/index/receipt/finance/old-sidecar row is deleted or updated.

- [ ] Replace only the final existing `UPDATE search_status_household` `_write_one` call (current507–519) with the complete two-arm block:

```python
        if current is None:
            self._write_one(
                uow,
                "UPDATE search_status_household SET last_sequence=?,current_operation_id=?,"
                "current_sequence=? WHERE household_id=? AND last_sequence=? "
                "AND current_operation_id IS NULL AND current_sequence IS NULL",
                (
                    key.admission_sequence, operation_id.bytes, key.admission_sequence,
                    household_id.bytes, previous,
                ),
            )
        else:
            assert current.key is not None
            self._write_one(
                uow,
                "UPDATE search_status_household SET last_sequence=?,current_operation_id=?,"
                "current_sequence=? WHERE household_id=? AND last_sequence=? "
                "AND current_operation_id=? AND current_sequence=?",
                (
                    key.admission_sequence, operation_id.bytes, key.admission_sequence,
                    household_id.bytes, previous, current.key.operation_id.bytes,
                    current.key.admission_sequence,
                ),
            )
```

Keep `_record_active_candidate(...)` and returned key unchanged. The existing `previous` local remains the numeric old watermark; `predecessor` is the witness. This avoids shadowing the numeric allocation fence with a proof object. Repository does not consume/clear the witness; bridge start ack/retry owns that lifecycle.

- [ ] ROOT runs the actual adjacent positive and negative partitions under its own fixed selector names, plus the preservation checks below. No new test framework or selector is introduced here.

## Exact acceptance and fault contract for ROOT's tests

These are assertions on actual native worker/SQL observations; no call to `_record_candidate` or private cursor mutation may stand in for executing the repository methods above.

| Case | Exact required observations |
| --- | --- |
| Answered and rejected normal finish | Receipt revision6 → completion7; current/index same terminal phase and validation1; current.session NULL and cleanup1; original committed/full exit then actual ack; slot retired and start/cursor/finish token/weak owner cleared. Exactly one successful actual finish and one completion writer. |
| Ordinary close, both outcomes | Receipt6 → genuine close7 → completion8 for the uncontended case; each actual additional close generation contributes only its own legitimate CAS. Receipt/accounting/route/subject/watermark preserved. Existing ordinary-close finally assertions stay; replace its obsolete `_cursor(f)[4]` assertion under ROOT ownership with SQL cleanup1 plus cleared retired slot. |
| Missing or changed receipt/commitment | Genuine close/completion/B start rejects before first mutation; native rollback/full exit; complete SQL snapshot equal to preattempt snapshot. Change a valid canonical result/source commitment value or key ID without altering receipt IDs to specifically exercise new fingerprint equality. No refresh from SQL. |
| Two CAS writes | Force current CAS rowcount0; force index CAS rowcount0 after current wrote; both raise `SearchStatusWriteConflict("write_predicate_mismatch")`. Whole native original rolls back, current/index/source snapshots unchanged, no candidate ack/promotion. |
| Actual adjacent A→B | Before B start, snapshot A's route-index row, canonical receipt/route/consume settings, reservation/call/ledger rows and authenticated subject sidecar; afterward each equals exactly. Only A current summary is replaced; B revision0/starting/validation0/cleanup0/source pointers NULL, genuine new subject sidecar; watermark and pointer become A.sequence+1/B. |
| Pointer CAS / late failure | Force A-current DELETE rowcount0; fail B subject insertion; fail B current insert; force final household UPDATE rowcount0. Each whole transaction rollback restores A current/pointer/watermark and leaves no B sidecar/current. Retry requires the exact living owner, same start permit and pinned predecessor; no sequence is consumed. |
| Missing/dead/wrong finishing owner or unsuccessful finish | Bridge rejects before repository authority; no completion SQL mutation, no replacement, no fresh lease/task/permit. Existing failed cleanup controls remain strict. |
| Pending/UNKNOWN/incomplete original | No retirement/predecessor promotion/replacement. If SQL commit is known but native exit is incomplete, it still cannot unlock B. Unknown B start cannot mint another admission or read-refresh predecessor. |
| Empty X; adjacent X→X; interleaved X→Y→X; restart | Empty may start through unchanged path. Adjacent completed X→X succeeds. Empty Y may start after X, but later X replacement rejects missing exact predecessor. New process/historical cleanup1 row similarly rejects. No household-wide witness lookup exists. |
| Changed A identity/revision/current/index/pointer/watermark/subject/session/time | Reject in existing proofs or exact predecessor check before A deletion. A stale supplied revision never becomes the SQL-observed revision. Backwards clock or B admission before A final transitioned_at rejects. |
| Audit/nonreceipt/already-complete mutation | No close/completion path accepts these variants. Source v/session/outcome never rewritten to fit a permit. Completion replay is not a second mutation. |

Native SQL fault seams use the existing `_write_one` actual `exec_driver_sql(...).rowcount` contract. ROOT may install bounded temporary-DB triggers `BEFORE UPDATE ON search_status_current`, `BEFORE UPDATE ON search_status_route_index`, `BEFORE DELETE ON search_status_current`, `BEFORE INSERT ON search_status_current`, `BEFORE INSERT ON search_operation_subject_bindings`, and `BEFORE UPDATE ON search_status_household`, each with a predicate for the exact captured operation/household and `SELECT RAISE(IGNORE)`. No global trigger, fake return, monkeypatched candidate, live DB or production schema modification is permitted. The native exception/exit/ack fault tests remain ROOT-owned and must not be replaced by rowcount-only tests.

Exact retained-row reads for replacement use the existing real snapshot pattern (SQL parameter values are A's captured values, never SELECT-latest substitutions):

```sql
SELECT * FROM search_status_current WHERE household_id=? AND operation_id=? AND admission_sequence=?;
SELECT * FROM search_status_route_index WHERE household_id=? AND operation_id=? AND admission_sequence=?;
SELECT * FROM search_status_household WHERE household_id=?;
SELECT * FROM search_operation_subject_bindings WHERE operation_id=?;
SELECT * FROM budget_reservations WHERE id=? AND attempt_id=?;
SELECT * FROM provider_calls WHERE budget_reservation_id=? AND attempt_id=?;
SELECT * FROM cost_ledger WHERE reservation_id=?;
SELECT key,value_json,version,updated_at FROM runtime_settings ORDER BY key;
```

Compare A's selected retained rows before/after; compare the whole snapshot on rollback/rejection. For positive B admission the entire runtime-settings table should remain identical because start writes none of it; account for only B's independently admitted identity/session setup if ROOT's capture happens earlier than the immediate start boundary. Capture the baseline at the actual native B start entry to avoid conflating setup with repository mutation.

## Ordered ROOT qualification and preservation

- [ ] Assert exact target beforeimage and stage failing tests before production edits; apply witness dependencies, these repository edits, and ROOT shells in coherent order. No expected-green claim for a partially wired chain.
- [ ] Run existing exact positive selectors under ROOT's established native launcher/evidence protocol:

```text
tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[answered_with_citations]
tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[no_accepted_public_sources]
tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[answer]
tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[no_sources]
tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[bad_citation]
```

- [ ] Run ROOT's separately named real native/CAS/cause and adjacent/interleaved/restart partition. ROOT owns those selector identities; this document deliberately does not create competing tests or claim existing mechanics probes satisfy them.
- [ ] Verify changed source is only the imports, three new receipt methods, one predecessor helper, close branch/docstring and three start splice sites. Existing active-body transition code, receipt bind/replay, selection, subject authority, route removal, installation/coverage and all unrelated methods must be byte-identical under a narrow inverse of these enumerated edits. Record beforeimage/diff/final hashes.
- [ ] Preserve the separate answer migration's exact3+6 semantic partition. Accepted old UNKNOWN73 evidence is historical; do not overwrite or reinterpret it as current acceptance of new completion behavior.

## Risks, limitations and self-review

The live proof is bounded to immediately adjacent same-process turnover. Historical/restart or X→Y→X replacement remains intentionally unavailable; no change here grants wider durable authentication. Receipt witness provenance comes from the separately reviewed bridge/receipt-store change, not from `_prove_live_receipt` being callable. A trusted process compromise is outside this equality model.

Repository methods claim first and never recover a native failure themselves. Both CAS writes and each replacement statement require native whole-transaction rollback on failure; ROOT's shell tests must prove that boundary. A committed result without full exit/ack is not completion. No retry policy is introduced.

Self-review covered exact facet fields/signatures with witness planner, current subject `process_epoch`, retained route `session_id`, index lacking a cleanup column, numeric watermark local preservation, two-copy rowcount checks, canonical fingerprint comparison before mutation, source/time proof reuse, finite existing positive selectors and ROOT-owned new partitions. No runtime was run and no Python source was changed in preparing this plan.
