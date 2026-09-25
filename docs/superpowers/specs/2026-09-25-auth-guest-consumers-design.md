# Accepted local-auth revocation and guest-consent integration design

2026-09-25. Previous goal turn is PROGRESS: two accepted consumer paths, 24 final focused checks and statics. Full project goal remains active; this is the next independent integration slice.

## Requirements

Preserve three existing real integration cases, without expanding their matrices or replacing successful behavior with family/recovery denial. Local authentication: offline credential provisioning; real open passkey timer-cancel challenge; real unconsumed confirmed timer-create grant; real passkey access-change grant and local admin session; actual transactional action-authority revocation (generation2, profile_revoked); exact credential/challenge/grant/session close timestamps; already-consumed grant denial. Guest consent: actual challenge, haan acceptance, current read, revoke at now+1s, current denial, accepted challenge timestamp, ordered granted/revoked receipt rows and both audit events; no decline consumes challenge, produces denied timestamp and no receipt.

## Choice

Reuse existing accepted identity_base (chosen): exact actual identity/services/factory/keys/clock and current household/owner within current issued-install/custody. This requires only test/import changes. Alternative narrow new runtime would unnecessarily change production composition and still need revocation handlers. Alternative legacy independent fixture repair introduces a different native owner and is outside current execution authority. No public or major design changes. Standing user approval covers small internal adaptations; no approval question or visual companion is needed.

The auth case no longer seeds duplicate owner/household or builds/closes a separate runtime. Real handler may revoke the base fixture's canonical credential too; this is expected same-owner authority closure, not fabricated recovery qualification. Preserve all original local-secret semantics and do not claim WebAuthn/native-authenticator enrollment.

Guest cases seed only original synthetic device/session/presentation data on the existing household, through an observed original. Reuse existing event/session helpers that do not insert the household; use a small shared test helper only if it avoids duplicate context SQL. Same real guest service and signed receipt/audit implementation. Test-controlled presentation rows do not establish signed/attended Reachy disclosure provenance. Shared legacy builder/helper and its ten other callsites remain unchanged; migrating two helper consumers does not eliminate its named full-builder expression.

All async service operations use _canonical_await; explicit originals use owner_original or _canonical_sql. No raw engine accesses, factory construction, test-local close or manual restore/cleanup in migrated nodes. Existing fixture remains sole lifetime owner and finalizer. No fixture or production changes planned.

## Process and evidence

ROOT alone edits Python or executes any Python/import/pytest/mypy/ruff/native. Parallel agents provide disjoint Markdown source proposals and an independent review. Existing linked worktree verified881f97/fa6107/non-submodule40b4cd; preserve dirty state, no Git writes/new worktree/install/network/listeners/installedDB/credentials/nativeauth/VPN/robot/manualcleanup/quarantineclear. Resident agents reused because no close API is available; only ROOT applies code.

Fresh baseline 19225d: existing eight-purpose identity_base case passes2.11s. Targets pre-edit pins4698a1, original whole-file texts stored for exact unaffected-source comparison. Disk9.7GiB8e3a59. Runtime bound: existingvenv,180second process-group supervisor,512MiB floor,max2groups,nativealone,no bytecode/pytestcache,unique/private/tmp/tuntun-auth-guest-consumers.mJZy2I. No live ROOT handles remain at design write.

These are migrations of existing tests, not new production code. Do not run unsafe legacy native owners to manufacture RED. Any actual production bug discovered must first be captured in an accepted failing reproducer, then investigated before a separate repair. Execute only exact reviewed nodes. Focused final regression includes migrated3 plus existing accepted controls; no whole mixed legacy modules. Preserve known warning classes rather than suppressing them.

Self-review: exact requirements map to original source4c5e67/d2e686; context APIs5084f2; no placeholders, unsupported owner, competing runtime or scope expansion. Complete proposed patches and independent source reviews must be fully ROOT-read before application.

