# Reachy local-inference operator CLI report

## Outcome

The offline production operator surface for an already pre-signed Reachy local-inference
bundle is implemented and independently re-reviewed. It does not download, sign, load, or
qualify a model and does not touch the production `/opt` root in tests.

## Commands

- `tuntun-edge local-inference verify-bundle`
- `tuntun-edge local-inference materialize`

Both commands require an absolute owner-private bundle path and the expected Ed25519 public-key
digest. Materialization additionally requires the exact expected installed generation and the
explicit `--approve-local-state-mutation` gate. Production defaults to
`/opt/tuntun/edge/local-inference`; tests use only temporary roots.

Successful output uses the accepted
`tuntun.local-inference-materialization-result.v1` schema. Ordinary verification/materialization
failures return the single content-free `local-inference-materializer-rejected` error with exit
70; usage failures return exit 65.

## Changed files

- `apps/edge/src/tuntun_edge/cli/local_inference.py`
- `apps/edge/src/tuntun_edge/cli/main.py`
- `tests/unit/edge/test_local_inference_cli.py`
- `tests/unit/edge/test_edge_cli_commissioning.py`
- `docs/operations/model-installation.md`

## Verification

- CLI and command-surface suite: 31 passed.
- Existing bundle verifier/materializer/pre-signed-pipeline suite: 154 passed.
- Ruff format/check: passed.
- Strict mypy over the four changed Python files: passed.
- Python compilation of the changed production CLI files: passed.
- `git diff --check`: passed.
- Independent first review found one public-schema mismatch; the CLI was repaired to reuse the
  materializer result schema and remove `operation_kind`. Independent re-review was clean and
  repeated the same 31- and 154-test suites plus static checks successfully.

## Remaining external POC gates

This slice is local software evidence only. Real governed Hello/Stop/VAD assets and signatures,
native runtime inventory, target commissioning and publication, physical wake/stop/VAD tests,
live-cloud latency/fault/no-retention evidence, decommission evidence, and owner acceptance remain
required before the physical POC can pass.
