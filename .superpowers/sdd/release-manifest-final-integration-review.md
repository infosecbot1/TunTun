# Release manifest preservation: final integration review

## Scope and evidence

Source-only review of the five-path uncommitted increment in
`release-manifest-task-1-review.diff`, base/HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`. Reviewed the adopted design and
implementation plan, the independent task review, root gate, exact final terminal
record, and relevant current producer, reader, downstream consumer, schema and
test source. The sibling-layout follow-up supersedes the initial global-record
proposal in the earlier layout review.

No runtime, tests, static checks, installed data, credentials, network, native
clock, Git writes or branch/worktree operations were performed by this reviewer.
Only this report was written. ROOT retains source/runtime ownership. Recorded
execution results below are ROOT's evidence, not independently executed results.

## Strengths

- The real installer copies the candidate unchanged, then writes the existing
  four-field canonical `tuntun.installed-release.v1` observation beside its release
  directory before publishing the existing runtime staging tree
  (`scripts/run_release_ceremony.py:1136`). The suffix does not reserve any pathname
  within the candidate. The full-tree verifier now includes candidate-owned
  manifest names (`scripts/run_release_ceremony.py:1091`); `_tree_manifest` retains
  the existing sorted path, size and content-hash representation at line 200.
- Both readers derive the sibling from the resolved current directory and reject
  the releases root, outside targets and regular files before lookup
  (`scripts/run_release_ceremony.py:268`, `scripts/collect_target_runtime.py:169`).
  Missing or symlinked siblings deny without fallback. Existing bounded,
  canonical, stable-file reads remain connected through `parse_control_json`
  and `_read_frozen_bytes` (`scripts/evidence.py:435`,
  `scripts/collect_target_runtime.py:40`).
- Schema and hash contracts remain coherent. The collector hashes the bytes it
  actually read at the sibling path (`scripts/collect_target_runtime.py:219`).
  Network scans carry that digest and the release receipt verifier compares it
  across receipts, without interpreting a filesystem path
  (`scripts/run_network_vantage_scan.py:88`,
  `scripts/collect_release_evidence.py:254` and `:279`). The runtime and scan
  schemas require the same digest fields; no schema migration is needed for
  these payloads. Commissioning still binds qualification and target identity,
  independently of the observation's pathname
  (`scripts/commission_release_target.py:21`).
- The separate native/bootstrap and lifecycle consumers still select the
  candidate's `release-manifest.json` (`native/preflight-bootstrap/main.c:2868`,
  `apps/core/src/tuntun_core/deploy/lifecycle.py:2734`). Preserving this file fixes
  the namespace conflict without substituting the unsigned installed observation
  for that candidate manifest or changing the native trust contract.
- The actual production installer/verifier regression covers all four candidate
  filename combinations, exact original bytes, whole-tree equality, each
  manifest-only mutation, and qualified-artifact mutation
  (`tests/release/test_release_ceremony_production.py:584`). The new reader tests
  exercise real lookup/parsing against temporary files, deny invalid metadata
  before external command dispatch, test stale-record rejection after a current
  switch, and verify the collector's exact sibling-byte digest with decoys
  (`tests/unit/test_installed_release_record_location.py:46`). The shared fixture
  uses the production layout and invokes real collection/scan/receipt code with
  recording external boundaries (`tests/security/task5_evidence_support.py:499`
  and `:667`).

## Issues

### Critical (Must Fix)

None found in this increment.

### Important (Should Fix)

None found in this increment.

### Minor (Nice to Have)

No new actionable minor finding. The recorded LangChain pending-deprecation
warning is dependency debt, not introduced by the changed code. The four mypy
errors remain real nonpassing diagnostics; the recorded before-image shadow run
has the same four diagnostics, with only the expected changed-file line shift.
Neither should be represented as a clean warning/type-check gate.

## Recommendations and verification limits

Retain the design's explicit compatibility boundary: old installed layouts
without the sibling deny; this increment performs no migration or restoration
of previously overwritten candidate bytes. Existing copy/publication races and
the absence of executing-service identity proof remain unchanged limitations,
not solved properties of this observation.

ROOT's `release-manifest-root-final-terminal.json` records 92 passing selected
tests, one warning, passing scoped Ruff lint/format and whitespace checks, and
the matching nonzero mypy baseline described above. Source inspection supports
the selections' relevance to this repair. This is scoped offline evidence, not
installed/home acceptance or an approval of unrelated dirty work.

## Assessment

**Ready to integrate this increment? Yes.**

The producer, both readers and downstream receipt contracts agree on the new
location, while candidate bytes and candidate-owned manifest semantics are
preserved. No Critical, Important or newly introduced Minor issue was identified.
This approves the reviewed repair for scoped source/offline acceptance only;
it does not authorize a commit, merge, installation, release, or whole-Phase-1
acceptance.
