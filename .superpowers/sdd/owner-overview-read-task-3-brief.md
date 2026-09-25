# Owner Overview Task 3 brief

Read this first. Task 3 connects the bounded SQL reader to the existing production owner-read builder and signed HTTP flow. Root authorizes disjoint authoring after both production pieces passed review and the shared162-case gate, while Task1 test-only findings I1/I2 are corrected separately. This is not Task1 acceptance. No import/collection of its actively edited snapshot test module; all component findings must close before whole-increment acceptance.

## Global Constraints

- Root has fully read/self-reviewed this plan and `docs/superpowers/specs/2026-09-21-owner-overview-read-design.md` before task-by-task source authorization.
- Workdir: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- No new fields/routes/dependencies/migrations/authority/visibility/retention changes.
- Preserve public Overview counts 0..16, 0..16, 0..128 and active ≤ total, including browser zero acceptance.
- Total means retained household subject rows; active means active/non-revoked. No inactive detail disclosure or deleted-subject reconstruction.
- Consent health is review attention: granted/revoked/missing/not_yet_valid => ok; expired/authority_changed => needs_attention; corrupt/incomplete source => unavailable failure.
- Pending means owner-console prepared operations only. Count coherent unexpired open plus all unresolved external_pending, including old sessions and elapsed preparation expiry; no actionability promise.
- SQL source and both reader auth checks share the same rollback-only UoW. No commits, reconciliation writes, label/draft decryption or live calls.
- Reader checks consent/preparation/session time boundaries after awaited work and full exit. It does not promise an atomic snapshot through the subsequent ordinary route-auth await or HTTP delivery.
- Preserve all accepted work and beforecopies. Use apply_patch; no Git writes, installs, network, browser, listeners, installed database, credentials or process discovery.
- Task 1 selector and Task 2 reader have disjoint file ownership and may be authored in parallel against the fixed transfer interface. Task 2's initial behavioral RED must use only its own minimal unimplemented callable seam, without importing/running Task 1 while that production file is being edited. Task 2 integration tests wait for root's explicit Task 1 production-freeze handshake; any later Task 1 edit requires stopping dependent tests first. Task 3 may be authored against both reviewed/frozen production files during test-only I1/I2 repair, but must not import/collect the actively edited Task1 test file. Any dependent production change requires all handles terminal and a new freeze handshake. Every task still requires behavioral RED/GREEN, self-review and independent Spec/Quality review; parallel authoring is not acceptance.
- Root separately owns the two-file existing TS overview decoder parity change. Require its accepted evidence at integration; do not edit its files here.
- Coordinate `bootstrap/owner_read_views.py` and shared fixture ownership with any concurrent approval-reader increment. Never test actively edited shared files.
- Installed owner-app assembly remains separate unfinished work.

## Task 3: Real builder and connected Overview HTTP

**Files:**

- Modify `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`.
- Modify `tests/unit/api/test_owner_read_composition.py`.
- Modify `tests/integration/storage/test_owner_read_runtime.py`.
- Create `tests/integration/test_owner_overview_http.py`.

**Interfaces:** builder signatures and OverviewReader port remain unchanged; existing route/auth helper unchanged. Only the overview slot changes from unavailable to the new reader.

- [ ] Acquire builder/shared-fixture ownership from root, capture exact beforecopies. New signed HTTP fixture reuses stable actual passkey helpers in `test_production_owner_passkeys.py` and production `_build_container` from `tests/integration/privacy/test_runtime_observation_composition.py`; use the accepted Privacy HTTP fixture recipe as a reference, not an import dependency on its private runtime. Factory, production clock, auth and source bundles must be exact. Keep real ProductionContainer source construction for required Privacy/offline/Reachy bundles, real passkey login + DPoP, private SQLCipher and lease/factory cleanup. Do not invoke lifecycle/native/provider operations.
- [ ] Write RED signed GET `/api/v1/overview` expecting exact five-field response with real owner count, neutral missing-consent health and zero prepared operations; observe existing unavailable 503.
- [ ] Compose the concrete reader:

```python
overview_reader = SqlOwnerOverviewReader(
    household_id=household_id,
    async_uow_factory=async_uow_factory,
    clock=clock,
    authority=service,
    consents=consents,
)
```

  Add the exact import and set `overview_reader=overview_reader.overview` in OwnerReadPorts. Do not change other slots or mutation auth. Unit composition spy captures all five identities and asserts exact reuse. Remove only overview from unavailable inventories: currently lines 526+ in unit composition and 530+ in storage runtime. The storage runtime deliberately retains an invalid FACE consent receipt at its lines257–270, with explicit corrupt-consent503 coverage at695–698. Preserve that fixture and expect real Overview503 there, asserting the port is bound to the concrete reader with exact dependencies rather than the old unavailable placeholder. Do not append replacement receipts to make this intentionally corrupt fixture healthy. The new clean signed HTTP fixture must separately prove actual200/counts. Preserve all other existing assertions.
- [ ] Add connected cases: unauthenticated401; signed real healthy result; revoked/expired consent matrix; total-vs-active without labels; pending open/external interval via real durable workflow; cross-household exclusion; malformed/overflow source503 with no details; ordinary terminal auth revocation401; source failure no partial result. Existing route serialization returns exactly the unchanged DTO. Prove request nonce writes still work while reader UoWs roll back. No route fake or dict-success substitute.
- [ ] Run `.venv/bin/pytest tests/integration/test_owner_overview_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py -q`; then scoped Ruff/check-format over the four Task 3 files and `.venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`.
- [ ] Self-review and independent Spec/Quality gate. Report source/offline completion only after whole-increment review; installed assembly remains separate.


## Root handoff and report contract

- Own only the four files listed above and `.superpowers/sdd/owner-overview-read-task-3-report.md`. No other source, UI, schema, dependency or design edits. Raise a concrete mismatch before broadening scope.
- Exact existing-file before-images are retained at `.superpowers/sdd/owner-overview-read-before/<repository-relative path>`. Root verified them before dispatch: builder `16fff600668aaf6994745ef715e325076bfa5a1d05a9209740cf3765ade81366`; unit `87bcfa91f04d10e3ae261eec7c0194a3a7dbad2760fd8c0108cc4a6f4b673d01`; runtime `3d58dbd5d9d038df1745aa8886028740998840f19e6dfc416d9ccb2007bbab03`. New HTTP test path was absent at baseline; verify absence before creation.
- Reuse actual fixture concepts from `tests/integration/test_owner_privacy_http.py`, not its private runtime import. Do not call installed/native/provider/Reachy lifecycle operations or create a listener. Fixture cleanup must release exactly its Core lease and factory even on failure, preserving the primary exception and reporting secondary cleanup errors.
- Any task/event/lock fixture owns its handles inside a protecting try/finally; deterministic gates, release/cancel/join only owned handles. No OS process discovery/kill, sleeps, repeated success runs, timeout loosening or environmental operations.
- Record exact behavioral RED command/output before builder change, GREEN commands/output, scope/static results, warnings, self-review and final hashes in the report. No Git writes/commits. Freeze all four paths and confirm every tool handle terminal before returning DONE or DONE_WITH_CONCERNS.
- Root and independent reviewer verify after your report. Passing offline tests is not installed or home acceptance.
