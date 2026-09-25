# Owner backup source design input — complete bounded investigation

2026-09-20. Bounded source investigation; no production edits, real database,
network, listener, installation, key access, or git writes. Scope is owner backup
list projection; parent investigates API/client composition independently.

## Verified representation gaps

- `0012_managed_backups.py:21` permits a NULL confirmation label. Its creation
  constraint (`:54`) requires NULL manifest/hash/archive/completion for creating
  rows; do not reuse the completed-only `ManagedBackup` dataclass (`backup.py:153`).
- `BackupSummaryView` (`api/lifecycle_dtos.py:192`) requires label and bands, and
  rejects unverified restore-running rows (`:237`). `restore()` persists running
  before archive verification (`services/data_lifecycle/backup.py:805`).
- Post-deletion backups use `post-deletion-...` confirmation labels
  (`services/data_lifecycle/backup.py:1051`), which must survive exact projection.
- Pagination must support all records: the DTO caps pages at 100; parent confirms
  route/port currently have no cursor input. A successful truncated list is invalid.

## Working direction

Use a private household-scoped SQL snapshot of persisted lifecycle columns with
stable created-at/backup-id keyset pagination, source authority checked in the same
rollback-only UoW. Include creating rows and all persisted lifecycle states; never
derive healthy, empty, expiry, or verification from absence/defaults. Project missing
metadata as explicit unknown/NULL through a small DTO correction. The completed
investigation below supersedes source-map #13's implication that this is only an
adapter exercise, and its claim that the existing callable signatures can remain.

## Exact minimal source and pagination

Do not call `SqlManagedBackupCatalog.list_backups()`:
`adapters/sqlcipher/data_lifecycle.py:3528` excludes creating, lacks household scope,
selects paths/recipient/proposal metadata, loads every row, and commits a read.
`_managed_backup_from_row` at `:682` additionally rejects NULL manifest/label.
Leave that legacy mutation/service abstraction intact for the list slice; add a
private owner read snapshot alongside `owner_metadata_snapshots.py`, with a reader
using the same authority/factory/household/clock pattern as
`owner_metadata_views.py:167`. This does not introduce a new authority or table.

First page (nine selected columns; no joins, files, archive decrypt, or write):

```sql
SELECT backup_id, confirmation_label, state, integrity_state,
       created_at, completed_at, manifest_json, manifest_sha256, archive_id
FROM managed_backups
WHERE household_id = ?
ORDER BY created_at DESC, backup_id DESC
LIMIT ?
```

Parameters: canonical installed household UUID string, `limit + 1` (max 101).
Subsequent page adds this predicate, retaining the household predicate:

```sql
AND (created_at < ? OR (created_at = ? AND backup_id < ?))
```

Parameters after household: cursor timestamp twice, canonical backup UUID, then
`limit + 1`. Cursor boundary is the final **returned** row, not the sentinel.
No state filter, unverified filter, post-deletion exclusion, offset, count query,
or per-page creation-time rewrite. Empty result means successful authorized SQL
returned no rows for that boundary, never unavailable-source fallback.

Call current authority within the same UoW before selecting/parsing rows; reuse
the production owner authority instance. Check exact row types, canonical UUIDs,
UTC storage times, state/integrity literals and manifest tuple consistency inside
the worker. Return bounded primitive tuples, not 101 dataclass objects or raw
manifest JSON; the existing async transport's aggregate-dataclass cap must not be
raised. Roll back on success and errors. Preserve route post-await revalidation.

Use a dedicated authenticated cursor purpose and `curh_v1_` token plus backup
handle purpose and `backh_v1_` token, following `owner_profile_cursor.py`'s fixed
binary payload/AEAD/HKDF pattern. Bind household, current stable owner/session
context and page limit; reject another household/session/route, changed page
limit, malformed or tampered token. Handle contains encrypted/authenticated backup
UUID and household binding, with no plaintext UUID prefix or DB lookup table.
Reuse installed key authority; do not generate ephemeral boot keys or persist a
second authority. Handle codec output must fit the existing 128-char budget and
the restricted `[A-Za-z0-9_]` alphabet (ordinary base64url `-` is not allowed).

Stable keyset pagination covers >100 rows without duplicates when newer rows are
inserted between pages. It is a per-page snapshot, not a frozen multi-page export;
do not promise that deletions or backdated inserts cannot change later pages.

## Full writer state mapping

| Persisted lifecycle | Writer-produced integrity | List projection |
| --- | --- | --- |
| creating | unavailable | Preserve both; NULL label, completion, size/count bands, hash |
| available | not_verified | Preserve label/completion and valid manifest size/count; NULL public hash |
| verified | verified | Preserve metadata and matching persisted manifest hash |
| restore_running | not_verified or verified | Preserve exact integrity; public hash only when verified |
| restored | verified | Preserve metadata and matching persisted manifest hash |
| failed | failed | Preserve any existing valid metadata; public hash NULL |

Evidence: create insert `data_lifecycle.py:3371`, complete `:3446`, verify `:3554`,
restore claim `:3657`, restore success `:3597`, failure `:3505`. The claim changes
state and restore ID/time only, so unverified available -> restore_running is a
normal real transition. `BackupService.restore` at `services/data_lifecycle/backup.py:805`
claims first, then verifies archive bytes, then switches, then marks restored.
Do not move the claim after verification merely to satisfy a DTO: it owns the
restore operation during verification. Other valid integrity literals remain
part of the schema; preserve truthful combinations that the summary can represent,
and fail malformed/impossible evidence, never silently drop a row or promote it.

`expires_at=None` for every row: no expiry column or backup-expiry writer exists.
The public extra lifecycle literals `verifying`, `restore_pending`, `expired` have
no SQL source here and must never be synthesized. Do not infer them from age,
unverified state, absence of another row, or an in-flight local task.

Completed manifests are compact persisted JSON with exactly archive_id,
manifest_sha256, plaintext_sha256, total_plaintext_bytes, chunk_count
(`data_lifecycle.py:568`). Validate those fields and duplicate archive/hash columns;
do not expose plaintext hash or the JSON. True integers only, size 1..512 MiB,
chunks 1..128 and ceiling(size / 4 MiB) consistency follow the archive format
(`backup_format.py:43`, `:1468`, `:1495`). JSON parsing is metadata inspection, not
archive integrity verification; public integrity remains the persisted field.
No valid real completed archive has zero bytes/chunks, so never use empty/none as
missing-data substitutes. Malformed same-household JSON or mismatched hash makes
the page unavailable; another household's malformed JSON is never parsed.

## Minimum representation / wiring changes

1. `api/lifecycle_dtos.py:194`: nullable confirmation_label on summary only;
   `:199`/`:200`: nullable bands on summary only. Keep mutation `exact_label`
   required. Explicit NULL means unavailable metadata, not an invented label or
   empty archive. Enforce NULL metadata for creation. Noncreating writer-backed
   rows normally require label/manifest; failed-incomplete support is described below.
2. Broaden `BackupConfirmationLabel` at `:45` to accept exact existing generated
   `post-deletion-[0-9a-f]{12}-[0-9a-f]{12}` in addition to the current backup form.
   Never relabel historical rows. This covers the writer at `backup.py:1051` and
   preserves exact confirmation equality. The current catalog accepts arbitrary
   1..128-character labels at `data_lifecycle.py:3406`; rows outside the two known
   production grammars need explicit unavailable handling, not normalization.
3. Summary consistency at `lifecycle_dtos.py:237`: remove restore_running from
   states requiring verified integrity. Keep verified/restored guarantees and the
   existing rule exposing hash only for verified integrity. This is accurate
   representation of an existing transition, not a change to restore semantics.
4. Add a bounded backup query/filter carrying optional cursor and limit 1..100
   (default100 suffices), thread it through `BackupListReader`/`OwnerReadPorts.backups`
   (`api/owner_reads.py:85`, `:168`), GET route `api/routes/owner_reads.py:276`,
   invocation/type/argument checks, bootstrap binding, browser request and next-page
   consumption. A cursor-only input with fixed100 is an even smaller valid contract;
   choose consistently across all layers. Updating only next_cursor output cannot
   provide pagination. Regenerate Python/JSON/OpenAPI/TypeScript contracts and update
   strict client validators and NULL rendering with those changes.
5. Add dedicated private SQL snapshots, codecs and reader; bind backup_list_reader
   through existing `bootstrap/owner_read_views.py`, retaining exact production
   owner authority and UoW. Never substitute `BackupService.list()`.

The parent is checking API/client details; this list is source-derived minimum,
not a competing full frontend plan.

## Source defects distinct from the owner-list adapter

**Failed initial creation cannot persist today.** Migration 0012 at `:54` requires
every noncreating row to have manifest/hash/archive/completion. `mark_failed` at
`data_lifecycle.py:3505` transitions a creating row without providing those manifest
columns, so SQL rejects it and the row stays creating. A pure in-memory SQLite
probe using the exact check expression and failed-state update confirmed this;
no production DB was opened. The list must show that persisted creating row,
never infer failed from a timeout or unavailable archive. Full lifecycle repair is
an ordinary source bug correction, but is a separate migration + writer/domain
parser slice: permit `failed` with all manifest fields NULL and completed_at set,
keep all-or-none manifest constraints, preserve known label if present, and adapt
legacy completed-only list/idempotency handling so such rows do not crash it.
Do not fabricate an empty manifest to satisfy the old CHECK. This is not a
prerequisite to truthful projection of states that currently persist, but must
remain explicit if the task claims complete backup failure lifecycle delivery.

**Detail verified time mismatch.** `mark_restored` (`data_lifecycle.py:3597`) sets
verified integrity but not verified_at. Restoring an available unverified backup
can therefore produce restored/verified/verified_at=NULL, rejected by
`BackupView` at `lifecycle_dtos.py:272`. Summary omits verified_at, so list does not
need a fictional timestamp or writer change. A later detail slice should either
correct the successful restore writer to record the actual verification event
(properly tied to restore ownership) or explicitly represent missing historical
verification time. Do not blindly substitute completed_at/restored_at/clock.now().
Similarly the detail validator at `:275` requires restore_available for running,
while `:285` requires verified integrity for restore_available; correct the detail
representation if it is brought into scope, without granting a second restore.

## Decisions under small-design authority vs major changes

Nullable metadata, exact stored labels, preserving unverified restore-running,
bounded paging, a domain-separated codec using existing keys, and documented band
thresholds are ordinary source/representation corrections. No new persistent
authority, consent scope, backup verification operation, retention policy, or
restore capability is needed to complete this list.

No existing source mapper or documented band thresholds were found in the scoped
core/docs search. A concrete acceptable display-only convention is: size describes
manifest plaintext contents (not file size); small <=16 MiB, medium <=128 MiB,
large >128 MiB; chunks single=1, few=2..10, many>=11. Missing manifest gives NULL,
never empty/none. These threshold values are a proposed local presentation choice,
not established product policy; label size as content size in UI/documentation.
They can be selected under the user's small-design authority and pinned in tests.
Alternatively choose other explicit documented thresholds before implementation.

Genuine major choices would be inventing retention/expiry behavior, changing the
meaning/authority of verified integrity, granting new restore actions based on the
list, introducing persisted handle authorization, or removing existing backup
classes from visibility. None is needed for the proposed complete list.

## Focused verification plan

- Extend synthetic SQL owner-read tests with household A/B, malformed B manifest,
  every writer state including real begin_create and available->running without
  mark_verified, actual post-deletion label, corrupt A manifest/hash/type/range,
  denied/stale authority, rollback-only behavior and no archive/key/provider calls.
- Use >100 rows, identical creation times, keyset insertion/deletion behavior,
  invalid/tampered/cross-context tokens and exact final-page next_cursor=NULL.
  No test should accept a truncated successful page without usable next cursor.
- Round-trip NULL metadata, post-deletion label and unverified running through
  Python model, JSON validation, HTTP route, regenerated client and browser.
- Existing SQL lifecycle test `tests/integration/data_lifecycle/test_backup_restore.py:407`
  explicitly verifies before restore (`:457`) and cannot catch the running mismatch;
  round-trip service test at `:823` uses in-memory components. Add focused SQL state
  tests instead of counting these as evidence for the missing transitions.
- If creation-failure repair is included, add migrated synthetic SQL test for
  begin_create->mark_failed and old-row migration compatibility, plus legacy catalog
  list/idempotency behavior. Existing migration contract assertions start at
  `tests/integration/storage/test_migrations.py:2516`.

Verification performed in this investigation: source/test inspection and the
in-memory SQLite CHECK probe only. No implementation or production tests claimed.
