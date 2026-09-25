# Preserve frozen historical challenges during ordinary cleanup

2026-09-24. Source-only diagnosis using `superpowers:systematic-debugging`; no Python edits/imports/execution, tests, Git, installation, network or cleanup were performed by this agent. **The exact four-line retention predicate below is now applied in source by ROOT; post-fix runtime verification is pending.** This agent reviewed the applied source and corrected test, not a runtime execution.

ROOT reports genuine diagnostic RED `3734f9`: an authenticated frozen challenge disappeared while the registration challenge survived. The earlier `1bd33e` diagnostic incorrectly required retention of an already-consumed, unreferenced challenge and is a test-oracle failure, not the accepted product RED. The corrected `test_owner_lockout_login_retention.py` obtains frozen IDs through the authentic snapshot reader, adds the direct registration reference, and separately proves a newly generated unrelated challenge is pruned after expiry.

## Exact source failure path

The first real replacement login succeeds. ROOT reports a later genuine login after reservation expiry failing with `owner_lockout_member_missing` in historical effects. Source establishes this deletion path:

1. `_create_login_passkey_options` calls `_reserve_webauthn_challenge_slot` in its actual options writer (`services/auth/owner_passkeys.py:219`).
2. `_reserve_webauthn_challenge_slot` (`:1567–1588`) deletes up to 64 expired challenges. Its three existing fences protect only direct `run.registration_challenge_id`, `login_evidence.login_challenge_id` and `qualification.login_challenge_id` references.
3. Prior ordinary login challenges are frozen as `RetirementSnapshot.members` entries with `kind="webauthn_challenges"` and the canonical UUID in `locator`; their only retained links can be inside immutable `members_json` / receipt JSON, not those three direct columns.
4. The later login's authenticated `require_committed_effects_in_uow` iterates every `receipt.after` member and reads the original canonical row (`adapters/sqlcipher/owner_lockout_repositories.py:2545–2546`). Deletion makes the exact-row reader deny. That denial is correct; weakening the historical validator would hide destroyed evidence.

ROOT's corrected diagnostic identifies the disappearing row as an authenticated retired snapshot challenge locator. Its unrelated-expired-challenge control remains in the test for the post-fix run. No other canonical-challenge DELETE site exists in current `apps/core/src/tuntun_core` source. Other ordinary challenge producers also share this same helper; reservation itself uses the separate quota-only helper and must stay cleanup-free.

## Minimal complete replacement

ROOT applied only the additional fourth anti-deletion predicate in `_reserve_webauthn_challenge_slot`, `apps/core/src/tuntun_core/services/auth/owner_passkeys.py`. The complete resulting function is below; existing direct-reference fences, expiry selection, ordering, batch size, quota predicate and helper call remain unchanged.

```python
def _reserve_webauthn_challenge_slot(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    now: datetime,
) -> None:
    now_text = utc_storage(now)
    tx.exec_driver_sql(
        "DELETE FROM webauthn_challenges WHERE id IN "
        "(SELECT challenge.id FROM webauthn_challenges AS challenge "
        "WHERE challenge.expires_at<=? "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_runs AS run "
        "WHERE run.registration_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_login_evidence AS evidence "
        "WHERE evidence.login_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_qualifications AS qualification "
        "WHERE qualification.login_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_retirement_snapshots AS snapshot, "
        "json_each(CAST(snapshot.members_json AS TEXT), '$.members') AS member "
        "WHERE json_extract(member.value, '$.kind')='webauthn_challenges' "
        "AND json_extract(member.value, '$.locator')=challenge.id) "
        "ORDER BY challenge.expires_at LIMIT ?)",
        (now_text, _CHALLENGE_CLEANUP_BATCH),
    )
    _require_webauthn_challenge_slot(tx, household_id=household_id, now=now)
```

## Why the one fence is sufficient and narrow

- `RetirementSnapshot` serializes the full strict object into `members_json`; its array path is exactly `$.members`, not the JSON root. Its members have exact UUID locators for `webauthn_challenges` (`owner_lockout_records.py:340–396`). Casting the canonical BLOB to TEXT avoids depending on SQLite's version-specific JSON-BLOB interpretation.
- Authenticated `parse_receipt_columns` requires `receipt.before` membership to be exactly frozen snapshot membership plus the six known run-owned artifacts (`records.py:1055–1069`); `RetirementReceipt.exact_member_pair` gives `after` the identical locators. The only additional canonical challenge among those six is `run.registration_challenge_id` (`repositories.py:1582–1609`), already protected by the original direct fence. A second receipt-JSON scan is redundant.
- Do not filter snapshots by run phase, expiry, subject or current installation. The immutable historical chain remains necessary after qualification and after the ceremony deadline; the challenge UUID is its exact reference. This retains referenced history, not all expired challenges.
- JSON membership here only **prevents deletion**. It does not authenticate a run, approve login, or issue authority. Authenticated snapshot/receipt validation remains mandatory in the real login path. Do not catch malformed-JSON SQL errors and continue cleanup: they must deny/roll back the options writer.
- Referenced consumed/expired rows do not count toward `_require_webauthn_challenge_slot`'s open, unexpired quota. Unreferenced expired challenges still satisfy the existing bounded cleanup selection. No migration, new table/index, broad retention policy or historical-validator relaxation is proposed.

Source review found no blocker in the applied fence or corrected test: authentic frozen-plus-registration references are the retention oracle, observer originals close before subsequent operations, and an independent newly generated expired challenge remains the pruning control. ROOT's post-fix retention and original delayed second-login runs are pending; no GREEN result is asserted here.
