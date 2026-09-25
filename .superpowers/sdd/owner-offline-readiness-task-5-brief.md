### Task 5: Independent EN/HI offline observation card

**Files:** `apps/admin/src/operational-status-cards.tsx`,
`apps/admin/src/operational-status-cards.test.tsx`, `apps/admin/src/app.tsx`,
`apps/admin/src/i18n.ts`, `tests/e2e/phase1-management.spec.ts`.

**Consumes:** generated OwnerOfflineStatusView from Task 3.

- [ ] RED: real DOM tests for ready/checking/stale/unsupported/stopped, unknown privacy, distinct ASR/response times, EN/HI copy, independent pending/error in both directions. Retain stale-gesture/prompt authority assertions; migrate both typed fixtures to nine exact canonical prompt entries.
- [ ] Implement `OfflineStatusCard({view, t})` with closed translated labels, explicit unknown privacy, both timestamps and initialization-only limitation. Render successful offline independently of Reachy. Keep mutations inside existing paired-ready/capability/freshness/registry/prepared-action gates; ready grants no authority.
- [ ] Run focused card/app/i18n, then full console once, whole TS/ESLint and private-output Vite. No browser/listener. Write Task 5 report and freeze independent review.

