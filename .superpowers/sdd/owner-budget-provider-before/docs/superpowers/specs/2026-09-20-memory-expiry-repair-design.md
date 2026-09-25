# Memory proposal expiry repair

## Purpose and authority

Repair two demonstrated writer defects in the existing composed
`LocalMemoryProposalService`: approving a replacement erases a finite deadline,
and approving a new episodic memory omits the accepted 180-day default. The
private SQLCipher reproduction is recorded in
`.superpowers/sdd/memory-retention-reproduction.md`.

The anchor design sections 10.1 and 11.3 already specify episodic retention of
180 days unless explicitly changed, and prohibit silent extension. The current
proposal/decision contract carries content edits, not a retention change. The
user authorized small implementation/design corrections without another pause.
This repair introduces no new retention policy or owner authority.

## Approach

Keep lifecycle decisions in the writer, not in a reader that would invent expiry
facts. For a create whose finally approved content is episodic, obtain the expiry
from `default_memory_lifecycle` using the actual approval/creation timestamp.
Other create kinds retain their current expiry behavior in this bounded repair.

For replacement, preserve the exact existing nullable deadline in the same
serialized SQLCipher transaction that verifies target household, subject and
version and updates the content. Add a private keyword option to the existing
replacement helper, defaulting to its current explicit-value behavior; the
proposal service opts into preservation. Direct `SqlMemoryRepository.replace`
continues to honor an explicitly supplied `ApprovedMemory.valid_until`, including
`None`. No additional transaction, body decode, external I/O or read-then-write
race is introduced.

Alternatives considered: a reader-derived default would lie about persistence
and would not repair retrieval; changing all repository replacement semantics
would remove the existing explicit lifecycle interface. The proposal-specific
option repairs the real caller while preserving that interface.

## Required behavior

- An ordinary or edit-approved replacement preserves future, already-expired and
  null deadlines, including a change of content kind. It does not restart a
  retention clock or reinterpret historical nulls as accidental versus pinned.
- New episodic creates expire 180 days after approval, not event occurrence,
  proposal staging or process time. Edited content determines the resulting kind.
- Expired records remain excluded by existing production memory-query policy
  after replacement; equality with the deadline counts as expired.
- Invalid scope, stale version, deleted target or invalid authorization still
  fails closed and does not commit a memory change or approved proposal state.
- The direct repository's explicit finite/null expiry behavior remains intact.
- No schema, contract, dependency, reader, UI, default annual-review persistence,
  working-session lifecycle, maintenance-worker, historical backfill or pinning
  interface is added. Missing review dates remain missing, not fabricated.
- No installs, git writes, live listeners, subprocess app tests, installed data,
  Keychain, provider, VPN, recording or robot access. Tests use private synthetic
  SQLCipher databases and test keys only. Preserve prior dirty work.

## Verification

Permanent regressions exercise public stage/decide with the real action-parameter
verifier and private SQLCipher. Cover ordinary/edit approvals, future/past/null
expiry, changed kind, delayed approval, edit-to/from episodic, explicit repository
updates and rejected/mismatched decisions. Inspect both the durable row and the
public query at the boundary. Run the existing memory, retention, proposal-fuzz,
approval and composed-runtime regression tests after inspecting their fixtures.
Independent task and integrated reviews plus a root-run final test batch gate
acceptance. Offline acceptance is not installed/home-play readiness.
