# Privacy evidence validation: independent final review v1

Date: 2026-09-21. Reviewer: `/root/privacy_validation_final_review`.

## Verdicts

- Whole-increment Spec: PASS.
- Whole-increment Quality: PASS.
- No actionable findings. Approval covers only the frozen backend/browser evidence-validation increment, not the owner Privacy view, Phase 1, branch delivery, deployment or merge.

## Review inputs and identity

Reviewed the selected design, implementation plan, both task reports, both v2 task reviews, root final verification report and the combined `privacy-view-validation-final-diff-v1.md`. Task 1 was independently reviewed in the preceding stage; its unchanged final source hashes remain identical. The frozen packet is relative to captured dirty before-copies, not the complete dirty branch diff.

Independently matched all four current source/test SHA-256 values to the root report:

- operational_dtos.py: `0ebe5cadaeaf8cf606bd16ec75bd58368b03413ff2c9bc91cc4da7150bc1a0ad`
- test_privacy_effect_evidence.py: `0ca4a86317b4b3be7298dd996cc658a0bdc63edd049a00dbd8cc10f4544971fb`
- owner-console-client.ts: `3870508f6ebf4324763cc8423ace822d33f7e8f9b494fe798def7ad241eb1efa`
- privacy-evidence-validation.test.ts: `6b0e2d92fa76d8001b380fd8515d300d44e2dca89348a1af51aaf2fe8477d7f6`

Independently matched both final XML hashes to the root report and inspected their suite headers: backend 174 tests with zero failures/errors/skips; admin 444 tests with zero failures/errors. Root and Task 2 rereview record zero skips across all admin suites. No broad tests were repeated.

## Cross-task assessment and strengths

- `apps/core/src/tuntun_core/api/operational_dtos.py:208` and `apps/admin/src/api/owner-console-client.ts:2585` implement equivalent transition order, exact positive-state presence and unrestricted chronological unverified subsets. Deadline is compared only with revocation, preserving late real acknowledgements. Neither implementation gives updated_at a new transition meaning.
- The Python helper at `operational_dtos.py:95` uses fixed-offset copies and preserves original aware datetimes, including DST folds and year boundaries. The browser reuses existing aware timestamp validation and the fraction-preserving comparator at `owner-console-client.ts:1727` and `:1748`. Inspected these unchanged helpers specifically to assess offset normalization, precise fraction ordering and datetime-range risk; they do not truncate comparisons to milliseconds.
- Compared the unchanged authoritative Python `PrivacyView` branches at `operational_dtos.py:257` directly with the browser at `owner-console-client.ts:2713`: canonical ACK order/uniqueness, inactive and failed emptiness/flags, active requirements, full ordered registry and both degraded Reachy cases agree.
- Privacy-only display text validation counts Unicode code points, rejects category C and non-space whitespace, and enforces canonical boundaries. Public enum strings and generation bounds remain unchanged. The own-index registry check at `owner-console-client.ts:2656` closes sparse-array acceptance without broadening the change to other decoders.
- Confirmed actual integration at `owner-console-client.ts:521` and `:1560`: activation and the privacy read dispatch both invoke the strengthened isPrivacyView predicate. The new suite calls the real facade with synthetic responses for acceptance and rejection, alongside direct registry checks for the full evidence matrix.
- Tests meaningfully isolate presence, sparse evidence, fraction reversal, offset equality, deadline semantics and state contradictions. The corrected negative DST fixture at `privacy-evidence-validation.test.ts:213` has otherwise-valid later November fields, making the reversed request diagnostic. Its valid converse and the backend valid/reversed fold and boundary tests guard against over-rejection. Registry tests at `:274` cover holes and inherited slots. Existing tests remain part of root's connected gates.
- The frozen changes are confined to two production validation sections and two dedicated test modules. No public schema, route, generated type or new dependency change appears. Root records successful OpenAPI and generated TypeScript consistency checks, strict production mypy, Ruff/format, admin typecheck/lint and offline Vite build on these hashes.

## Findings by severity

Critical: none. High/important: none. Medium: none. Low/minor: none.

The two earlier browser findings and the backend DST/overflow defects are resolved in the reviewed final source and protected by relevant tests. No required changes remain for this bounded increment.

## Cannot verify / limits

- Historical RED runs and non-XML static/build command outcomes are recorded evidence; this review did not reproduce them. Final XML identity and current source identity were checked directly.
- The comprehensive 453-path baseline preservation audit, accepted 27-path hashes, unchanged HEAD/index/branch and existing-test before-copy comparisons are supported by root's recorded audit, not independently repeated here. The before-relative packet itself shows the requested bounded changes and preserves surrounding code.
- This is a synthetic contract/consumer review. It does not establish live runtime evidence provenance, household correctness, installed readiness, authenticated truthful reader/composition, physical behavior or the complete owner display. These remain explicitly open in the design and root report.
- No whole-repository or release acceptance is inferred from the connected backend and full-admin gates.

Only this review artifact was written in this stage. No source or Git writes, installs, network, browser, listeners, hardware, installed database, keys or process discovery were used.
