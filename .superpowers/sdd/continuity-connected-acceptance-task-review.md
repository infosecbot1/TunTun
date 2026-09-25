# Connected installation continuity acceptance — independent source/spec/quality review

## Review basis and frozen comparison

This was a source-only review of the exact three-path task delta against the saved
dispatch beforeimages, the complete connected-acceptance plan, its ROOT source
audit and preflight, the governing installation-continuity specification and main
Task 6, and the accepted startup, target-binding, fresh-Mac, and canonical
credential prerequisites. I did not run Python, pytest, Ruff, formatters, native
code, installed paths, credentials, network operations, or Git writes.

The saved beforeimage hashes match their two files. The final three source hashes
match `continuity-connected-acceptance-task-final.sha256` exactly, and HEAD remains
`f779ee813929fdcf142d4adc681d2704c83f3a09`. The frozen review diff contains only
the new connected test file and the requested marker assertions/imports in the two
existing tests; no production, packaging, prerequisite, or accepted-report source
is part of the implementation delta.

## Spec compliance

The connected source itself is aligned with the bounded plan:

- `_produce` consumes the accepted genuine issued-install fixture through
  `_prepare` and the registered `_dispatch`, then requires the public readiness
  reader to return that exact intent before any snapshot
  (`test_installation_ownership_connected_acceptance.py:85-90`). No owner seed or
  `fixture_intent` substitutes for producer authority.
- Direct and managed cases invoke the real CLI/switcher, change the live probe away
  from the snapshot value, require a restore fence, bind SQL `closure_id` to the
  fence operation, preserve exact producer scope JSON/hash, prove the backup
  remains eligible and byte-identical, preserve both external witnesses, and
  require the public reader to deny
  (`test_installation_ownership_connected_acceptance.py:138-164,168-211`). The
  managed case also retires the holder, closes its factory/engine, and restores the
  publisher-lease count.
- Fresh recovery uses the real archive reader, stager, factor verifier, switcher,
  `RecoveryBootstrap.stage`, and `StagedRestore.activate`. Its producer key and
  recovery HMAC/root/archive keys are mutually consistent. Installed context and
  signing are forbidden throughout stage/activate; the fresh target has no
  `intent.json` or `ready.json`; its restored probe, SQL closure identity, and
  producer scope are observed; the source snapshot/witnesses remain unchanged;
  journal/inventory/lock cleanup is checked; and the later public read is forced to
  reject before a positive-record read or verification
  (`test_installation_ownership_connected_acceptance.py:250-391`).
- Runtime uninstall stays behind `_connect_installer`'s temporary `ConnectedOps`
  / `FakeOps` seam, forbids any later subprocess, removes the temporary runtime,
  and preserves byte-exact positive witnesses plus the public positive read
  (`test_installation_ownership_connected_acceptance.py:394-424`).
- The passkey test retains its real bound revocation, grant-consumption, credential
  version, session/proof revocation, and replay-denial assertions, while treating
  `closed.json` only as an external negative byte sentinel
  (`test_production_owner_passkeys.py:3030-3146`). Its selected runtime node passed.

These connected tests make post-return observations. Marker-before-publication and
native-terminal retirement timing remain inherited from the separately accepted
direct/managed/fresh source and fault matrices; this delta does not independently
re-prove or upgrade those timing guarantees. The separately accepted 142-case
canonical credential slice supplies existing-owner same-UoW closure. Nothing here
claims first-owner ceremony, installed/home readiness, recovery qualification, or
full Phase 1 completion.

The required profile-deletion preservation outcome is not demonstrated because the
existing real deletion workflow fails before reaching its final marker assertions.
That is a blocking acceptance gap, detailed below.

## Strengths

- The new tests observe real database publication through a changed probe rather
  than accepting callbacks or receipts as success.
- Exact producer identity is checked after every restore through both canonical
  scope bytes/hash and closure identity, while portable snapshots remain eligible
  and external witnesses remain immutable.
- Fresh recovery cleanly separates no-installed-authority execution from the inert
  post-return context needed only to reach marker-first public denial.
- Resource ownership is explicit: managed factory/engine and publisher leases,
  fresh journal/inventory/recovery lock, SQL handles, and uninstall subprocess
  confinement all have concrete assertions.
- The two existing-test deltas preserve their original authorization and effect
  assertions; the ownership marker is never used as positive authority.

## Issues

### Critical (Must Fix)

None in the three-path continuity source delta.

### Important (Should Fix)

1. **Required profile-deletion preservation gate cannot reach the marker check.**
   - Files: `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py:842,868-870`; `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2963-2968`; `apps/core/src/tuntun_core/services/identity/subject_revocation.py:348-386,502-521`; `apps/core/src/tuntun_core/services/search/route_authorization.py:1140-1163`.
   - The accepted profile-specific coordinator first finalizes and destroys the target's
     search evidence and proves it absent, then the generic subject-revocation
     cascade invokes the ordinary search invalidator again. The newer ordinary
     invalidator requires globally complete SearchStatus coverage before selecting
     any routes. A migrated database honestly begins with incomplete coverage, so
     the duplicate generic call raises `search_route_cleanup_integrity` even after
     the stronger profile-specific owner completed in the same transaction.
   - This is not caused by `fence_installation`: the marker setup only publishes
     `ownership-continuity/closed.json` and performs no SQL/search access. ROOT ran
     the SHA-verified saved pre-marker test function itself and reproduced the same
     failure (`continuity-connected-acceptance-root-diagnostic-terminal.json`,
     `verified-beforeimage-profile-delete-diagnostic`, terminal `cc7e5f`, 1 failed).
   - Why it matters: the actual deletion workflow does not complete and the new
     afterimage assertions never run, so installation-continuity acceptance cannot
     claim preservation across profile deletion.
   - Required direction: separately repair the production composition under the
     adopted profile-dependent retention/removal semantics. The actual lifecycle
     authority that can fence issued producer permits and drain a claimed mutation
     is **not** adopted or implemented: session-row revocation is not that owner,
     and the existing `_OperationHandoff` owner is workflow-local. That major
     contract must be approved before implementation. Once it exists, carry its
     result through an opaque exact-transaction/subject-bound completion seam,
     preserve finalizer-first ordering and the generic complete-coverage guard,
     and do not use a boolean skip, delete the fixture route, or mark global
     coverage complete.

### Minor (Nice to Have)

- The original worker terminal JSON contains only its four individual connected
  nodes and failing two-node selection, while its report transcribes/normalizes
  additional results. ROOT has since replaced that historical evidence gap with
  fresh raw bounded artifacts for the current exact eight-node selection (seven
  pass, the same deletion node fails), exact three-path Ruff and format checks,
  and exact three-path hash verification in
  `continuity-connected-acceptance-root-diagnostic*.json`. The fresh evidence
  authenticates the current results but does not green or bypass the deletion
  failure.
- The inherited LangChain pending-deprecation warning remains visible in each
  pytest process. It is not introduced by this delta and should remain a separate
  dependency/whole-branch follow-up rather than be suppressed here.

## Recommendations

- Resolve the profile-search/SearchStatus composition conflict under a separate
  production plan, with exact source/index/current deletion, producer drain,
  rollback, replay, complete/incomplete coverage, and forged/stale completion
  tests.
- After the production repair, rerun the exact profile-deletion and passkey pair,
  exact eight-node connected selection, unchanged package/head assertions, and
  exact three-path static checks under the bounded wrapper, retaining raw returned
  evidence.
- Re-run this independent review against the repaired production delta and the
  unchanged continuity hashes; do not broaden the continuity test files to hide
  the production failure.

## Assessment

**Ready to merge?** No.

**Approval:** HELD.

**Reasoning:** The three-path continuity implementation is source/spec aligned and
the fresh ROOT gate proves seven of eight current selected cases plus the exact
three-path static/hash checks. The required real profile-deletion workflow still
fails independently of the marker delta and never proves marker preservation. A
separately scoped production composition repair, fresh post-repair bounded
evidence, and follow-up review are required before acceptance.
