# Coordinator/writer source review against qualification audit

2026-09-24. Independent bounded source review of
`owner-lockout-dpop-coordinator-delta.md` against the adopted fresh-key contract,
the repository delta, the audit delta, and the existing concrete writer/lease
sources. No Python source changes, imports, runtime, tests, Git, network, native
or installed operations were performed.

**Verdict: no implementation blocker found in the coordinator draft as written,
provided the coordinated repository and durable-audit reader deltas are applied
together.** This is source review, not runtime validation.

- **Retained observations:** coordinator draft lines 178, 182, 194 and 205 retain
  `verified_at`, `observed`, `final` and `terminal` in the transaction owner.
  `qualify_in_uow` checks `observed >= verified_at` once a run matches; final checks
  require `final >= observed` and `terminal >= final`. Each check also compares
  session authentication time, live idle/absolute expiry and the original proof's
  integer-second iat rule. Transitivity preserves all observed times. Both a newly
  written receipt and an existing authenticated terminal receipt take these final
  checks. The genuine ledger append performs no hidden clock sampling.
- **Current time versus proof time:** `verified_at` remains the verifier and
  nonce/replay observation timestamp, used unchanged for audit `occurred_at`,
  receipt proof/qualification time and run `updated_at`. `now=observed` is the last
  sample held before coordinator awaits; forwarding it through repository/audit
  work is safe because the owner samples `final` after that work, then `terminal`
  after the awaited principal/credential checks. Expiry or regression at either
  later sample rolls back the whole proof writer. No requirement incorrectly
  extends the old consumed login challenge deadline to first DPoP time.
- **Matching and absence:** disabled draft lines 239–244 and 287–301 check both
  actual session-to-reserved-credential reverse mapping and any session login
  evidence before proof writes. Neither check filters on run state, recovery key
  or expiry; schema errors propagate. Enabled lookup delegates to the repository's
  exact session-authority read and authenticated run/login lookup. Pending missing
  evidence, orphan evidence, malformed authority and noncommitted matching states
  deny. Only an actual unrelated session can return `None`; unmatched behavior
  intentionally skips the new qualification-specific final checks, as the draft
  states, while still retaining positive lease custody.
- **One proof writer:** draft lines 245–280 preserve the actual ordinary verifier,
  the one replay INSERT/nonce CAS, and the normal current principal/credential
  checks. The coordinator receives the concrete verification result, the canonical
  public key actually used and the hash of that request's freshly generated next
  nonce. Its repository contract re-reads these exact SQL effects. No second
  verification, proof dialect, token issuance, writer or commit appears.
- **Audit order and readback:** draft lines 118–136 use the shared pure draft
  mapper, append the real event before receipt INSERT/CAS, and pass
  `draft.event_id`. No receipt UUID or ledger receipt UUID enters the audit
  payload. The repository proposal authenticates the actual event before insert
  and through terminal `load_in_uow`; terminal observation returns the original
  receipt without another event. Applying only the coordinator would leave this
  required durable authentication incomplete.
- **Closure, lost reply and cancellation:** draft lines 171–227 bind the concrete
  original before entry and retain the synchronous positive lease through
  `close_original`, terminal release and transaction-outcome inspection. All
  `BaseException` outcomes retain their primary exception. A commit that happened
  before a lost reply or cancellation is not reported as success by this caller;
  its consumed proof is not replayed. A later genuine normal session/proof can
  observe the authenticated terminal receipt. The existing lease's bounded close
  retries and quarantine retain unreleased custody. There is no second original
  or readback transaction in this path.
- **Imports:** the new dependency is owner-passkeys → qualifier → ports/records,
  dpop and pure qualification-audit mapper. None of those imports the owner-passkey
  implementation or SQL adapter. Existing dpop → API owner-auth imports contain
  DTOs/protocols, not the concrete service. The audit mapper uses a commitment
  callable; durable SQL reconstruction uses the existing key material via
  `partial(commit_private, ...)`. No new cycle is present in the source graph read.

Application details still required by the draft: wire the exact optional qualifier
type/factory constructor checks; import `LoopbackDpopVerification`; include the
already factored `require_dpop_iat_freshness` and verifier canonical-key property;
apply the exact repository/ports methods and durable audit branch; compose the
native test qualifier with the same ledger and audit-payload key material as its
factor verifier. These are coordinated implementation dependencies, not additional
design changes or inferred permission gates.
