# Accounting and profile-integrity callers — root transfer

2026-09-23. Existing B2+C affected caller migration; no new policy, source-history
fallback or lifecycle acceptance waiver. The sole writer remains
`/root/answer_path_implementation`. Root/preparers remain source-only.

Root fully read accounting patch335lines (b25984/ee2241), report5af808, and
integrity patch979lines (c529ab/32b984/5255ed/f37498), report907ee4. Current actual
owner/budget/route/validation/signing helper contracts were checked in443cb0,
9102de/61ee1d/6e1dac,380db7,012632/69652f,007bea/3fd4fa. Both frozen artifacts
and unchanged actual targets verified57226b.

## Explicit transfer of two target files

| Target | Original SHA-256 | Prepared patch SHA-256 | Report SHA-256 |
| --- | --- | --- | --- |
| `tests/integration/search/test_search_accounting_verification.py` | `ee9eb656824fce4967cc7ae01e0d9e11550e8194b4684f90d39826d5a2abd28e` | `6fb21515fdb9997fd1f3af7f6d6803386d6c23a9ca6825b176ab303f08dce622` | `6ab10e374a636a5063ada6041deacc2850a2353a1d35bafd0e0625bc31ccd2b6` |
| `tests/integration/data_lifecycle/test_profile_search_integrity.py` | `6ed1d806c61d7e95d2af8b533a953bc7805f9a9952924e9e0384a3f18bebc305` | `3ac9b7539403e6d713d8d5c369eb0777aabb7eb882731ffa0ae36dba065aee8b` | `b8e75258481bf33bbb8dc59bf6d0038de2809a6b55534c627421157c7c5485e8` |

Artifacts are respectively `search-accounting-callers-prepared.patch` /
`search-accounting-callers-preparation-report.md` and
`search-integrity-callers-prepared.patch` /
`search-integrity-callers-preparation-report.md`, all under `.superpowers/sdd`.

After current live70912 reaches an authoritative terminal/safe boundary, writer
may verify target hashes, capture exact before-images, apply both patches with
apply_patch, and own their scoped fixture fixes/runtime. This extends existing
test edit scope to these TWO files only. No shared helper edit or other held
source/runtime transfer is implied. Do not change imports while a consuming
runtime is live. Preparers are frozen/finished; no competing write owner remains.

## Preserved meaning and accepted fixture decisions

- Accounting retains all18 original families/parameters, August clock/catalog,
  ceilings2000/1000/1, usage11/7/1, all exact corruption/source/finance/immutability
  and temporal assertions. Root confirms generic `BudgetGuard.reserve` rejects
  ALL web reservations (guard.py744–746); denied/route-less cases therefore also
  require genuine owned reserve, without adding a route or manufacturing success.
- Integrity retains all12 original functions/20 cases and exact source reasons,
  mutation rowcounts, scope, marker/orphan/mixed-route negatives and read-only
  assertions. Reusing existing signed repository usage1/1/1 is accepted here:
  no original integrity assertion concerns the old helper's11/7 numeric amount,
  and genuine signed quote/usage/settlement/cost equality remains required.
- All original five source categories remain; all four status tables are added.
  Empty integrity case additionally asserts exact migration coverage singleton
  rather than falsely requiring that real row absent; eight actual source/operation
  collections stay empty and full nine-category snapshots stay equal.
- Existing repository helpers establish actual task-owned reservation/route,
  source/index/current, first-pass/validation, sealed receipt and native full-exit/
  acknowledgment. Their synthetic identity/review leaves are explicitly bounded
  repository evidence, not current-turn authentication, full policy or provider
  I/O proof. No fake verified profile/probe/privacy is introduced.
- Accounting returns read evidence after genuine lifetime release; receipt writes
  stay inside the caller-task owner. Integrity keeps each owner alive through
  deliberate corruption and subsequent read-only checks; no positive status write
  follows corruption. Mixed cases use distinct real household/turn owners, never
  delete sources/current slots to admit another owner.
- Resource/body drainage is not D completion/retirement. Failed or unsettled
  finance cannot get fabricated validation/receipt permits. Constructor/fixture
  defects are not behavioral RED; repair them without weakening original intent.

## Required first gates

Run sequentially under existing sole runtime ownership:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py --tb=short
.venv/bin/pytest -q tests/integration/data_lifecycle/test_profile_search_integrity.py --tb=short
```

Whole modules/parameters are required. No skipped/xfail/catch-pass substitutions.
Then include both modules in final changed-source tests/statics/delta/manifest.
Unexpected external/installed/process fixtures remain held; stop that scope and
report exact needs. These are already inspected private synthetic native fixtures.

Bridge transaction receipt callers are under separate SOURCE-ONLY investigation,
not edit-released here. Transaction/pending/export/delete/no-resurrection/source
projection/D/second-pass identity/privacy/probe and every original Phase1 final
gate remain required. Major D parking/selection decisions and all Git/external/
installed/robot/VPN holds are unchanged. Source transfer is not a passing result.
