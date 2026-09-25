# First ordinary DPoP qualification: applied-source review

2026-09-24. Independent bounded review of the actual Python source after ROOT's
initial application, against `owner-lockout-dpop-plan.md`, its test/repository/
audit/coordinator appendices, the prior coordinator review and the adopted
fresh-session-key persistence addendum. This reviewer only read source and wrote
this Markdown. No Python import, test, lint/type command, Git, network, native,
installed or cleanup operation was performed.

## Result

**No concrete correctness blocker found in the reviewed applied source.** The
audited production changes preserve the reviewed contracts; no semantic drift
from the audit/coordinator/repository proposals was found. This result is limited
to source review. ROOT reported that the initial native RED reached its test body
after genuine login and that native positives/type checks were running; this
review does not assert their results.

## Applied-source checks

1. `services/auth/owner_passkeys.py:155–178,429–557` contains the exact optional
   qualifier type and same-factory check, preserves the genuine ordinary DPoP
   verifier and its one replay INSERT/nonce CAS, and passes the concrete
   verification result plus the canonical key actually used. The qualifier never
   accepts a caller-provided run ID or a browser success flag. The returned next
   nonce is the same one whose hash the repository reads back from SQL.

2. `owner_passkeys.py:444–503` allocates exactly one scoped original, binds it
   before native entry, and retains the positive lease through close and explicit
   terminal-release/outcome inspection. It catches `BaseException`, preserves the
   primary exception through the existing bounded close/quarantine mechanism, and
   returns success only after committed, exit-complete, terminal-release-complete
   observations. There is no nested writer, retry, readback writer or early lock
   release. A commit reply failure is propagated even if commit succeeded; the
   already-consumed proof cannot become an idempotent bypass.

3. `owner_passkeys.py:454–484` retains `verified_at`, `observed`, `final` and
   `terminal`. `owner_lockout_qualification.py:62–79,97–101` checks the first
   matched transition from `verified_at` to `observed`; the owner checks both later
   transitions. The inequalities are transitive and every matched final check
   rechecks the unchanged proof iat rule and actual principal's idle/absolute
   expiry. Audit/receipt/run time remains `verified_at`; `now=observed` is used as
   an observation bound inside the awaited coordinator, never as a replacement
   proof timestamp. The final owner samples reject expiry/regression that occurs
   during audit, repository, principal or credential awaits.

4. `owner_passkeys.py:429–438,515–521,1846–1861` keeps the disabled-composition
   guard before proof mutation. It detects any session credential reverse match
   and any retained session login evidence without state/key/expiry filters.
   Missing schema propagates. Enabled discovery in
   `adapters/sqlcipher/owner_lockout_repositories.py:1171–1192,1370–1402` first
   requires the exact actual session-authority row; it authenticates any matching
   run/evidence and rejects orphan or pending missing evidence. A genuinely
   unmatched ordinary proof still performs its original verification and current
   principal/credential checks and creates only its ordinary nonce/replay effects.
   Enabled unmatched behavior deliberately skips the qualification-specific final
   checks while retaining the same positive lease closure.

5. `owner_lockout_repositories.py:1195–1366,1404–1515` reads actual current SQL
   session, credential, authority, post-CAS proof and replay rows, compares their
   complete projections and exact proof token/JTI/key/next-nonce/time links, and
   rechecks current scope plus authenticated historical retirement effects around
   those reads. Login evidence is HMAC-verified and bound to the exact fresh
   session key. The consumed login challenge is reconstructed only to authenticate
   its original snapshot; all actual consumed columns are then compared. Its
   historical expiry is checked at login time, not at first-proof time.

6. `owner_lockout_qualification.py:83–131` appends one real bounded event before
   calling the receipt writer. `owner_lockout_repositories.py:1517–1651` requires
   pending revision 4, builds the receipt from authenticated records and the actual
   verification, authenticates the actual appended audit, inserts the immutable
   13-column sealed row, and CASes the exact old run HMAC/state/revision to 5. It
   then authenticates actual SQL run/receipt/login readback and repeats actual
   proof-state validation in the same original. Any exception before commit leaves
   rollback to that original owner, encompassing audit, receipt, run and proof
   effects.

7. `owner_lockout_qualification_audit.py` uses the agreed bounded canonical payload
   and distinct private-commitment purpose. The event binds run, login session,
   login challenge, fresh key hash, actual JTI hash, recovery generation,
   replacement-evidence commitment and retained proof time. It persists no raw
   token/proof/private key and has no dependency on the subsequently allocated
   qualification receipt UUID. The receipt receives `draft.event_id`, not the
   audit ledger row's receipt UUID.

8. `owner_lockout_repositories.py:2065–2107,3017–3041` authenticates the referenced
   actual SQL event on every qualified-run load, using the shared draft formatter
   and existing `OwnerLockoutFactorVerifier.require_audit`. This covers expected
   draft equality, canonical audit bytes, chain public hash/HMAC and occurred-at
   projection. An HMAC-valid receipt containing a fabricated event ID is no longer
   sufficient. Pure `parse_qualification_columns` remains a record/link parser;
   the durable repository owns the audit read.

9. Historical `load_in_uow` and `require_qualification_in_uow` read the immutable
   winning receipt/login evidence/audit without requiring the winning session to
   remain live or its old replay row to exist. Later real proofs still pass the
   separate current-session SQL checks. A later ordinary login with no pending
   evidence is accepted only after authenticated terminal qualification and only
   when its authenticated time is at least the qualified run time. It receives the
   first receipt without overwriting session/key/JTI/audit. An older pending login
   still has its authenticated evidence and can observe that same terminal result.

10. The new ports mirror implemented signatures. `qualification_columns` preserves
    all 11 semantic columns plus the separately sealed key ID/HMAC, and the existing
    parser predicates remain intact. Imports stay service → ports/records/pure
    audit mapping; the new service/mapping do not import owner-passkeys or SQL
    adapters. No new source-level import cycle was found.

## Runtime boundary

This review does not replace ROOT's genuine native positives, fault rollback,
audit-tamper, clock/expiry, ordinary unmatched, lost-commit-reply or post-session-
expiry historical readback checks. Those outcomes must be reported only from
ROOT's actual bounded execution evidence. Family-writer gates and public/installed
composition remain outside this task; no completion claim about them follows.

## Reviewed source fingerprints

Relative to the linked worktree; SHA-256 observed by read-only shell command after
the source review. Subsequent source edits require ROOT to assess whether these
conclusions remain applicable.

```text
490565356df40418d7668ac1f1b97efd773efba0a2c66867b5bde4735e8aa697  apps/core/src/tuntun_core/services/auth/owner_lockout_qualification.py
2006cb12b3d999b5c0a4e91c79deb853c9da89081ded3ffdb444209d234ee38b  apps/core/src/tuntun_core/services/auth/owner_lockout_qualification_audit.py
e57458a4b8a5a9b4082786997c4a279e0fff1873710eb53029d140c37d58f78c  apps/core/src/tuntun_core/services/auth/owner_passkeys.py
ef3c7c516a35f27dfcd962dae84ed9e09155d7351c4b3ecbef402fcf8ecdf77f  apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py
f39e7e4cc0db3da75c9d3f83b472cf581ed4209953c61deee7669dc7790ad024  apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py
412ac9819819a5670017022aba69ffb5333f360e8efe9b43ddcd8d34aa7d03ee  apps/core/src/tuntun_core/services/auth/owner_lockout_records.py
c6c90ac09b3d559ecb0a8746fcc009d333efdb09afeed59a2d64aa7147ccbacb  apps/core/src/tuntun_core/services/auth/dpop.py
```
