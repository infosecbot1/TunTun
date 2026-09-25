# Release installed-record layout: independent source review

Scope: source inspection only; no tests, application execution, Git writes,
installation, network, system queries, native tools or real credentials used.
Reviewed the proposed repair and existing consumers, not a completed patch.

## Assessment

The proposed external `runtime/installed-release.json` record is appropriate for
the clean evidence-pending installer. It avoids reserving any pathname within
the candidate, preserves the original candidate manifest, and lets verification
compare the complete candidate tree. No additional production path consumer was
found beyond the two readers below. Implementation should retain the existing
canonical schema, qualification/commissioning checks and file-read protections.

## Concrete producer and consumers

- `scripts/run_release_ceremony.py:1109`: the production writer must write beneath
  `runtime_tmp`, before the existing runtime rename, outside `runtime_release`.
- `scripts/run_release_ceremony.py:276,1072`: `_read_installed_manifest` must take
  the runtime root; `_verify_evidence_pending_install` must pass that root and
  use the complete `_tree_manifest(release_dir)` without a filename exclusion.
- `scripts/collect_target_runtime.py:162`: `_installed_binding` must read the
  external record while retaining the current-link containment check and frozen,
  bounded, canonical file read. `installed_manifest_sha256` must hash those bytes.
- `tests/security/task5_evidence_support.py:499`: `_install_runtime_dirs` is the
  shared synthetic producer. Its update reaches target collector, target host
  evidence, supply chain and qualification tests through `ReleaseEvidenceRunner`.
- `tests/release/test_release_ceremony_production.py:581`: the actual clean
  installer regression must read the observation from the runtime root.
- `scripts/collect_release_evidence.py:254,279` and
  `scripts/run_network_vantage_scan.py:88` consume the observation digest and
  fields, not its path. Both target receipt schemas likewise need no change.
- Native/bootstrap/lifecycle `release-manifest.json` readers use the distinct
  signed candidate manifest. Preserve their paths and signing semantics. Old
  execution-plan snippets are historical text, not additional active consumers.

## Required regression coverage

1. Actual installer succeeds for no manifest, original `release-manifest.json`,
   original candidate-local `installed-release.json`, and both original names.
   Compare the entire candidate/installed inventory and hash as well as bytes.
2. The external observation retains exactly the four existing schema fields,
   with the complete input tree digest; it is not present as an added candidate
   file. Existing qualified-artifact tampering must continue to fail.
3. Tamper only the installed original candidate manifest and require verifier
   rejection. This proves removal of the old exclusion has practical effect.
4. Both readers reject missing and symlinked external observations, even when
   valid-looking observations exist at either candidate-local filename. There
   must be no compatibility fallback. Check these failures before collector
   hardware/boot/certificate command dispatch, using a fake runner.
5. Collector success hashes the external bytes when both candidate-local names
   contain different arbitrary bytes; preserve the synthetic receipt round trip.

## Offline test selections for the root executor

Source supports the following focused selections; none was executed here:

- The actual clean-install node above, with `tmp_path` runtime/config roots,
  `RecordingExecutor`, `FixedClock`, generated fixture signing keys and scoped
  `PHYSICAL_GATE_ENV` monkeypatch. TLS generation uses in-process cryptography.
- `tests/security/test_target_collectors.py` and
  `tests/security/test_target_host_evidence.py`: `make_target_receipts` uses fake
  target/scanner command handlers, synthetic clocks and temporary files/keys.
- `tests/security/test_release_qualification.py`: synthetic qualification and
  commissioning runners; production installation is not invoked by this file.
- `tests/security/test_supply_chain_evidence.py::test_every_required_tool_consumes_qualified_bytes_without_rebuild`
  covers collection and downstream bindings using `ReleaseEvidenceRunner.run`.
- New reader failure tests should use temporary files and a runner that fails
  if a command is attempted; do not instantiate production collector execution.

The inspected parent/security conftests and identity plugin have no autouse
fixtures that activate their database/native test harnesses for these selections.
Use the existing offline environment; no dependency installation is implied.

## Limits and future compatibility

Missing external metadata on an old layout is an intentional denial; no migration
or fallback belongs in this repair. Publishing metadata with `runtime_tmp` keeps
the existing staging boundary; it does not solve pre-existing copy/publication
races. An external observation is associated with the runtime root: any future
supported release-switch workflow would need to update or verify it together
with `current`. The present installer supports only a clean target, and its
verifier checks the selected full tree. Neither this record nor the collector's
existing observation proves the identity of code executing in a running service.

## Follow-up: per-release sibling record supersedes the root-level choice

`current.with_name(current.name + '.installed-release.json')`, selected after
resolving/containing `current`, restores the former per-release association when
`current` switches. Write beside `runtime_release` before the same staging rename.
This preserves candidate filenames and schema/trust semantics; no signing change.
Required guards in BOTH readers: resolved `current` must be a directory and must
differ from `releases`. Previously an in-directory read rejected a regular-file
target implicitly; sibling lookup could accept it. Equality otherwise selects
`runtime/releases.installed-release.json` outside the intended releases container.
Tests: A/B releases with distinct records; switch `current` and verify B's fields
and digest; missing/symlinked B record must reject despite valid A/root/in-tree
records; reject regular-file, releases-root and outside-root targets. Retain full
tree/tampering tests. Existing switch races and executing-code proof limits remain.
