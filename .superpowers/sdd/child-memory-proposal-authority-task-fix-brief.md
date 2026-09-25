# Task 1 review fix — complete findings wave

Work in the current authoritative linked worktree. Read the bounded design:
docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md.
Read the complete independent report:
.superpowers/sdd/child-memory-proposal-authority-task-1-review.md.
The root checked the named source/tests and confirmed both Important findings.
No new product policy or broader child approval/read feature is authorized.

## Ownership and constraints

Only edit:

- apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
- tests/integration/memory/test_child_memory_proposal_authority.py
- tests/integration/storage/test_child_memory_proposal_authority_migration.py
- append your fix evidence to .superpowers/sdd/child-memory-proposal-authority-task-1-report.md

If an actual additional source fix is required, report why before expanding.
Preserve all prior dirty work and accepted expiry behavior. Use apply_patch.
No Git writes, install/download/dependency changes, live apps/listeners/browser
subprocess tests, installed DB/Keychain/credentials, provider, SSH, robot,
recording or VPN access. Private synthetic SQLCipher/in-process tests only.
Do not edit the separately reviewed packaging files or unit helper tests.

## Finding 1: class membership, not class-equality policy

`_require_current_stored_child_authority` currently excludes only capture time
and commitment before comparing stored/current snapshots, thereby requiring
historical K2/N1 class equality. The design explicitly excludes that new policy.

First add a failing real-composition retry regression for each allowed class
transition with all genuine authority generations/guardian/consent unchanged.
Prove current receipt is still valid, retry reaches this comparator, and original
proposal and authority rows remain exactly unchanged (including original class,
capture time and commitment). Record RED before changing production.

Continue verifying the original class through the original signed envelope.
Exclude child_profile_class only from the comparison of historical versus
currently eligible authority; retain current K2/N1 membership checks.
Also prove tampering with stored historical class without its authentic
commitment fails. No synthetic grant or child approval success path.

## Finding 2: complete specified boundary evidence

Add the following focused real-composition integration tests using the existing
production builder, real ConsentService verification and typed HMAC-valid receipts.
New consent replacement must traverse the actual consent service, not a fake
current-consent port. Fixture-only external/credential boundaries remain synthetic.

1. Successful unchanged idempotent retry: advance capture clock within draft
   validity and prove byte-for-byte proposal/authority preservation.
2. New currently valid replacement consent via the real consent service:
   establish that it passes current consent validation, then show old-proposal
   retry fails at exact captured receipt comparison with both rows unchanged.
3. Isolated child authority-generation change with otherwise valid consent;
   do not change guardian generation in the same case.
4. Guardian-ID/relationship replacement with an independently valid current
   consent, so failure reaches the frozen-authority comparison instead of
   merely failing the earlier current-consent check. Include current guardian
   wrong-household/ineligible cases required by the original design as targeted
   staging negatives.
5. Child replacement staging with a real mapped draft adapted into a strictly
   validated internal replacement: matching target succeeds; missing/deleted/
   wrong-child/wrong-household/stale-version targets deny before body access or
   new rows. For all failed attempts assert exact target/proposal/authority
   preservation. Raw SQL target rows must be explicitly legacy fixture setup,
   never represented as successfully approved child memory.
6. Exercise the actual production authority parser inside run_sync, serialize its
   validated envelope to immutable JSON inside that worker, and strictly reconstruct
   the typed envelope after the UoW closes. Verify exact values, immutability and
   HMAC, plus the actual staging result's detached typed-data boundary. The raw
   internal BaseModel is intentionally not an accepted worker result: production
   consumes it inside stage_in_tx and returns the registered MemoryProposal.
   Do not broaden repository_facade, expose a public wire DTO, or add an unused
   production reader just for this test. Do not substitute a mutable test-only
   dictionary for the production parser. Report these boundary limits explicitly.
7. Positive stage asserts no record AND no approval authentication grants added.
8. Add an exception raised after both inserts in the caller UoW and verify
   automatic rollback preserves no proposal/authority rows. Existing explicit
   rollback case may remain, but is not the exception-path proof.
9. Upgrade preservation seeds both adult and legacy-child records/proposals
   as applicable and compares their entire before/after row values, not only a
   subject ID; no inferred authority rows. Keep empty/populated downgrade tests.
10. Reproduce and close the discovered retry bypass when the current subject has
    become an adult: an existing child-captured proposal must still require current
    child eligibility and its frozen authority rather than take the ordinary adult
    retry path. Preserve ordinary adult proposals without child authority, and
    assert complete row preservation on denial.

Credential-boundary synthetic consumed AuthContext values are permitted only for
consent fixture setup. Use the actual ConsentService.grant, parameter HMAC, receipt
signing, persistence and currentness verification. This does not verify WebAuthn or
grant consumption and must not fabricate a child-memory approval or allow path.

Use strict model reconstruction for altered valid test drafts where possible.
Each denial should reach the intended authority boundary, not pass because a
fixture fails a different earlier check. For key retry cases explicitly prove the
replacement/current receipt was accepted by the actual current consent verifier.
Do not weaken existing tests or broaden production semantics to accommodate fixtures.

## Verification and handoff

Record focused RED for the real class transition defect. Run focused amended
tests while iterating, then:

```sh
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/storage/test_child_memory_proposal_authority_migration.py tests/integration/memory/test_sql_memory.py tests/unit/memory/test_child_authority.py --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/storage/test_child_memory_proposal_authority_migration.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/storage/test_child_memory_proposal_authority_migration.py
.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
```

Append exact RED/GREEN commands/results, changed paths, boundary coverage and any
remaining concern to Task1 report. Inherited LangChain warning and existing mypy
override note are known baseline; do not claim pristine output.
Return concise status, test summary, source-freeze confirmation and report path.
Root will generate a new baseline-relative package and rerequest task review.
