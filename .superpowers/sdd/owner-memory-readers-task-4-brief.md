# Owner memory readers Task 4 brief

Read the full docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md and
Global Constraints in its companion plan (first50 lines), not unrelated tasks.
Prerequisite for production: reviewed Tasks1–3. Root may authorize independent
test-only fixture/RED preparation in the two owned test files before that gate;
do not create production reader code until root explicitly confirms the gate.
Do not change Tasks1–3 or shared fixtures during early preparation. Own only new
apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py,
tests/integration/storage/test_owner_memory_views.py and
tests/integration/storage/test_owner_memory_read_races.py. Shared test harnesses
are read-only; do not refactor another task's fixture. Write report to
.superpowers/sdd/owner-memory-readers-task-4-report.md.

Root source clarification for the class-race matrix: the accepted canonical
authority checks current membership in K2/N1, not equality with the signed original
child class. Its existing retry regression explicitly permits K2↔N1 while receipt
and generations stay current. Do not add owner-side profile reads or a new
current-class authority field to reject that compatible transition. Use child→adult
to prove class-race handling (including OPAQUE→OPAQUE with changed consent/reason),
and separately cover exact subject/guardian/owner generations and receipt changes.
Compare the complete canonical decision as specified, not visibility alone.

## Task 4: Owner reader, closed conversion, complete paging, race guards

**Read:** `owner_metadata_views.py` for `OwnerMetadataAuthority`, owner backup/profile reader conventions, existing owner DTO validation and `require_exact_owner_memory_read`, the three reviewed task interfaces. **Consumes:** injected canonical query service and proposal service; Task 1 decision/consent/time API; Task 2 tokens; Task 3 candidate/pending API. This module must never call query private helpers/fields or consent receipt repositories.

**Produces:**

```python
class SqlOwnerMemoryReader:
    def __init__(self, *, household_id: UUID,
                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                 keys: Task1IdentityKeyBundle, authority: OwnerMetadataAuthority,
                 memory_queries: LocalMemoryQueryService,
                 action_proposals: ActionProposalService) -> None: ...
    async def memory(self, context: OwnerRequestContext,
                     memory_handle: str) -> MemoryView: ...
    async def memories(self, context: OwnerRequestContext,
                       filters: MemoryFilter) -> MemoryListView: ...
```

- [ ] In `test_owner_memory_views.py`, build a local reader fixture from read-only `_owner_memory_runtime` in `test_owner_memory_mutations.py`, injecting `h.owner.auth.sessions`, `h.actions.memory_queries`, and `h.actions.action_proposals`. Approve initial child proposals through its actual `_prepare`, `_verify`, and mutation execution path; use the all-kind real writer helpers in `test_child_memory_projection.py`/`test_child_memory_decisions.py` for durable variant cases. Do not seed signed child authorities by hand or use a mock successful query result.

- [ ] Add failing list/detail tests: opaque list even for BODY decisions; exact supplied handle on detail; actual owner self/other-adult/guardian/non-guardian; blocked legacy and current-but-outside-audience child; all six durable child bodies and adult working; retained expiry; inactive/revoked/cross-household/child-working hidden; corrupted evidence unavailable. Under SQLAlchemy `before_cursor_execute` observation, list and opaque/denied detail must select zero memory/proposal `content_json` fields. Successful BODY detail must select its exact body only after canonical authority checks.

- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q`; expect missing reader/API. Implement strict constructor dependency/context/filter validation, exact Pydantic revalidation (including constructed objects), configured household, loopback/LAN restriction, exact positive principal generations/versions, and UTC times. Freshly call `authority.require_current_in_uow(uow, context, now)` each phase; require exact returned context equality and `authenticated_at <= now < min(idle_expires_at, absolute_expires_at)`. Revalidate after the await and sample a fresh clock for final window checks.

- [ ] Implement detail phase 1: session-check, authenticate locator, load canonical metadata, compare exact ID/subject/version, authorize trusted `purpose="owner_browser"`, reject NONE uniformly, then load pending safe facts. Roll back. Phase 2 only for BODY: new session-checked UoW, invoke canonical exact body read with fresh time, reject missing/stale body, and convert the entire body; roll back. Phase 3 for both outcomes: fresh session-checked UoW, repeat exact metadata/full decision/pending snapshot and compare all fields except decision `checked_at`. Recheck session/time at end, ensure captured receipt/pending/metadata transition bounds remain future, construct final lifecycle fields at that time, roll back before return. A failed phase or conversion never falls back to OPAQUE.

- [ ] Use explicit closed DTO construction. Common fields: exact input handle, stored kind/creation/expiry, `review_at=None`, storage `unavailable`, related count `unavailable`, exact pending facts, consent state from canonical assessment, `next_review_at=None`. State is pending_delete if erasure, else expired if `valid_until <= final_now`, else active. Opaque sensitivity is public/household→low, personal→personal, sensitive/restricted→high. BODY adds exact audience and sensitivity; OPAQUE never does. Expiry before creation fails DTO validation and the whole read; no date repair or silent omission.

- [ ] Implement exact content dispatch preserving full ordered values:

  | Exact stored class | Exact existing DTO class and mapping |
  |---|---|
  | `WorkingContent` | `WorkingMemoryContentView(kind="working", state_summary=content.state_summary, unresolved_intents=content.unresolved_intents)` |
  | `EpisodicContent` | `EpisodicMemoryContentView`; event_summary/occurred_at unchanged; every ordered `participant_ids` entry through `participant_ref` into `participant_handles` |
  | `SemanticContent` | `SemanticMemoryContentView`; subject/predicate/object unchanged |
  | `PreferenceContent` | `PreferenceMemoryContentView`; category/key/value/strength_micros unchanged |
  | `ProceduralContent` | `ProceduralMemoryContentView`; name/all ordered steps/nullable tool_label unchanged |
  | `RelationalContent` | `RelationalMemoryContentView`; `subject_id`→`subject_profile_handle`, `object_subject_id`→`object_profile_handle` through profile_ref; relation/note unchanged |
  | `PolicyContent` | `PolicyMemoryContentView`; key and exact string/bool/int value unchanged |

  Assert full fidelity including maximum permitted text/steps/participants and bool-versus-int. Duplicate working intents, empty/control-bearing/over-limit text, invalid UUIDs/types, and DTO-incompatible policy values fail unavailable, never truncate/coerce/drop/replace. No profile-label lookup or raw model dump becomes the wire body.

- [ ] Add paging/filter red cases then implement a private metadata selection returning immutable fingerprints and earliest future change, keeping at most one 128-row candidate batch plus `limit+1` safe fingerprints. Open cursor against the entire exact filter before scanning. For each scalar row advance an internal scan boundary; public-load metadata and canonical-authorize; capture canonical decision time boundary even for NONE/nonmatching candidates. For BODY/OPAQUE collect pending facts, lifecycle expiry and future pending boundaries before applying projected metadata filters. NONE never receives pending reads or tokens.

  Filter tests: empty tuples unrestricted; OR within field/AND across fields; strict created-after/before and nonnull expires-before; UTC instants; projected state/sensitivity/consent including unavailable; strict equality boundaries; review_before and suspended-only valid empty; unknown/inactive/cross-household profile empty. Scan through long denied/nonmatching runs and across equal timestamps until `limit+1` eligible matches or true exhaustion. No raw scan cap; interrupted/budget-exceeded selection raises unavailable.

- [ ] End the first selection with a fresh session/time check and reject any crossed earliest boundary. Perform a new selection from the **original request cursor boundary**, then compare all safe returned fingerprints **and eligible lookahead**, metadata, full canonical decision except checked_at, and pending facts. Capture boundaries from candidates that currently fail consent/state filters as well as returned rows. Reject any changed selection or crossed time boundary at the final fresh check. Mint handles only for final returned items, never NONE or lookahead. Cursor iff extra eligible row exists; seal boundary of last returned row. Empty or final eligible page has null cursor, including when only denied/nonmatching rows remain.

- [ ] Add deterministic race tests in `test_owner_memory_read_races.py` with committed DB changes between UoWs and controllable clock advances during scans. Cover session revoke/idle/absolute expiry/version, owner handover, subject deactivate/revoke/class/generation, guardian change, consent replacement/revoke/expiry/future-created activation, record replacement/delete, signed metadata corruption, pending creation/expiry/count/erasure changes, future record creation/update becoming eligible, and lifecycle state-filter expiry crossing. Target phase 1→2, 2→3, final detail check, first→second list selection, and within final scan. Include previously filtered/denied rows becoming eligible, changes to lookahead, and unchanged visibility with changed exact receipt/generation. All must fail uniformly for retry; never partial/truncated successful pages.

- [ ] Observe read-only guarantees using real engine rollback and DML events, scoped after writer fixture setup. Success has three rolled-back detail phases for BODY, two for OPAQUE, two for list; failures roll back every opened phase. Compare relevant DB tables before/after for no writes/session refresh. SQL assertions inspect SELECT projection columns (`content_json` or wildcard access to memory/proposal body tables), not just output absence.

  Positive list/detail assertion pattern after a writer-produced child approval:

  ```python
  listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
  assert len(listed.items) == 1
  assert listed.items[0].projection_kind == "opaque_admin"
  assert listed.next_cursor is None
  handle = listed.items[0].memory_handle
  detailed = await reader.memory(h.context, handle)
  assert detailed.projection_kind == "authorized_body"
  assert detailed.memory_handle == handle
  assert detailed.content.kind == "preference"
  assert detailed.content.value == "brief"
  assert detailed.consent_health.state == "current"
  ```

- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/memory/test_owner_memory_projection.py -q`; expect pass. Review complete authority/race/body-SQL matrix before composition is accepted.
