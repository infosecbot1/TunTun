# Final DPoP native-test source review

2026-09-24. Reviewed the applied sources:
`tests/integration/storage/test_owner_lockout_dpop.py`,
`test_owner_lockout_dpop_negatives.py`,
`test_owner_lockout_dpop_unmatched.py`, and
`test_owner_lockout_dpop_audit_commit.py`; also inspected their reused login,
custody, fixture-composition and actual async terminal-release helpers.
Source-only review: no Python/import/runtime/test/lint/Git/network/native/installed
operation or cleanup was performed. ROOT's execution results remain separate evidence.

**Verdict: spec-compliant for this bounded first-DPoP component, with no concrete
oracle, custody or quality blocker found in the applied sources.** Source inventory
is 12 unique cases: 3 positive, 5 negative/boundary, 2 audit/commit, and 2 unmatched
variants. This is not a full-suite, family-writer or installed-readiness conclusion.

- Positive cases use genuine replacement, WebAuthn login and ECDSA DPoP. Spies call
  the real verifier, replay/nonce writer, qualifier and audit append. They compare
  actual in-writer SQL and authenticated committed readback, require exactly one
  proof original and positive lease release, and restrict durable changes to the
  intended tables. The consumed challenge's expiry is tested independently from a
  still-live session. A second genuine login preserves the first receipt/key/JTI,
  login evidence and audit, with no additional qualification event.
- Negative cases distinguish disabled composition before proof effects, genuinely
  missing pending evidence after actual proof effects, original proof aging after
  real qualification, regression behind a retained intermediate time, and actual
  task cancellation after authenticated qualification. Exact exception/effect-stage
  assertions prevent an earlier unrelated denial from passing. Full SQL snapshots
  and actual terminal/native custody checks establish rollback. The evidence-delete
  case targets only its authenticated fixture row and proves schema unchanged.
- The audit case invokes the genuine producer with one valid changed actor, verifies
  the actual stored row and its cryptographic authentication, then requires the
  production reader's owner-link denial and full rollback. It does not fabricate a
  positive receipt, replace the audit reader or bypass an append-only trigger.
- The lost-reply case commits through the real sync writer before raising the same
  retained primary object. It checks exactly one committed/released original and
  lease exit before explicitly allocating an observer. Its durable readback, consumed
  proof replay denial and fresh login after the old absolute session expiry establish
  that the original immutable receipt survives without keeping the winner live.
- The unmatched disabled/enabled variants first perform a genuine ordinary WebAuthn
  login, then a genuine proof. They distinguish the actual raw guard from the real
  authenticated `None` lookup, compare post-CAS/replay SQL before and after commit,
  and leave all recovery tables unchanged. Their pre-baseline public-key replacement
  is confined to the disposable old placeholder fixture credential; it makes no
  registration or installed-credential claim.
- Exit observers collect facts and invoke real lease exit before assertions; tests
  use established original-owning observation helpers and retained custody. They
  introduce no detached native work, manual connection release, schema workaround
  or quarantine clearing.

## Corrected lost-reply oracle

The applied test now retains `original._sync` in the qualifier-return tuple while
the original is active, compares the commit callback's captured object to that
retained `actual_sync` after close, and separately asserts `writer._sync is None`.
This matches `AsyncUnitOfWork._release_terminal_ownership`: the sync object must
already be closed before `_sync` is cleared and terminal ownership is released.
The original proposal's post-close comparison to `writer._sync` was therefore an
incorrect test oracle. ROOT reported the initial audit/commit group `0a4ea0` as
one pass/one failure and corrected lost-reply rerun `14b440` as passing; this source
review confirms the correction is narrow and requires no production change. It must
not be reported as a qualification implementation failure or hidden from result lineage.

No additional implementation changes requested by this review. Final runtime totals,
terminal outputs and final source pins should be taken from ROOT's verified report.
