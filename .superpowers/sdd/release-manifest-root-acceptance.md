# Release manifest preservation: source/offline acceptance

2026-09-23. Task 1 complete, uncommitted per standing Git hold.
Full Phase 1 remains ACTIVE and incomplete.

Follow-up correction: release-typing-root-diagnosis.md establishes that the four
diagnostics below resulted from the ad-hoc command lacking workspace import
paths, not release-source defects. Source-aware strict mypy, including evidence.py,
passes all three files both normally and without cache65eb29. No source changes
or suppressions. The original outputs below remain historical evidence.

The installer no longer overwrites a candidate-owned release-manifest.json.
It stores the unchanged installed observation beside the exact release directory;
both readers select that sibling from current. Complete-tree verification now
includes all candidate filenames. Old layouts without this sibling deny; no
migration, new authority, running-code identity or installed acceptance is claimed.

## Evidence

- Root reproduced the original overwrite: 19727b, one control passed / one failed.
- Author final-layout RED:14fail4pass before production edits; GREEN18 and
  covering41, reported in release-manifest-task-1-report.md.
- Root read full five-path delta413137/8454a0 and relevant unchanged producer,
  reader, schema/hash consumer code ffc338/d014ba/4bd2c2/e2878c/c1c92f.
- Root fresh expanded selected suite42fdf5:92passed,1warning,exit0,4.41s.
  Exact command/output in release-manifest-root-final-terminal.json.
- Scoped Ruff310158/formatf1133d and diff-checkab1d3a pass.
- Strict mypy3c9b27 remains nonzero with four errors. HEAD beforeimage shadow
  baseline406e2a has the identical errors/notes apart from expected line shift.
  This demonstrates no new type diagnostic, NOT a passing mypy gate.
- Task spec/code review ef7bc3:COMPLIANT/APPROVED, no Critical/Important.
  Its unverifiable unchanged-schema/check/hash items were resolved by the root
  source reads and expanded tests noted above.
- Final integration review7af8bb:approved scoped source/offline, no Critical,
  Important or newly introduced Minor finding. Root read the entire report.
- All five final hashes e48342 match author/root tested source; retained in
  release-manifest-final.sha256. Prior time2/shared3/timer8 hashes pass d97034.

## Findings disposition and limits

Inherited LangChain warning and four strict-mypy errors remain recorded project
debt. No dependency update, warning suppression or unrelated type edit was made.
Complete requirements-to-evidence mapping is in release-manifest-root-gate.md.
No unresolved finding for this repair. All runtime handles terminal; reviewers
complete; ROOT owns source/runtime. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09.
Do not repeat this implementation or count it as whole-branch/fullPhase1 acceptance.

This turn is PROGRESS following the previous ETA-only NO PROGRESS turn. Pending
first-owner authority, HTTP/runtime adoption, receipt/audit/consent/identity choices
and certificate cadence are not silently approved. Actual commissioning,
installed/home evidence, timed trials and release obligations remain. All
Git/install/network/installed-data/credentials/native-clock/device/VPN holds stay.
