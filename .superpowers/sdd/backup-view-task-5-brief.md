## Task 5: Client and route-local backup paging

**Files:** modify apps/admin/src/api/client.ts, owner-console-client.ts, owner-console-client.test.ts, apps/admin/src/app.tsx, app.test.tsx, i18n.ts; tests/unit/admin/client.test.ts, client-types.ts, owner-console-client-types.ts. May create apps/admin/src/backup-paging.tsx and backup-paging.test.tsx if a focused route controller avoids growing App; tell parent exact ownership. No generated edits (Task2 owns).
**Consumes:** Task2 generated nullable summary and cursor query. Retained local dependencies linked; node apps/admin/node_modules/vitest/vitest.mjs works with cwdapps/admin, no install.
**Produces:** backupPage(cursor?:string|null):Promise<AdminReadViews['backups']>; optional method in App AdminClient.
- [ ] Add failing actual client request tests: cursor exact URL/proof, omitted/nullfirstpage, rejectlimit/unknown before signing, explicitNULLlabel/bands, missing/invalid/>100rejection, all-or-noneNULLcoherence andNULLonlycreating/failed withmatchingintegrity, exactpostdeletionlabel, late concrete session/client replacement rejection. Keep read('backups') compatible. Add compile-time cursoraccepted/limitrejected/nullable-not-restore cases.
```typescript
const first = await client.backupPage();
const next = await client.backupPage(first.next_cursor);
expect(signedUrl).toBe(expectedCursorUrl);
```
- [ ] Run focused Vitest RED before implementation. Add only /api/v1/backups cursorallowlist; request captures actual requireClient() beforeawait, rejects if authentication/clientidentity changed afterawait. Reuse strict validation; exactrequiredkeys, allow explicitnull3fields only, no detailwidening.
- [ ] Write component RED tests using deferred responses: replacepage/NextBackFirst exact cursors, terminalNextdisabled, pendingdisabled, failure retains/retry, bounded32history, routeexit/reentry/clientreplace/lateerrors ignored and restore-dialog cleanup. Knownlabel exact restore still works; null cannotopen/submit. Legacy client withoutbackupPage cannotpretendNext.
```typescript
type BackupPageState = {
  page: ManagementViews['backups'] | null;
  cursor: string | null;
  previousCursors: (string | null)[];
  pending: boolean;
  failed: boolean;
};
```
- [ ] Implement route-mounted controller; removebackupsfromgenericreadloop, atomicpage/cursor/history update onlyonsuccess, generationinvalidateoncleanup/clientchange. Save max32priorcursors plus First; singlepage only. Existing styles/localized content-size/unavailable/loadingfailure/navigationcopy bothlocales. Restoretarget narrowednonnull; guardhandler andsubmit exactcomparison, neverfallbackpayload. Cleardialog/confirmationonpage/client/routechanges. No aestheticredesign.
- [ ] Run node node_modules/typescript/bin/tsc --noEmit and node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts src/app.test.tsx src/i18n.test.ts ../../tests/unit/admin/client.test.ts plus newlycreatedtests, cwdapps/admin. Run existing ESLint locally via node (no install). Record .superpowers/sdd/backup-view-task-5-report.md exactRED/GREEN; no commit.

