# Final integrated profile lifecycle browser review — v1

## Strengths

- The complete App → facade → low-level client path is implemented and covered by synthetic transport tests, including real preparation, passkey options/assertion/verification, the same-key retry, exact export/delete responses, one download redemption, and explicit browser handoff. `apps/admin/src/app.test.tsx:521` exercises both initial operations; the panel is not replaced by a mock.
- The wire boundary remains narrow. `apps/admin/src/api/profile-lifecycle-contract.ts:4` exposes an executed-only deletion type; both exact guards are used by the facade and panel. `apps/admin/src/api/owner-console-client.ts:452` captures and fences the concrete client for cursor-only profile reads. The existing mutation implementation at `apps/admin/src/api/client.ts:1388` retains the original exact payload snapshot, idempotency key and single prepared retry.
- Scoped download cancellation distinguishes queue admission, transport dispatch and synchronous accepted-response/fresh-nonce ownership. `apps/admin/src/api/client.ts:1055` leaves the internal serialized tail attached to the real operation, clears uncertain loopback authority only after dispatch without acceptance, and wipes late delivered bytes. Accepted-header cancellation preserves the fresh nonce for subsequent controls. Existing header/body deadlines, generic bounds and generated option validation remain intact.
- `apps/admin/src/profile-lifecycle.tsx:197`, `:437`, `:560` and `:590` check current operation/session/freshness/capability/privacy ownership at the relevant publication, grant-release, artifact and click boundaries. The retained prepared gate can be rejected while a factor remains unresolved. Results without this operation's grant release do not become usable. The download helper enforces fixed metadata and 1..2,097,152 bytes before Blob creation, clears copied bytes, bounds URL lifetime and uses truthful handoff wording.
- `apps/admin/src/app.tsx:389`, `:405`, `:470` and `:915` provide independent profile-source rendering, synchronous local invalidation before parent side effects, shared mutation exclusion, affected parent-cache clearing and stale-read fencing. `apps/admin/src/api/owner-console-client.ts:598` fences login installation across asynchronous boundaries, and its intentional logout ownership handling preserves a later login in both completion orders. Root and App session remounts remove protected initial state instead of reseeding it into a replacement session.
- English/Hindi keys and fixed uncertainty/handoff messages agree; labels remain raw text with exact equality. New source does not introduce browser storage, private navigation, logging or HTML injection. The eight backend changes are explicit historical-child fixture admissions with unchanged downstream assertions, identity bindings and production sources.

## Issues

### Critical (Must Fix)

- None identified.

### Important (Should Fix)

1. **The controller-owned profile page survives an executed deletion.**

   File: `apps/admin/src/profile-lifecycle.tsx:459`; related `:253`, `:265`, and `apps/admin/src/app.tsx:389`.

   After the exact executed result, the parent clears `management.profiles`, but the displayed profile page belongs to the panel. Its `loadPage(null, [])` spreads the old page and cursor/history into the pending state and keeps that page on rejection. Busy state has already been released, so the deleted profile's export/delete controls are enabled while refresh is pending and remain enabled if it fails. This violates the explicit requirement to clear affected profile views and reset paging after executed deletion. It also presents a deleted target as actionable alongside the completion message.

   Expected: immediately invalidate the controller's old page/cursor/history after validated execution, then show loading or unavailable state until an authorized fresh page arrives. Actual focused diagnostic: the old label and enabled Delete button persist during both deferred refreshes, and both remain after refresh rejection. Clear the controller-owned page at this boundary; preserve normal page-navigation behavior separately. Add a deferred/rejected post-delete refresh regression, including a deletion from a continuation page.

2. **Deletion does not restore focus through the actual asynchronous refresh sequence.**

   File: `apps/admin/src/profile-lifecycle.tsx:458`; related `:160` and `apps/admin/src/profile-lifecycle.test.tsx:781`.

   The queued `restoreFocus` runs independently of the React commit that closes the dialog and reenables/removes the opener. It clears `openerRef` after trying to focus a connected element, even if that element is still disabled; there is no later repair when refreshed profile data removes it. The existing test removes the opener synchronously inside `onMutationComplete`, which is not what App's callback does, so it does not exercise this sequence.

   Expected: after committed deletion UI, focus should land on a usable extant opener or the Profile data heading when deletion removes it. Actual focused diagnostic: focus was not on the opener while refresh was pending, and after either an empty successful refresh or a failed refresh `document.activeElement` was `BODY`, with the section heading unfocused. Restore focus after the relevant committed state, explicitly handle an unusable/deleted opener, and test through deferred `profilePage` completion without manual DOM removal.

3. **The profile dialog prevents direct use of the preemptive Privacy Shield and logout controls.**

   File: `apps/admin/src/styles/global.css:852`; related `apps/admin/src/profile-lifecycle.tsx:614`, `apps/admin/src/app.tsx:772` and `:795`.

   The new backdrop is fixed over the entire viewport at z-index 20 with normal pointer hit-testing. The rail controls have no higher stacking placement. Meanwhile Tab/Shift-Tab cycle only through descendants of the profile dialog, which contains no equivalent Privacy Shield/logout actions. Thus these controls can remain enabled in React while being covered for pointer users and unreachable by ordinary keyboard navigation throughout confirmation, factor, execution and ready states. Users must first cancel/escape the operation to reach them.

   The design explicitly requires preserving preemptive controls while the dedicated operation owns the UI. Existing integration tests call `fireEvent.click` directly on covered nodes and only check `disabled`, so their successful cancellation ordering does not establish reachability. Preserve an accessible, directly reachable preemption path while the dialog is open, wired to the existing synchronous invalidation handlers. Add a DOM/keyboard regression for that path; verify hit-testing and layout during the separately authorized rendered-browser gate. This finding follows from source composition; no real browser was run or claimed.

### Minor (Nice to Have)

1. **Inherited low-level readiness drains remain relevant.** `tests/unit/admin/client.test.ts:226` still drains a fixed 50 microtasks. The assertions cover useful phases, but readiness depends on promise-chain depth. Prefer explicit deferred transport/signing/body milestones during maintenance. The separately repaired facade milestone does not remove this retained observation.
2. **Inherited backend warnings remain relevant.** `.superpowers/sdd/profile-lifecycle-browser-root-verification.md:106` records the LangGraph `allowed_objects` pending deprecation, and `:108` records two Python 3.12 multiprocessing-fork warnings in intentional crash-boundary tests. The covering selection is 120 passed with three warnings, not warning-free. Track dependency/crash-harness compatibility separately; no suppression or production regression is inferred from the fixture repair.
3. **Vite's output-directory notice remains retained.** `.superpowers/sdd/profile-lifecycle-browser-root-verification.md:46` records the outside-project outDir/not-emptied notice. The output directory was created empty/private and no destructive `emptyOutDir` override was used. This is a non-blocking build notice, not evidence of a failed build or a deployment.

## Recommendations

- Resolve Important 1–3 in one coordinated panel/App integration correction, preserving existing passkey, cancellation, nonce, login and artifact boundaries. Important 1 and 2 need a real post-execution page transition and focus regression; Important 3 needs a reachable parent-owned preemption path with keyboard coverage.
- Freeze a new baseline-aware corrective packet, run the affected covering tests and required integrated checks, and obtain review of the correction. The recorded broad suites should not be repeated merely to reconfirm this unchanged v1 snapshot.
- Keep the existing task findings resolved: executed-only public type, retained factor gate, current Save authority, current-versus-obsolete cleanup, stage focus, callback guards and login ownership are present. The focus issue above concerns post-deletion closure/refresh, distinct from the resolved focus-across-operation-stages finding.
- Preserve all three Minor observations in subsequent triage. Retain the separate real rendered/browser, installed capability/SSE, physical passkey/robot, saved-to-disk and full Phase 1 acceptance obligations. No recipient, Resume/recovery, server capability or release decision is introduced by this review.

## Assessment

**Offline increment acceptance: With fixes; not approved at v1.** The client and most ownership seams meet the normative design, but the controller-owned deletion cache/focus boundary and direct preemptive-control reachability remain material gaps. Passing offline suites do not resolve these observed/source-backed requirements.

**Merge/deployment/home-readiness authorization: Not provided.** This review is limited to the initial offline browser workflow. Even after the findings are resolved, it cannot establish real browser rendering, installed availability, physical behavior, successful disk saving or completion of the broader Phase 1 goal.

## Scope, evidence and limits

- Read the normative design, complete plan, all 6,574 lines of the baseline-aware final-v1 packet (including continuation reads after tool truncation), frozen manifest, latest root evidence and four component review reports. Reviewed all 20 packet paths, comprising 18 source/test paths and design/plan; did not substitute the unchanged HEAD-to-HEAD range for the dirty baseline.
- Read-only SHA-256 verification found all 20 current paths match `profile-lifecycle-browser-final-v1-hashes.json` (`files: 20, mismatches: []`). Root's preservation audit records 280 prior dirty paths, 271 unchanged/9 planned overlaps, 10 newly dirty paths, unchanged HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09` and empty index. That broader preservation audit is supplied evidence, not independently recomputed here.
- Read inherited client queue/deadline/raw-response/prepared-retry/signing boundaries to verify the consumed interfaces, App route-read/SSE/control layout, and existing global stacking styles. Outside the packet, inspected `apps/core/src/tuntun_core/api/routes/profiles.py` to confirm exact passkey preparation, token result and executed deletion response; inspected `tests/integration/data_lifecycle/test_export_delete.py:1104` to confirm historical helper subject/audience/memory-ID preservation without new child authority. A targeted source search also located the fixed export filename in the existing service. No broader production-backend audit is claimed.
- Recorded root evidence: full admin Vitest 326/326 in 12 files with no failures/skips/warnings; whole TypeScript and full ESLint exit 0; Vite production build exit 0 into `/private/tmp/tuntun-profile-lifecycle-build.viS2WW`, retaining the notice above. Backend compatibility is 120 passed/3 warnings. Overlapping component runs are not summed. No broad suite was rerun.
- Cross-task obligations actually checked: Task1 result guards/paging/scoped signal are consumed by Task2; Task2 grant/resource identity is carried through real facade transport; Task3 source independence, shared exclusion, session reset, parent invalidation and parent cache generation fencing connect to those interfaces. Controller-owned cache invalidation and direct preemption reachability are the outstanding seams listed above. Real rendered and installed/physical obligations remain unverified by design.
- The one focused diagnostic tested whether executed deletion clears its actual page and restores focus when the subsequent page request is deferred, then resolves empty or rejects. Initial `node` stdin setup attempted a direct installed `esbuild` import and exited 1 with `MODULE_NOT_FOUND` before importing/exercising the component. Parent explicitly authorized one setup-corrected run using installed TypeScript in memory; that run exited 0. Neither attempt wrote a diagnostic file, installed anything, started a listener or used a browser.
- Sole review write: this report via `apply_patch`. Source, Git and live systems were not changed.

### Focused diagnostic command and actual output

Working directory: `apps/admin` under the authoritative worktree. The setup-corrected command was:

```sh
node <<'NODE'
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const dom = new JSDOM('<!doctype html><html><body></body></html>', {url: 'http://localhost/'});
for (const key of ['window', 'document', 'navigator', 'HTMLElement', 'Node', 'MutationObserver']) Object.defineProperty(globalThis, key, {value: dom.window[key], configurable: true});
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const ts = require('typescript');
for (const extension of ['.ts', '.tsx']) require.extensions[extension] = (loaded, filename) => {
  const code = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {compilerOptions: {target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true}, fileName: filename}).outputText;
  loaded._compile(code, filename);
};
const React = require('react');
const {act, render, screen, fireEvent, waitFor, cleanup} = require('@testing-library/react');
const {ProfileLifecyclePanel} = require('./src/profile-lifecycle.tsx');
const page = {next_cursor: null, profiles: [{profile_id: '11111111-1111-4111-8111-111111111111', display_label: 'Synthetic review profile', profile_class: 'adult', active: true, consent_health: 'ok', updated_at: '2026-09-20T00:00:00Z'}]};
const prepared = {code: 'step_up_required', display_text: 'Synthetic prepared review', idempotency_key: '22222222-2222-4222-8222-222222222222', prepared_mutation_id: '33333333-3333-4333-8333-333333333333', required_assurance: 'passkey_verified'};
(async () => {
  for (const outcome of ['empty', 'failure']) {
    let resolvePage, rejectPage;
    const pendingPage = new Promise((resolve, reject) => {resolvePage = resolve; rejectPage = reject;});
    let refreshes = 0;
    const client = {
      isAuthenticated: () => true, sessionRevision: () => 1, subscribeSessionChanges: () => () => {},
      profilePage: () => {refreshes += 1; return pendingPage;},
      mutate: async (_request, stepUp) => {await stepUp(prepared); return {operation_id: prepared.prepared_mutation_id, state: 'executed'};},
      completeStepUp: async () => 'synthetic-grant', downloadOneTime: async () => {throw new Error('unexpected download');},
    };
    render(React.createElement(ProfileLifecyclePanel, {client, initialProfiles: page, actionAuthorityFresh: () => true, exportAvailable: true, deleteAvailable: true, privacyBlocked: false, invalidationSignal: new AbortController().signal, locale: 'en', onBusyChange: () => {}, onMutationComplete: () => {}}));
    const opener = screen.getByRole('button', {name: 'Delete profile'});
    fireEvent.click(opener);
    fireEvent.change(screen.getByLabelText('Type the exact profile label'), {target: {value: page.profiles[0].display_label}});
    fireEvent.click(screen.getByRole('button', {name: 'Prepare profile deletion'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Verify passkey and continue'}));
    await screen.findByText('Profile deletion completed.');
    await waitFor(() => assert.equal(refreshes, 1));
    const pending = {rowRetained: Boolean(screen.queryByText(page.profiles[0].display_label)), deleteEnabled: !opener.disabled, focusedOpener: document.activeElement === opener};
    await act(async () => {if (outcome === 'empty') resolvePage({profiles: [], next_cursor: null}); else rejectPage(new Error('synthetic refresh failure')); await pendingPage.catch(() => {});});
    if (outcome === 'empty') await screen.findByText('No profiles returned by Core.');
    else await screen.findByRole('alert');
    const final = {rowRetained: Boolean(screen.queryByText(page.profiles[0].display_label)), deleteEnabled: Boolean(screen.queryByRole('button', {name: 'Delete profile'}) && !screen.getByRole('button', {name: 'Delete profile'}).disabled), focusedTag: document.activeElement.tagName, headingFocused: document.activeElement === screen.getByRole('heading', {name: 'Profile data'})};
    console.log(JSON.stringify({outcome, pending, final}));
    cleanup();
  }
  dom.window.close();
})().catch(error => {console.error(error); process.exitCode = 1;});
NODE
```

Actual output (exit 0):

```json
{"outcome":"empty","pending":{"rowRetained":true,"deleteEnabled":true,"focusedOpener":false},"final":{"rowRetained":false,"deleteEnabled":false,"focusedTag":"BODY","headingFocused":false}}
{"outcome":"failure","pending":{"rowRetained":true,"deleteEnabled":true,"focusedOpener":false},"final":{"rowRetained":true,"deleteEnabled":true,"focusedTag":"BODY","headingFocused":false}}
```

This diagnostic uses synthetic prepared/result/page promises to isolate the panel's deletion transition. It supplements, and does not replace, the separately reviewed real-client App transport tests. No hit-testing or real rendering result is claimed from JSDOM.
