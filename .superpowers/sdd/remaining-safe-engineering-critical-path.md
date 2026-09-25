# Remaining safe engineering critical path — independent source inventory

2026-09-24. Source-only review of the current recovery handoff, `progress.md`,
authoritative Phase 1 requirements, adopted owner decisions and current source.
Only this report is authored. No imports, Python, tests, collection, lint, Git,
network, installed data, credentials, native operation, robot or VPN action.
Paths below are worktree-relative unless explicitly stated otherwise.

## Decision

**There is authorized unfinished product work outside the cancellation-fixture
lane and outside the unanswered audit-lineage choice. Prioritize the internal
owner-lockout replacement transaction, then its actual ceremony/qualification
connection.** The approved first-owner ceremony is another required source track.
Do not classify these as wholly authority-blocked or repeat their already accepted
installation/browser/local-presence prerequisites.

There is also a smaller current-state owner SSE producer gap worth a bounded
design decision by ROOT. **It is optional parallel exploration, not yet designed
or selected for implementation.** It is genuinely missing product behavior, not another
receipt evidence exercise. It is not a wiring-only patch or a substitute for the
required complete owner/recovery and installed delivery.

The current ledger's accepted receipt result is 138 distinct cases, not the old
73-case checkpoint and not 138+73. This report does not requalify that result.
The separate queued-reserve failure is a pre-receipt subject-capture fixture gap;
ROOT and the budget/privacy lanes already own its diagnosis. Neither that fixture
repair nor new test-count rollups should absorb the independent product lane.

ROOT's selected next independent task is completion of the existing lockout
transaction plan's concrete remaining matrix, then review and bounded source
implementation. This does not introduce another major design decision or release
the draft's code merely because its architecture is already adopted.

## 1. First priority: implement the approved internal owner-lockout transaction

**Missing requirement.** Program assurance O.1.6 requires first-owner passkey,
recovery material and genuine lockout recovery before family enrollment
(`docs/superpowers/specs/2026-08-27-tuntun-program-assurance-delivery-i-s.md:449`).
The approved Option A explicitly permits exact current-owner replacement with
PIN, unused code and physical Mac authentication, atomic old-authority retirement,
and subsequent ordinary login. See
`docs/superpowers/specs/2026-09-23-owner-lockout-authority-proposal.md:3` and the
adopted `2026-09-23-owner-lockout-implementation-design.md:8–63` in that directory.

**Current source gap.** `RecoveryService.consume` still only consumes the existing
factors and commits a restricted recovery grant
(`apps/core/src/tuntun_core/services/auth/recovery.py:96–190`). Normal registration
still requires an existing owner context and passkey-add grant
(`services/auth/owner_passkeys.py:722–756,839–915`, under the same Core source root).
No `owner_lockout` production module, `owner_recovery` WebAuthn challenge producer,
recovery epoch or lockout migration exists in the searched production source.
The migration list currently ends with implemented
`apps/core/migrations/versions/0025_search_operation_subject_binding.py:5–6`.
Therefore the old plan/reconciliation statement that search 0025 is not yet
implemented is stale; it must not remain an artificial blocker.

**Bounded deliverable.** Rebase and finish the existing transaction plan's
indivisible Tasks 1–3: one additive migration; strict authenticated run/receipt
records; every real live-consumer retirement guard; original-target-bound closed
enrollment scope; and one serialized replacement/retirement/CAS/audit writer with
exact-run ambiguous-commit reconciliation. Use the existing canonical
`_insert_webauthn_credential`, which already invokes `close_ownership_in_tx`
atomically (`adapters/sqlcipher/owner_auth_repositories.py:364–409`). Preserve the
original enrollment closure and identity generations, current PIN/unused codes,
other people, completed history and actual factor consumption. A columns-only
patch, unused finalizer or row-marker test is not this deliverable.

**Immediate readiness boundary.** Source authority exists; implementation release
does not yet exist. `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md`
remains explicitly unaccepted. Its reconciliation lists the exact unfinished
consumer, preservation, tampering/capacity, rollback and custody bodies at
`.superpowers/sdd/owner-lockout-transaction-plan-reconciliation.md:113–119`.
Finish those concrete gaps and ROOT's current-source review, then release one
connected implementation. Do not restart a broad design inventory or ask again
whether this already-approved authority is allowed.

**Why independent.** That reconciliation explicitly permits Tasks 1–3 independent
of the pending local-owner/Edge application decision (:6–9). It uses already
accepted installation continuity, canonical credential closure and local
authentication, not search Gate B. New lockout files and narrow existing auth/
action seams can advance alongside test-only search capture work. One owner must
coordinate migration/package/partial-fixture edits and shared bootstrap imports;
ROOT retains exclusive runtime.

**Required next connection, not optional polish.** The finalizer cannot itself
complete recovery. Connect actual required-UV attestation and exact candidate
freezing, a same-UoW `RecoveryService` recorder, the approved local CLI/browser
exchange, late-producer fences, real replacement-passkey login and first genuine
DPoP qualification. Current login and nonce writers already exist at
`services/auth/owner_passkeys.py:213–343`; hook their real transactions, not a
browser checkbox. `ProfileService.create/create_in_uow` at
`services/identity/profiles.py:174–232` and
`EnrollmentService.request/request_in_uow` at
`services/identity/enrollment.py:112–150` currently have no recovery-qualification
guard. Both real family entry paths must consume authenticated qualification
independently. The adopted design already resolves fresh ordinary-login proof
keys versus immutable recovery-workflow keys; do not reopen that choice or strand
the owner after loss of the original recovery tab.

## 2. Smaller independent candidate: a real current-state owner SSE producer

**Missing requirement.** Phase 1 anchor Task 26 requires authenticated live status;
control-console execution C14/C16 requires canonical content-minimized SSE and
truthful overview updates
(`docs/superpowers/plans/2026-08-27-tuntun-phase1-control-console-execution.md:9054–9127,9260–9279`).

**Current source gap.** The secure stream and browser consumer already exist, but
`OwnerStatusPorts.subscribe` defaults to `None`
(`apps/core/src/tuntun_core/api/routes/status.py:67–69`) and its real route rejects
that state (:105–109). `OwnerAppDependencies.status` uses that default
(`api/owner_app.py:32`), while `build_owner_profile_mutation_runtime` returns auth,
reads, mutations and downloads but no status source
(`bootstrap/owner_mutations.py:208–217`). Production-source searches found no
construction of `OwnerStatusPorts(subscribe=...)` or `StatusEventView(...)`.
`RuntimeStatusService.view` is a different snapshot DTO, not an existing event
subscriber (`services/runtime_status.py:27–70`); passing it directly is invalid.

**Bounded candidate, subject to ROOT's minor implementation-plan selection.** Add
the real live-only `overview_changed` event-family source and bind it into the
existing owner application composition, using the existing same-runtime,
owner-authorized Overview reader and actual observed changes. The public kind
already exists (`api/profile_consent_dtos.py:43–56`), and the exact public DTO is
closed (:307–314). The accepted Overview reader already performs current-owner,
scope/time, rollback and post-exit checks
(`adapters/sqlcipher/owner_overview_views.py:154–211`). Reuse those authorities;
do not read global audit history or mint durable receipt authority.

This needs a real bounded subscriber implementation and consumption through
`create_owner_app`, not just a new returned helper. ROOT must specify bounded
queue/coalescing, sequence and per-subscription lifetime, actual-change detection,
safe fixed summaries, revalidation, expiry/disconnect and cancellation cleanup.
No content, private identifier derivation, replay history or successful empty
source should be introduced. Offline acceptance should drive a real owner write,
the real projection, subscriber and existing canonical SSE route—not manually
yield a prepared DTO. Preserve the existing single-session connection limit,
canonical byte cap and event/heartbeat authority checks.

**Limit.** This is a current-projection notification increment, not complete
support for every event kind, a durable event log, installed HTTP acceptance or
historical Search Status. Other required event producers remain work; do not
delete them from scope. This candidate is less execution-ready than item 1's
adopted connected design, but it is not blocked by household audit lineage.

## 3. Required parallel source track: actual first-owner admission ceremony

**Missing requirement and authority.** Option A is explicitly approved for source
design/implementation, with all eight boundaries retained
(`docs/superpowers/specs/2026-09-23-first-owner-admission-proposal.md:3–7,43–80`).
Approved OS-authenticated local control may admit one exact new owner/passkey on
authenticated never-owned installation provenance; ordinary owner registration
cannot do so.

**Current source.** The canonical closure and installer/restore/startup provenance
prerequisites are accepted; do not redispatch them
(`.superpowers/sdd/startup-ownership-root-acceptance.md:1–35`). But
`CurrentOwnerAuthorityRepository.install_in_uow` only installs authority for an
already-existing active owner subject
(`services/identity/current_owner.py:79–130`), ordinary registration requires an
owner session, and ordinary `ProfileService.create` explicitly forbids creating
an owner (`services/identity/profiles.py:174–176`). Installation provenance models
contain intent/ready/fence, not a setup-request or completed recovery-drill record
(`services/identity/installation_ownership.py:17–81`).

**Bounded deliverable.** Implement the real nonce/proof-key-bound setup request,
purpose-separated local admission, actual WebAuthn candidate verification and
atomic household/owner/current-authority/canonical credential/closure writer,
with exact-run reconciliation. Connect source CLI/UI/service callers without
activating the installed listener. Include permanent first-pair closure and
cancellation of all not-yet-activated bootstrap work; preserving only the SQL
credential closure is insufficient. The proposal explicitly preserves already
activated exact pairing. Existing design inputs identify the missing pairing
request/attempt integration; their obsolete migration numbers must be rebased,
not copied (`.superpowers/sdd/first-owner-durable-closure-design-input.md:111–138`).

This track is larger and needs a current complete-code plan before release. It
can advance independently of historical audit disclosure and the search fixture
diagnostic, but shares auth/migration/composition seams with item 1; separate
file ownership or sequence those edits. It must join genuine lockout qualification
before family enrollment is accepted. An unused setup table or fake seeded owner
does not qualify the ceremony.

## Installed composition and the two unavailable reads: precise boundary

The installed application is still health-only and discards layout/settings
(`bootstrap/container.py:4062–4080`). This is a real full-product gap, not evidence
that installed code cannot be developed offline. Existing owner runtime/app
composition is already implemented at `bootstrap/owner_mutations.py:75–148` and
`api/owner_app.py:24–111`; constructing those objects again is not new delivery.

The specific blocker to replacing the installed factory is an **unanswered source
application-boundary choice**, not merely a ban on opening live sockets:
`progress.md:2811–2816` and
`.superpowers/sdd/local-owner-edge-adoption-decision-check.md:3–17`. The current
supervisor hands one app to both loopback and Edge listeners
(`deploy/runtime_control.py:510–518`). Adding owner read-only routes there also
changes the exposure boundary. Do not evade the pending choice with Host-based
dispatch, a second daemon or access to the facade's private inner app. If that
specific source choice is approved, the dependency injection, listener-specific
dispatch, single managed lifecycle and offline composition tests are ordinary
engineering; no separate approval is needed merely because code is missing.

Only `search_status_reader` and `audit_list_reader` are unavailable in the current
19-read builder (`bootstrap/owner_read_views.py:210–211`). Neither is a safe
one-line binding:

- Search Status Task 10 consumes the actual shared sources and approved retained
  audit verifier; Gate B expressly prevents a permanently unavailable no-route
  subset from being called delivered
  (`.superpowers/sdd/search-status-plan-draft.md:33–43,338–348`). The accepted
  same-process receipt completion does not create persisted authentication,
  restart or no-route audit lineage.
- The audit list needs authenticated household history, retained applicable
  versions and legacy handling under the explicitly pending three-choice decision
  (`.superpowers/sdd/owner-audit-lineage-approval-checkpoint.md:3–19`). A verified
  global chain is not requesting-household authorization. Do not manufacture an
  empty successful list or adopt current-owner scope for old global rows.

## Full-goal gates versus first home play

All three source items above advance required Phase 1 work; none substitutes for
complete controlled/no-web search, actual owner/consent/enrollment/persona flows,
installed owner/Edge composition, lifecycle/export/recovery, governed media and
release. Audit-lineage, active-face capture/retention and the recorded installed
source choices remain separate unresolved boundaries; this inventory adopts none.

The already accepted direct CLI guest-PTT composition does **not** require all
owner reads, active face, the long-running owner HTTP service or the staged family
trial before one supervised adult guest turn. Its remaining installed keys/data,
provider/pricing/commissioning, physical input/Stop/playback/cleanup and explicit
real-system authority gates remain; none was inspected here
(`.superpowers/sdd/first-home-playtest-readiness.md:10–55`). Thus owner SSE and
first-owner/recovery source work must not be portrayed as newly invented blockers
to that narrower existing path, nor may that path stand in for full Phase 1.

Full acceptance still requires candidate-valid physical/fault/non-retention and
lifecycle/recovery evidence, two eight-hour soaks, owner 48-hour then second-adult
48-hour trial with reviews and guardian consent before children, and release
acceptance/signing/publication
(`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1962–2034`). Those are
requirements, not an ETA or evidence of an active elapsed run. No completion,
scope reduction, installation, external action or new runtime authorization is
implied by this source inventory.
