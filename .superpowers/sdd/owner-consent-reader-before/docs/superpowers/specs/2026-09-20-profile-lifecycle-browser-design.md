# Initial profile lifecycle browser workflow

## Outcome and authority

Implement the real initial owner-console profile export/delete workflow required
by Phase 1 anchor Tasks 25/28 and control-console C19. Use the existing exact-label,
prepared mutation, fresh passkey, profile-reader and one-time-download contracts.
This is an internal UI/integration change under the user's small-design authority.
It does not decide the unanswered same-session Resume versus cross-login recovery
question, authorize external export recipients, or activate an installed console.

The full Phase 1 goal remains broader. Completion of this increment requires an
actual initial export through browser handoff and an actual initial executed-delete
result through cache invalidation, not merely buttons, result validators or mock
success messages. Offline synthetic transport/DOM evidence does not replace real
browser/installed/physical acceptance.

## Source evidence and approach

- `apps/admin/src/app.tsx` omits `downloadOneTime` from `AdminClient`, does not
  provide profiles to Privacy & access, and its generic mutation runner reports
  acceptance before any export delivery. Keep other mutation workflows unchanged.
- `api/owner-console-client.ts` already dispatches both exact generated profile
  operations and uses the accepted one-key preparation/passkey/execution retry.
  Its generic result cast does not validate the actual endpoint response.
- `api/client.ts` already owns bounded authenticated download framing, a separate
  serialized download lane, synchronous response cleanup ownership, and independent
  header/body deadlines. Add scoped cancellation without replacing those mechanisms.
- `api/routes/profiles.py` requires passkey for both operations, publishes the
  exact two-field export token response and an `executed` deletion receipt result.
- The profile export service emits `profile-export.ttbk`,
  `application/octet-stream`, and 1..2,097,152 encrypted artifact bytes. The browser
  must not decrypt it or claim portable recovery-recipient support.
- Production capabilities currently advertise no mutation or event-stream paths.
  Preserve capabilities and existing fresh-authority gating. A synthetic capable
  fixture proves integration, not present installed availability.

Three approaches were considered: extend the generic runner; build a dedicated
initial-flow controller over the existing client; add a new durable recovery
protocol. Select the dedicated controller: it can own exact result, cancellation
and artifact state without changing unrelated mutations or deciding recovery.

## UI and accessibility

Add an independently available Profile data section within Privacy & access. An
unavailable privacy/access source must not hide an otherwise authorized profile
page, though write capabilities/fresh authority still govern its controls.

Reuse current tokens and typography: ink `#17231f`, surface `#f0f4ef`, white panel,
teal `#087566`, marigold `#c8841c`, and destructive kumkum `#a64034`; current
Inter/system body and restrained utility text. No new fonts, imagery, dependency,
animation or global visual redesign. The distinguishing element is the explicit
boundary between creating an encrypted export and handing it to the browser, with
the non-revocable-copy warning adjacent to the action.

Use authorized profile display labels verbatim. Choose a profile and operation,
show its exact label and consequence, require the user to type that label, then
prepare the operation. Never trim, case-fold or Unicode-normalize the draft. Show
the server's exact prepared display text as text, never HTML, before the user
selects Verify passkey and export/delete. Confirmation, pending and outcome states
are separate. No automatic operation retry or download redemption retry exists.

Provide First/Back/Next profile pages so a non-null cursor is not silently ignored.
Retain at most 32 previous cursors, and clear selection/confirmation on page changes.
No profile label, token, key, grant, artifact or cursor goes into browser storage,
URL/history, logs or telemetry. An unavailable page is not an empty household.

English and Hindi messages have matching keys. Dialogs have a labelled heading,
keyboard focus containment, Escape handling and focus restoration to an extant
opener; fall back to the section heading if deletion removed it. Visible status
uses `role=status`; actionable errors use `role=alert`. Preserve 44px targets,
visible focus, current reduced-motion behavior and 320px layout rules. DOM and
keyboard tests are required; actual rendered/browser acceptance stays unclaimed
until authorized and run.

## Client additions (no HTTP/schema change)

1. `profilePage(cursor?: string | null)` follows the existing `backupPage` session
   fence: capture the exact concrete client, perform cursor-only continuation,
   recheck that client/authentication after the await, and validate the exact
   generated profile page. `read("profiles")` delegates to the first page.
   Preserve omitted filters and default limit; do not add `active=true`. Profile
   cursors use their existing opaque Base64URL grammar, not the backup prefix.
2. Both profile mutation branches validate exact endpoint results before returning:
   export has only `one_time_token` (Base64URL 32..512) and integer
   `expires_in_seconds` (1..60); delete has only canonical UUID `operation_id` and
   `state="executed"`. Reject unknown/missing fields, arrays, coerced primitives
   and other states. Keep generated-derived TypeScript types. Other generic
   mutation branches are unchanged. Correct the old dispatch fixtures that use
   `{state:"accepted"}` as an export result or `confirmed` for profile deletion.
3. Add an optional out-of-band `{signal?: AbortSignal}` to
   `downloadOneTime(token, options?)` and
   `downloadArtifact(path, generatedRequestOptions, options?)`. Do not place a
   signal in generated wire options or weaken their closed-key validation.

### Scoped download cancellation

Maintain separate facts for queue admission, transport dispatch, and accepted
response/fresh nonce. Cancellation before dispatch rejects without I/O or auth
clearing. Queued callers can reject promptly, but the internal serialized tail
must remain attached to the actual queued entry until it terminates. A cancelled
queued operation must never start later or permit another body to bypass a live
predecessor. Remove caller signal listeners on every terminal path.

After transport dispatch and before a fresh response nonce is accepted, loopback
authority is uncertain and must be cleared, as existing logout does. Do not keep a
stale nonce merely because a late transport resolves instead of rejecting. After
synchronous accepted-response ownership/fresh nonce, cancellation aborts only that
download and preserves current authority for controls. Preserve late response-body
cleanup, both existing deadlines, download size bounds and logout semantics.

This does not promise every Privacy Shield attempt can complete through a cancelled
header exchange. If authority became uncertain, the existing activation UI must
truthfully remain unconfirmed; no weakened nonce or invented physical protection.

## Dedicated operation controller

The controller owns profile paging, selected target, raw label draft, one operation
identity, pending prepared challenge, a scoped download controller, artifact and
object-URL lifetime. It receives the actual client facade, freshness/capabilities,
locale, parent invalidation epoch, and an affected-view invalidation callback.
Subscribe directly to client session changes; same-facade replacement is not
detectable from a parent prop reference alone. Test the current session revision
and exact operation identity after every await and before any visible publication,
factor release, download, Blob creation or browser handoff.
Recheck current capability/freshness refs before releasing a grant; a closure's
earlier boolean is not current authority. A successful mutation response received
without this operation's actual prepared passkey callback and grant-release
boundary is invalid and cannot start a download or claim deletion.

The flow has these distinct states:

| State/event | Required behavior |
|---|---|
| Confirmation | Exact raw label match; no effect or preparation yet |
| Preparing | Synchronously lock duplicate submission; invoke `mutate` once |
| Prepared review | Require passkey assurance; show exact server confirmation; retain one callback |
| Verifying passkey | Invoke `completeStepUp` once; old/cancelled results cannot release a grant |
| Grant release | Set `executionMayHaveStarted` before resolving the callback |
| Executing | Existing client makes its single same-key/same-body retry; no new key or replay API |
| Delete executed | Accept only validated executed result; invalidate affected cached views |
| Export issued | Accept exact token result; redeem it once immediately with a scoped signal |
| Artifact ready | Validate profile-specific metadata/size; offer explicit Save encrypted copy |
| Browser handoff | User activates download link; say Download requested, check your browser, not Saved |
| Cancel before grant release | Reject pending callback; clear data; may say cancelled before execution |
| Failure/cancel after grant release | Outcome unconfirmed; no rollback/success assertion and no retry |
| Export delivery failure | State that delivery did not complete; export execution may have completed |

The existing error decoder does not expose nested profile pending codes. Do not
infer reconciliation from every 503 or change the error/retry protocol here. A
content-free unconfirmed result is truthful for any ambiguous post-grant failure.

Cancel, navigation, unmount, session replacement/logout, profile page change and
Privacy Shield invocation invalidate local ownership synchronously. Abort the
scoped download, reject an unreleased factor callback, revoke object URLs and clear
draft/artifact references. Suppress and erase late returned byte buffers. These
actions cannot roll back an already sent mutation or revoke an owner-saved copy.

Parent Privacy Shield invocation advances the local epoch before awaiting its
network result. Logout invalidates locally before awaiting remote revocation.
Do not clear remote-revocation authority merely to make the UI disappear. Preserve
existing control behavior and report incomplete activation truthfully.

Only one owner mutation/factor flow may own the UI at a time. Coordinate the
dedicated operation's busy state with the parent's generic mutation gate without
blocking the preemptive Privacy Shield or logout controls. This prevents unrelated
dialogs from acquiring factors concurrently; it does not change server policy.

### Final-review integration clarification

After validated executed deletion, clear the controller-owned profile page,
cursor/history and seed reuse before the fresh first-page request. A pending or
failed refresh must not keep the deleted profile actionable. Restore focus after
React commits closure and page invalidation, using the Profile data heading when
the opener is deleted; no queued stale restoration may steal a new operation's
focus. Ordinary page navigation need not discard its previous page on failure.

Keep the existing global Privacy Shield/logout controls outside the panel, and
provide directly reachable equivalents inside every stage of the modal through an
optional parent-owned `preemptiveControls?: React.ReactNode` slot. App reuses the
same current availability and synchronous invalidation handlers in both locations;
the panel introduces no privacy/auth/network behavior. The focus trap includes the
equivalent controls. Raising the covered rail would not solve keyboard modality,
and removing focus containment would weaken the accepted dialog. This is a small
internal accessibility/integration refinement, not a new product authority choice.

## Browser artifact lifetime

Accept exactly a nonempty `Uint8Array` of at most 2,097,152 bytes, fixed filename
`profile-export.ttbk` and `application/octet-stream`. Check before allocating a
Blob. Do not parse or decrypt ciphertext. Create one Blob URL for the current
operation, clear the original mutable bytes after Blob ownership is established,
and expose it only as a download, never navigation or preview.

Keep the ready link for at most 60 seconds; expiry revokes it and requires an
explicit future operation, never reuses the consumed token. A user click schedules
URL revocation after the browser click task; navigation/privacy/session invalidation
revokes immediately. Creation/click/revocation errors leave no retained URL or
success claim. Browser download initiation is observable; saving to disk is not.
Always display that owner-exported copies cannot be remotely revoked.

## Cache and scope rules

After executed deletion, clear affected profile/memory/backup/approval/audit views
and refresh only visible authorized reads through the existing API. Never delete
the local row optimistically before the executed result. After export issuance,
invalidate approval/audit metadata where cached. No raw exported content is added
to a query cache. An old asynchronous refresh must not repopulate a cleared or
new-session view. Profile paging is controller-owned and resets after deletion.

This slice does not add mutation capabilities/SSE, broaden server readers, change
profile/guardian/body authority, add external recipients, implement CLI handoff,
retain retry handles, or create same-session/cross-login recovery. Those remain
separate full-project work, not silently removed requirements.

## Verification and implementation boundaries

Use only existing offline dependencies and synthetic fixtures. No installs,
listeners/browser sessions, live service/robot/provider/Keychain/installed database,
Git writes or deployment. Preserve the current owner-memory frozen package until
its root gate is accepted, then capture a new dirty baseline before frontend edits.

Independently reviewable implementation responsibilities:

1. Low/high-level client paging, exact profile result checks and scoped download
   cancellation; tests cover every queue/sign/dispatch/header/body/late-response
   phase, fresh nonce preservation versus ambiguity clearing, and unchanged wire
   options and generic download behavior.
2. Dedicated profile lifecycle controller/panel and bounded browser handoff; test
   exact labels (including combining characters), duplicate submission, single
   factor attempt, weaker assurance rejection, cancellation before/after release,
result and artifact validation, one redemption, session/route/privacy races,
   URL/byte cleanup, paging and keyboard behavior.
3. App/i18n/cache integration with independent profile-source availability, local
   invalidation on privacy/logout, shared mutation exclusion and authentic full
   initial flow through the real client with a synthetic transport. Do not accept
   only a fake `mutate` callback as end-to-end coverage.

Run complete admin Vitest, TypeScript, ESLint and production build using existing
runtime entry files. Build output goes to a private temporary directory, not an
installed app. Preserve frontend warnings/failures rather than suppress them.
Backend compatibility selection: `tests/integration/api/test_owner_profile_routes.py`,
`tests/security/test_downloads.py`, `tests/security/test_export_download_cleanup.py`,
and `tests/contract/test_owner_api_openapi.py`. Do not rerun broad backend selections
without a new relevant change or use narrow checks for whole Phase 1 claims.

## Design self-review

The implementation reuses current endpoint authorization and the accepted initial
retry only; no new principal, recipient, replay or installed authority is created.
All accepted outcomes have an exact source; unconfirmed results are not relabelled
as rejection or rollback. Paging, session invalidation and cancellation are part
of the usable workflow, not optional follow-on hardening. Visual language remains
the established product's, and rendered acceptance is explicitly still required.
