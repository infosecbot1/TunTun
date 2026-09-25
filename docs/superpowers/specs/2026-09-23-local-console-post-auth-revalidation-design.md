# Revalidate the local console after macOS authentication

Status: adopted minor implementation prerequisite under the user's approved
first-owner Option A and delegated small-design authority. No installed/native
execution, new authentication authority or first-owner completion is approved here.

## Connected defect

MacOSLocalConsoleInspector.observe currently samples account, console, login,
Security/Quartz and remote state before the potentially blocking authentication
prompt. A successful prompt then marks those old observations confirmed, even if
the account/session, lock or remote state changed while the prompt was open.
The concrete inspector already feeds backup local-presence verification via
bootstrap/action_memory.py:363; it is the approved reuse seam for first-owner
native admission. Fix the real adapter, not a parallel test-only observation path.

## Design

Keep the public constructor, observe() signature and LocalConsoleObservation
unchanged. Extract the existing native/injected sampling into one private helper
that returns an immutable private snapshot containing the exact current user,
console user, login session, Security session, GUI session, screen-sharing state
and SSH-presence flag. It validates the same existing field types and platform.
Projection into the existing observation retains current flag/session semantics.

Sample before authentication. Invalid initial local/remote conditions never prompt.
Preserve existing denial behavior when the verifier raises PermissionError or
RuntimeError. After a successful verifier call, sample again without prompting.
Confirm only if the complete before/after snapshots are equal. Return the final
observed flags/session with os_user_confirmed=False when anything changed, even if
the new state happens to be another valid local console. An unavailable/malformed
post-prompt sample denies by its existing exception; never fall back to the old
positive sample. A successful unchanged state returns confirmed=True.

Do not claim this observation remains valid after return or across later awaits.
No snapshot helper is public. Preserve exact explicit native inputs and existing
constructor injection; do not add new providers, receipts, storage, caches, trust
rules, file formats or native dependencies.

## Required proof

- Unchanged valid snapshot: one authentication call, confirmed=True.
- Change current user alone, console user alone, both to a matching new user,
  login session or Security session ID during prompt: confirmed=False.
- Change Security initialized/graphics/remote, GUI on-console/login/locked,
  screen sharing or SSH presence during prompt: confirmed=False and final flags.
- Unavailable or malformed post-auth loader data: no positive observation.
- Initial invalid state never prompts; a denied authentication does not become
  success and does not trigger an unnecessary second sample.
- Existing injected/default-native adapter tests continue to pass with all real
  native calls stubbed. No OS authentication/system observation executes in tests.

## Scope and next first-owner work

Only services/auth/local_presence.py and a new focused unit test file change;
existing native inspector tests provide covering verification. Python3.12,
existing environment, one runtime owner, no Git writes or external effects.
Quartz missing-lock schema qualification, async worker cancellation/context
invalidation, installed-account/request binding, never-owned monotonic witness,
atomic first-owner/first-pair closure, browser proof/CLI and recovery gating remain
separate required portions of the complete approved setup. This repair alone is
not delivery of first-owner onboarding or Phase1.
