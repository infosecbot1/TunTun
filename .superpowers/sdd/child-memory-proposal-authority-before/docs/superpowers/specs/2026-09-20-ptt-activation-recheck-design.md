# Installed speech activation recheck identity

## Purpose and scope

Unblock the existing supervised guest PTT composition when unchanged, still-current
speech activation evidence is rechecked at a later wall-clock time. The user
authorized small design repairs without approval; this is an internal comparison
correction, not a new authentication or deployment policy. Full Phase 1 and actual
home readiness remain unproven.

## Evidence and approach

Admission reads activation and composition reads it again. Both results include
`observed_at=clock.now()`; `_same_activation` currently compares the entire
dataclass, so a later observation cannot equal the admitted one even when every
authority-bearing field is unchanged. Existing tests cover one read and fixed-time
drift checks, not an unchanged pair re-read with an advancing clock.

Chosen approach: compare authority ID (constant-time), generation, complete policy,
complete STT evidence and complete TTS evidence explicitly. Permit a later or equal
observation, but not a rollback before the admitted observation. Each read still
validates current expiry/issuance boundaries and brackets the atomic pair with two
current policy checks. Never reuse stale evidence or freeze the real clock.

Alternatives: marking the dataclass time field compare=False would affect every
equality use and hide this distinction; normalizing the new observation to the old
one would erase truthful diagnostics. Neither is needed.

## Invariants and acceptance

- Same exact authority at a later in-validity observation passes the existing reader.
- Returned observation is the actual new time, not the admitted time.
- Expiry and changed policy, either complete evidence object, authority ID or
  generation remain rejection cases. Equal timestamps remain valid.
- Backwards observation relative to admission fails closed.
- Cancellation and sanitized public errors are unchanged.
- No public API, schema, provider policy or commissioning guard changes.
- Only the production comparison and focused regression tests change.
- No installs, network, listeners, hardware, Keychain, real DB, secrets, provider
  calls or git mutations. Use existing .venv and synthetic evidence only.
- Preserve all pre-existing dirty work; no commits.

## Verification

Reproduce the advancing-clock failure before implementation. Run the focused unit
suite, adjacent admission/composer/context/resource tests and scoped static checks.
Independent review must approve requirements and code quality. This proves the
comparison repair only, not physical first-play readiness or the complete direct
container rehearsal.
