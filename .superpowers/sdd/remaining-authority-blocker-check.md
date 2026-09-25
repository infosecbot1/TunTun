# Remaining authority blocker check — source-only revalidation

2026-09-23. Source/read-only check. No runtime claim or source/test change.

## Answer

**Search receipt/audit lane — YES, it remains authority-blocked; do not fill it
with a source-only completion patch.**  This is not merely a missing writer:

- A failure/interruption mutation is valid only with an `approved_audit` terminal
  source and matching audit receipt (`apps/core/src/tuntun_core/services/search/status_writes.py:944-949`), and final cleanup requires either that source or a receipt (`:1650-1677`).
  The current repository's concrete terminal writer is receipt binding
  (`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:1015-1055`);
  its ordinary active candidate has no terminal source (`:1107-1134`).
- The existing receipt verifier is structural/binding-only (`apps/core/src/tuntun_core/services/search/receipts.py:171-235`).  The integrity test changes one saved HMAC while retaining the structural/financial shape and asserts that verifier still accepts it (`tests/integration/search/test_search_status_receipt_integrity.py:106-144`).  Therefore the already-adopted completion seam cannot safely retire A before admitting B: `workflow.answer` still only calls `finish` (`apps/core/src/tuntun_core/services/search/workflow.py:1338-1346`) and `start_in_uow` still rejects a current row (`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:399-405`).

The needed approvals are the pending authenticated audit lineage/retention and
complete persisted-receipt authentication format/key/history/legacy choices, not
permission to write the absent producer.  This accords with the prior audit
(`.superpowers/sdd/post-timer-gate-failures-audit.md:66-72,99-104`) and its own
implementation brief expressly forbids inventing Gate B (`.superpowers/sdd/search-status-source-writer-interface-brief.md:27-31`).  Once adopted, the real producer is the authenticated decision/failure/interruption source writer, and its consumer is the status bridge/repository terminal mutation above; the existing success producer is `ControlledSearchReceiptStore.record` (`receipts.py:1059-1076`) feeding `bind_receipt_in_uow`.

**Active-face/session lane — NO, there is no remaining snapshot-authority gap;
YES, the connected active-face delivery is still blocked by separate authority
decisions.**

- The design report's proposed snapshot API is implemented: identity-capability
  snapshot/revalidation is present (`apps/core/src/tuntun_core/adapters/reachy/current_session.py:12-18,161-177`) and same-object republish after readiness withdrawal mints a fresh snapshot (`:120-136`).  It is already consumed by the owner Reachy view (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py:145-181`).
- The encrypted, consent-valid template reader is likewise implemented
  (`apps/core/src/tuntun_core/services/identity/enrolled_face_templates.py:132-195`), as is bounded managed decryption/wiping (`apps/core/src/tuntun_core/adapters/identity/face_template_crypto.py:41-91`).
- But authenticated media still supplies the handler only bare binary bytes
  (`apps/core/src/tuntun_core/adapters/reachy/session.py:578-583`), while the
  matcher backend accepts only frames and a model (`apps/core/src/tuntun_core/adapters/identity/face_yunet_sface.py:24-29`).  There is thus no producer of a trusted grant/challenge/receipt-time-bound face attempt.  The installed composition's actual identity consumer remains `_GuestOnlyIdentity` (`apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:506-510,873-881`), so neither reader nor snapshot advances personalization on its own.

The source map correctly identifies the unresolved physical capture/presentation
protocol decision and its closed payload/header/challenge association
(`.superpowers/sdd/active-face-handoff-source-map.md:142-155`), plus the native
worker buffer-retention choice (`:138-141`).  Until those are adopted, no coherent
authorized coordinator can produce the `IdentityDecision` consumed by
`PersonalizedTurnContextProvider` (`apps/core/src/tuntun_core/services/personalized_turn_context.py:164-180`).

## Stale-report corrections

- `active-session-snapshot-design.md` is historical design, not an open snapshot
  task: its “Add” recommendation (`:8-40`) is satisfied by current-session lines
  above.  The active-face map's older statement that this API was absent is stale.
- The active-face map's pre-prerequisite “currently only encrypts” wording
  (`active-face-handoff-source-map.md:68-79`) is stale for the codec, and its
  missing-reader wording (`:61-66`) is stale for the accepted reader.  Its later
  boundary statement is current: matching, trusted admission, and persona handoff
  remain missing (`:168-178`).

Conclusion: these two lanes contain no safe, connected producer-to-delivery work
that can proceed without the listed approvals.  This is a lane assessment only,
not a full-Phase-1 impasse or completion claim.
