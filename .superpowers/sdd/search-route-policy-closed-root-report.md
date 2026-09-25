# Route-policy closed-owner ROOT verification — 2026-09-24

## Outcome and scope

The exact original closed-owner body now runs in a normally exiting, bounded child. The body assertions are unchanged. Passive evidence proves the genuine returned cleanup error C, native raised manager error M, retained custody and real database refusal. No production cleanup success or authority is supplied.

Frozen policy: 98caef299155edb12fd61bf95f9ed7b7ccf45ca2e6aef6d35bd0f8e2159d86a7.
Frozen new probe: be39849832e24ec3a043885091996460db2721867efb0d98fb47356d5434da93.

## Fresh ROOT evidence

- Original baseline 8c51a2/session63698: 1 FAIL + 1 teardown ERROR, 1.33s. Original body returned normally; manager SafetyBlockedError caused by operation_coverage_unproven.
- Single-case gate cc7352/session17018: exit 0, 1 PASS, 3.45s.
- Policy controls plus repaired case and five route-closing probes 53b35a/session16365: exit 0, 22 PASS, exactly four unresolved policy IDs deselected, 27.09s.
- Full two direct-answer modules bd1074/session95982: exit 0, 15 PASS, 37.06s.
- Thus 37 distinct selected checks passed; focused rerun overlaps the 22, not a 38th case. One known LangChain dependency warning per run; no skips or xfails. This is not a whole-policy or Phase-1 GREEN.
- Prior 43 source guards plus current two match the 45-path manifest (945287). HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 and empty index unchanged.
- Ruff source check 52915b PASS; formatting 7c1c3d. Independent source review 8e9cf61315f393a3a6a47c9b3b6031b7b792658137338d99736775b89f0fd181 fully read by ROOT09faf7; Spec/Quality PASS. Runtime qualification review is separate.
- Raw baseline/focused/regressions: search-route-policy-closed-terminal.json SHA9025703b2ece62c9b18e40bec55df278e591096782ea146c0d93c22049d62889.
- Full two-path patch: search-route-policy-closed-review.patch. Accepted snapshot: search-route-policy-closed-final-source.sha256.

## Next scope, still unreleased

The unchanged four pending-original policy IDs were freshly baselined after this freeze: a3aa39/session19055 exit1, 4 FAIL + 4 teardown ERROR, 2.81s. Every original body returns normally before exact RuntimeError("search_capture_fixture_status_original_pending"). Fullraw search-route-policy-pending-original-baseline-terminal.json SHA9782c069df6257a56b8b7fd752a23d7d4bcd831b290c905d35ecb97c84cff199. Proposal bbfd6616e62f21370864a9cf3db0df5c0722137ab19f6ece3cc41e5a986176d3 is independently under review; no Python changes released yet.

All runtime sessions are terminal. No Git/dependency/network/installed DB/native auth/robot/VPN changes or scratch cleanup. Full engineering, authority, installed and home-playtest gates remain open; no dependable delivery ETA is established.
