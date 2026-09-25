# Browser workflow checkpoint — 2026-09-20

Status: browser client/download slice implemented, independently approved and verified.
Goal remains **Finish the remaining work!**; Phase1 is not done.
Worktree is live-cloud-production-composition at f779ee8, branch
feat/live-cloud-production-composition. Preserve all dirty work; do not stage/commit.

## This turn

- Read-only retry audit complete: `.superpowers/sdd/browser-retry-audit.md`.
- Download transport now supports the accepted512 MiB generic bound, preserves
  strictly validated filename/media metadata, and separates header and fixed body
  deadlines. A serialized download lane permits authenticated controls during body
  reads while preventing concurrent large artifacts. Clear/logout cancel active and
  queued downloads; logout preserves usable remote revocation authority.
- Independent review found and drove regression-tested repairs to known-nonce
  logout and async response ownership. Final invariant: cleanup ownership records
  the Response synchronously at raw acceptance and persists across every await.
  The final v3 review is spec compliant / quality Approved, with no remaining
  concrete findings. Historical findings and RED/GREEN evidence remain in
  browser-download-report.md; browser-download-review-v3.diff is the accepted packet.
- Higher-level generated-derived profile export/delete dispatch, metadata-preserving
  one-time download delegation, and accurate underlying in-memory auth presence are
  implemented. Independent review: spec PASS, quality APPROVE, no findings. The
  existing exact-label and same-key passkey flow is preserved. See
  browser-profile-client-{brief,report}.md and browser-profile-client-review.diff.
- No UI/retry protocol has been implemented. An asynchronous user question asks
  whether to add explicit same-session in-tab Resume or design cross-login recovery
  first. No answer yet. Existing C15 specifies only the initial 428/step-up retry;
  new recovery semantics require a design decision, not weakening session clearing.

## Final root evidence

Baseline before frontend edits:
`cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts`
passed **48 tests**.

Integrated frontend check at03:42 after durable ownership repair
(supersedes earlier140/142/144 runs; final review required no further code changes):
`cd apps/admin && node_modules/.bin/vitest run` passed **146 tests /9 files**
(72 low-level client,21 high-level client). Full admin TypeScript and ESLint across
app/unit/e2e/UI sources passed; Vite production build passed to the private temporary
directory `/private/tmp/tuntun-browser-admin-build.4EMMPq`. No warnings in those
frontend commands. Git diff checks passed, the index remains empty, and HEAD remains
f779ee813929fdcf142d4adc681d2704c83f3a09. All changes are unstaged/uncommitted.

Server compatibility selection:
`.venv/bin/python -m pytest tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/integration/api/test_owner_profile_routes.py tests/contract/test_owner_api_openapi.py -q --tb=short`
passed **118 tests in 23.01s**. Three existing warnings: one LangGraph pending
deprecation and two multiprocessing-fork deprecations in crash-recovery coverage.
Combined final root evidence is **264 passing tests** (146 admin +118 server).

Current admin package.json and root pnpm-lock.yaml exactly matched the existing
phase1-integration worktree. Reused its installed dependencies via eight temporary
symlinks: apps/admin/node_modules plus root node_modules/@types, @playwright,
@axe-core, @testing-library, vitest, react and react-dom. No install/download.
All eight temporary links were removed after exact target validation. Existing root
node_modules caches (.pnpm, .vite, .vite-temp) and sibling dependencies were preserved.
For future frontend work, recheck manifest/lock compatibility before recreating these
offline links; do not run network install/probe commands.

Pre-turn source snapshots for isolated review are under
`/private/tmp/tuntun-browser-download-before.gPZp3z`.

## Next UI integration evidence

Actual UI filename is `apps/admin/src/app.tsx` (lowercase).
Its AdminClient Pick omits downloadOneTime; privacy-access resource list omits
profiles; runPreparedMutation treats every failure as generic and does not retain
operation identity. PrivacyAccessView has no profile lifecycle controls. Master
anchor Task28 requires this screen, raw typed resource label plus fresh passkey,
duplicate-submit protection, keyboard/focus/status accessibility, truthful states,
and invalidation of only affected views. Task25 requires warning that exported
copies cannot be remotely revoked. Do not use the generic runner to claim export
download or deletion completion before validating the corresponding result/state.

Backend pending error is nested detail.code; current generic client extracts only
top-level status. Do not treat every503 as safe to retry. Ambiguous transport failure
clears underlying auth. The stale high-level isAuthenticated check has now been
replaced by a query of underlying in-memory auth presence; pending error classification
and recovery remain next-work issues. Downloads remain consumed once and never
auto-retried. The implemented separate serialized download lane keeps authenticated
controls/Privacy Shield available and cancels promptly on logout without dropping
usable remote revocation authority. Successful artifacts are still buffered in memory
up to the bound; streaming-to-disk, object-URL handling and UI integration are not added.

An additional read-only follow-up audit is saved in
`.superpowers/sdd/owner-step-up-expiry-audit.md`: confirm/PIN issuance checks open
state but originally omitted prepared timestamps and final post-KDF prepared time.
That historical issuance finding is now repaired and independently approved in
owner-prepared-issuance-checkpoint.md (327 final root tests). Execution already
failed closed; the audit found no execution bypass.

Other Phase1 deliverables remain as described in owner-entrypoint-audit.md and the
outer RECOVERY_HANDOFF.md: installed listener/owner-read composition, browser/CLI
handoff, external recipients, terminal retention, remaining production/physical
acceptance. No production activation, real DB/secrets/Keychain/providers/hardware,
network installs, staging, commits or deployment is authorized by these slices.
