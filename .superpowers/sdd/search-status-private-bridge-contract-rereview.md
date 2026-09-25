# Search Status private bridge — independent contract rereview

2026-09-23. SOURCE-ONLY, report-only. No Python, Node, imports, SQL, runtime,
tests, installation, external access, Git writes, worktrees or child agents.
The separate repository implementer remains the sole runtime owner. The
original findings report is retained unchanged.

Reviewed final execution-contract SHA-256:
`ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f`.
Root adjudication SHA-256:
`c6deab2ec244f33bfae14fd047eea94d38b8873f262fe45363c193d0ce57abf4`.
Original independent findings report SHA-256:
`203202b99c6dc5faab047a5bad0b993d25e7f0637ecf13ec9a51b0064a5905f8`.

## Verdict

**C0 / I0 / M0. I1, I2 and M1 CLOSED at source-contract level.**
Spec alignment: PASS. Bounded executable contract: PASS for the stated staged
body-bridge scope and explicitly deferred lifecycle integration prerequisites.
No implementation correctness, passing runtime gate, producer coverage,
production readiness or full Task 3 completion is asserted.

Read the complete corrected 729-line contract, the complete root adjudication,
and §8's finding mapping. Rechecked the governing accepted §10.3 terminal
preservation/cause rules and actual IdentityMutationCoordinator source. The
previous source review and accepted transaction-outcome contract remain the
baseline; no UoW/facade change is requested.

## Closure evidence

**I1 — CLOSED.** Contract :490–506 separates the authorized outer loop owner's
scope/fence/drain from the subsequent mutation UoW. Prior terminal exit and
acknowledgment precede new entry; unknown/incomplete outcomes stay pending.
It explicitly forbids waiting on the old transaction while holding the new
writer transaction, worker loop checks, or committing another owner's UoW.
Authorization and exact source/current/index identities are revalidated in the
mutation transaction; primitive descriptor reads do not become public authority.

The consent correction at :515–530 identifies the actual coordinated outer
path and treats its refactor as required future integration. Actual
`services/identity/consent.py:1166–1179` routes revoke through `_run`, opens the
scope at :1176, consumes authentication at :1177, invokes the operation and
commits. The contract correctly does not reinterpret command IDs or that
in-UoW authentication as pre-entry cancellation authority. Unprepared entered
helpers must reject. Ordinary/privacy/profile sites preserve their genuine
owners and atomic effects. The body slice still rejects these unavailable
variants (:552–560); future ordering, consent, drift and unknown tests are
separately identified (:640–658). No existing-code deadlock is claimed.

**I2 — CLOSED.** Permit fields :76–84 capture the bounded actual causes and
generation. Worker claim validates them and the selected event atomically
(:241–248, :371–380). New pre-claim causes invalidate the old unclaimed token;
the bound original must settle before a distinct owned event. Duplicate close
requests do not create generations (:357–369).

Post-claim handling :382–402 resolves the originally admitted transaction,
preserves a known committed terminal result, and acknowledges newly relevant
causes through the accepted terminal-preserving close_requested edge. Candidate
recording and acknowledgment keep the successful claim's saved generation;
they do not incorrectly reject its committed result against later causes.
Rollback selects from the unchanged cursor/current causes; unknown stays
unresolved. This fits accepted blueprint :1005–1012 and :1018–1041, including
failed→failed preservation, and introduces no failed→interrupted rewrite.
Finish requires acknowledged generation and successful scopes immediately
before synchronous finish/sealing (:434–443). Separate pre/post-claim TDD cases
cover same-bucket error→cancel, wide scopes, rollback, unknown and receipt
preservation (:605–622), explicitly without fabricating Gate B evidence.

**M1 — CLOSED.** Contract :141–146 names the private non-owning
finish_owner_ref; :260–264 and :458–467 require exact current-task identity for
completion binding/acknowledgment/retry, preserve original-UoW recovery affinity,
and clear the witness on completion/removal/retirement. Dead or different tasks
cannot take over via permit possession. Strong active body authority is cleared
without creating a new task, lease or owner. Wrong-task, same-owner rollback
retry, dead-witness and cleanup cases are specified at :623–629.

## No new contradiction found in this correction

Original source identity/worker transaction-ID binding, single outstanding
attempt, before-write claim, candidate capture, original terminal-exit
acknowledgment, replacement fencing and result-boundary restrictions remain
unchanged. §8 accurately maps the corrections; it does not claim its own
independent acceptance.

The root's factual correction at :662–666 is supported by current source:
`adapters/sqlcipher/search_status_repository.py` now has installation and read
entry points (`install_legacy_index_in_uow` and `select_in_uow`); the bridge's
start/transition/bind/removal/completion mutation API is still absent. This is
a source-surface check only, not a review of that parallel implementation.

Mandatory constructor threading, actual writer/workflow/composition awaits,
and upgrades to existing workflow fixtures remain explicit prerequisites
(:667–691). The intermediate package is still staged and nondeployable, with
no optional status bypass or test-only proof in production. Gate B and the
distinct actual lifecycle/restart plumbing remain unresolved dependencies.
No runtime tests are necessary to verify this document-only correction;
behavioral RED/GREEN and implementation review remain required on source release.
