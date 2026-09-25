# First-owner admission proposal review — 2026-09-23

Result: READY_FOR_USER_DECISION

Scope: source-only review of the unadopted first-owner admission proposal and
commissioning transaction integration design. No implementation approval is given.
No tests, runtime, statics, network, installed-state, credential, device, VPN or Git
operations were performed. Only this review report was written.

## Findings

No blocking findings for presenting the authority choice to the user.

- Option A explicitly adds a new trust premise: fresh OS-authenticated control of
  the approved installed Mac account, with physical console attendance, may establish
  the first household owner. The tradeoff states that anyone meeting that condition
  before ownership exists could claim it, and identifies account/root compromise as
  outside the ceremony's protection.
- The premise is bounded to a proven never-owned approved installation. Historical
  credentials, deletion, restoration and ambiguous history cannot silently reopen
  admission. Fresh macOS authentication does not become continuing owner authority.
- The resulting passkey is expressly an owner_admin credential. Admission itself
  does not authorize provider access, device commissioning or family enrollment;
  later action-bound passkeys and Reachy physical presence remain required.
- Deployment credential authority is not represented as already approving household
  ownership. Option B explicitly requires a newly defined purpose-separated bridge.
- Existing first-owner registration scope is distinguished from the missing admission
  capability. The UNADOPTED status and final source-only authorization boundary avoid
  claiming that either authority option, implementation or installation was approved.
- Atomic owner/credential creation and permanent bootstrap closure align with the
  integration design. Both preserve an already activated exact pairing and cancel
  unactivated bootstrap authority, without bypassing the first-pair ceremony.
- The final question is actionable: choose OS-authenticated first-owner admission
  or require the installation hardware credential bridge. The surrounding text
  clearly limits this choice to source design/implementation and preserves the
  outstanding installed HTTP/listener hold.

## Deferred detail

Exact schema, authentication freshness/expiry, receipt format and recovery rules
are explicitly downstream of the user's authority choice. Their absence is not
a blocker for this decision proposal and this review does not approve those details.
No named contradiction between the two supplied documents required further source
inspection. No broader source crawl was performed.
