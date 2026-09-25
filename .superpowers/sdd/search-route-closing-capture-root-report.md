# Route/start closing ROOT verification

Bounded scope: four files in search-route-closing-capture-source.sha256. Five intentional cleanup cases moved to real exact-child containment; six normal variants retained; shared helpers/production unchanged.
Fresh behavioral baselines: first case in a77d8a, remaining four2bb576/b87ac8/e53185/b88576 each1failure+1teardownerror. Raw search-route-closing-baseline-terminal.json.
ROOT read all diffs and full child/parent code. Final small changes: identity-based custody membership; two combined-with contexts for SIM117. Ruff21b410 PASS; formatc845ca PASS. Independent Spec/Quality PASS, no findings: search-route-closing-capture-independent-review.md, fully read1668d1.

Targeted645a92/session65150 exit0:11passed,1existingdependencywarning,18.89s; scratch/private/tmp/tuntun-route-closing-green-fLWFDH.
Expanded95a14a/session15722 exit1:151passed,1failed+1teardownerror,1warning,88.29s. Exact failure: test_native_unknown_or_incomplete_start_never_grants_lookup[unknown], actual RuntimeError(search_capture_fixture_status_original_pending) before any manager finish task. This is a distinct native unresolved-original case, NOT a cleanup-failure regression and NOT accepted. Scratch/private/tmp/tuntun-route-expanded-1Zka9h retained.
All four hashes match after expanded run. Subsequent remainder gate explicitly deselects only that known case; it must never be called a full-module/full-project pass.

Current acceptance: targeted five closing repairs reviewed and GREEN. Full start/shared suite, series fault/receipt integration, Phase1 and home readiness are NOT complete.
Exact verification commands/outputs will be in search-route-closing-capture-terminal.json. Plan for native UNKNOWN is separate.
