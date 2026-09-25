# Task4B independent spec and quality review

Spec verdict: **ChangesRequired (verification gap I1)**; inspected production behavior follows the scoped brief.
Quality verdict: **ChangesRequired (I1)**. No Critical finding or demonstrated production defect.

## Important I1 — expiry witness can pass without the final resolver check

`tests/integration/storage/test_owner_approval_locator_compatibility.py:413–430` advances the clock during actual profile admission, then only expects any PermissionError from full mutation preparation. This does not isolate the required resolver post-load expiry fence. If the new final expiry condition in `memory_approval_locators.py:161–170` is removed, resolution can return an already expired token deadline; unchanged `api/memory_action_mapper.py:164–170` copies that deadline into the action draft and unchanged `services/actions/validator.py:63–64` rejects it with `expired_action_proposal`. Thus the existing test still has an independent downstream reason to pass when its named protection is broken. This is a source-traced counterexample, not an executed mutation test.

Required correction: use the real harness and actual authority/UoW to call the real resolver directly, advance the clock after a real awaited admission stage, and assert resolver denial (with a positive before-deadline control). Alternatively retain preparation but prove resolver-specific rejection and that mapping/staging downstream was not reached. Establish a narrow sentinel/disabled-final-check RED showing the old witness is insufficient and the corrected witness detects a returned expired locator. Do not weaken actual auth or add production test hooks. Keep failure-safe UoW/factory cleanup. No production correction is presently requested.

## Minor M1 — evidence-table observer claim exceeds the test

The brief asks for exact locator/evidence SQL observation on new resolution/preparation. `test_owner_approval_locator_compatibility.py:352–390` records only statements containing `child_memory_approval_locators`; it proves legacy locator nonaccess and real legacy insertion, not evidence-table behavior. The report describes this as locator/evidence-table behavior. Narrow the report claim, and preferably add direct real resolution tracing for evidence writes while allowing the known legitimate request-evidence staging during preparation. This is not evidence of an actual write in the resolver: inspected code introduces none.

## Reviewed implementation

Read the full brief and report (initial RED-only status understood as historical), entire exact beforecopy-relative packet, and named unchanged dependencies. Packet hash independently matches `3835375da01a42a10132880d51133f2f4de04eebe5b0f5a30efca64f99c18d00`.

- Mandatory cipher constructor argument and sole builder construction use actual action_parameters root/key ID and household; no optional/no-op fallback, private signer extraction, factory or authority substitution.
- Exact string prefix routes directly to authenticated decoding before legacy digest/table access; malformed new-prefix tokens cannot fall back. Memory/version1/pending/non-null UUID target are required.
- Target comparison occurs in the metadata gate before child profile, guardian, consent and proposal body. Named check `local_memory.py:414–444` confirms the first selector is metadata-only and body selector is separate. The wrong-target test has actual SQL/loader observation plus a successful-stage positive control.
- Shared admission retains owner equality, current child/guardian, consent, captured generations/receipt, row-metadata agreement, draft/full commitment and replacement target checks. Original legacy issue/resolve branch is unchanged apart from shared optional target parameter defaulting None.
- New final exact UTC fresh-clock check covers authenticated token and principal idle/absolute expiry after all loader awaits; no await follows before returning token expiry. This is scoped locator return-time assurance, not publication atomicity or new mutation authority.
- Real builder positive approve/reject and legacy tests, real terminal approve/reject, real consent revoke, declared synthetic SQL corruption/revocation variants, scope substitutions and malformed-prefix tests are appropriately bounded. Version2 was not fabricated against the actual version1 contract. Existing harness invokes the real builder and closes its factory in finally (`test_owner_memory_mutations.py:180–223`); SQL event listeners are removed in finally.

## Evidence and limits

Author terminal report:171 passed/1 inherited warning, scoped Ruff/format and strict2-source pass. Root final gate80964 and strict24152 were pending at assignment; this report does not claim their completion. No duplicate tests, SQL execution, source/import modifications, Git or live operations performed. Later reader/history/GET admission remains outside Task4B and is not claimed delivered. The accepted standalone token codec is not reopened.
