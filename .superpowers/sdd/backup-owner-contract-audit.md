# Backup owner source contract audit — deferred implementation

Read-only audit completed September20; no source changes or JS commands. This supplements owner-backup-source-design-input.md.

Recommended later API: fixed100 page `BackupFilter(cursor: OpaqueLifecycleCursor | None=None)`, callable/port `.backups(context, filters) -> BackupListView`, keyset fetch101. Reject unknown `limit`. GET /backups route_contract request changes Empty→BackupFilter; DTO registries, exact query parser/filtered model guard and bootstrap binding must follow.

Summary label/size/count fields become required-nullable; preserve exact normal and `post-deletion-[0-9a-f]{12}-[0-9a-f]{12}` labels. BackupView inherits summary, so explicitly retain non-null label/bands on detail; mutation exact_label remains non-null. Preserve real restore_running/not_verified; do not fabricate verified_at. Future source includes all states, household/current authority in same rollback-only UoW; validated primitive9-tuples avoid worker aggregate dataclass caps. Existing legacy catalog.list_backups remains unsuitable.

Use separate owner_backup_snapshots.py / owner_backup_tokens.py / owner_backup_views.py. Existing key authority, AEAD purpose/AAD separation, current stable owner/session/household binding, curh_v1_/backh_v1_ tokens. Canonical base32 fits restricted alphabet (base64url hyphens do not). Fixed binary UUID/time payloads; no persisted new authority. Existing `(state,created_at)` index does not efficiently cover household/keyset; assess a focused index.

Frontend must add low-level /api/v1/backups cursor allowlist, generated schema/OpenAPI/TS, higher-level backupPage(cursor), bounded replace-page navigation with session/route late-response protection, nullable validators/rendering/i18n and restore-label guards. app.tsx currently ignores next_cursor; generation alone is incomplete.

Python tools exist. JS node/pnpm exist, but no usable node_modules/.bin, admin node_modules or TypeScript executable; .pnpm directory names are insufficient. No install authorized or attempted. Locate retained dependencies or request authority before claiming frontend validation. This turn repairs underlying failure persistence only, not this source.

Key additional paths: api/lifecycle_dtos.py, api/route_contract.py, api/owner_reads.py, api/routes/owner_reads.py, bootstrap/owner_read_views.py, apps/admin/src/api/client.ts, owner-console-client.ts, app.tsx, i18n.ts. Existing contract/runtime tests freeze the remaining15 unavailable sources and must change only when source is complete. Full report is in agent backup_owner_read_contract_check final message.
