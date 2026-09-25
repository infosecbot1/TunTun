# Already-cancelled owned context cleanup contract

Full installed rehearsal provider failure exposed this independently of prompt
failure: sessions.cancel durably changes same owned active context to cancelled,
sets closed_at and clears manager/active flags; later managed cleanup calls
close_context which returnsFalse because terminal. Managed runtime requiresTrue
and incorrectly raises context cleanup incomplete despite successful cancellation.
Task2 observed original delegates and real SQL, registry released. No foreign row.

Ownership authorized after root reviews your proposed minimal design:
- apps/core/src/tuntun_core/bootstrap/live_voice.py (existing dirty; exact beforecopy
  installed-ptt-live-voice-before.py must hash7d0c30123d7f3e105a2f66cf383a1a6f17ac7749661841e35ab0a1416e0c44e7)
- New tests/integration/test_guest_cancelled_context_cleanup.py
- .superpowers/sdd/installed-ptt-cancel-close-report.md

First inspect source/tests and send root a short proposed design before source
edits. Prefer a minimal owned successful-terminalization acknowledgment (exact
state proof) so first context close after successful cancel can report completion,
while repeated close stillFalse. Do not equate _terminal alone with success: it
is set after durable/manager failures too. Do not relax managed _cleanup's strict
True requirement or introduce permissive fallback/type-specific bypass.
Preserve never-opened/foreign/stale/missing rows, unfinished safety, failed commit,
manager end failure, internal/control/caller cancellation precedence. Only a fully
successful owned terminalization can be acknowledged; no later SQL writes when
acknowledging. Keep failed/open cleanup semantics and existing tests untouched.

Write real-SQLCipher/real SessionManager/managed cleanup RED regression before
implementation; test normal owned cancellation followed by managed cleanup,
idempotent repeated close, and representative failure/foreign negative cases.
Reuse existing fixtures/real authorities. No fabricated successful receipt or
whole turn. Distinguish fail-closed terminal from proof of completed cleanup.
No new public architecture/schema/dependency or major design change is authorized.
If such expansion is needed, report instead of implementing.

Use existing .venv only; no installs/network/listeners/process/real storage/keys/
Keychain/provider/hardware/git writes. Do not touch other agent files or any other
154 baseline file. Preserve exact prior live_voice edits. Notify root when ready,
run focused+adjacent live voice/guest lifecycle/managed cleanup tests and statics,
freeze and provide report/hashes for independent review. User permits small fixes.

## Root-approved design
Use cancel-only private _cancel_cleanup_pending flag initiallyFalse. Set only
after owned cancel and _terminalize_after_manager complete successfully, with
_opened_once and no active owned context turn. Any safety/commit/manager end or
primary/internal control cancellation must raise before flag publication.
Terminal close_context consumes pending flag once and returnsTrue without SQL or
manager effects; later callsFalse. Normal close/abort/failed-open/finish semantics
remain unchanged. This narrow internal acknowledgment is approved; no new public
API or generic terminal-is-success shortcut. Implementer confirmed beforecopy hash.
