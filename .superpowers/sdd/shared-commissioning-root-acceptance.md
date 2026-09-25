# Shared commissioning public-contract prerequisite: accepted source/offline

2026-09-23. This completes the adopted five-public-model extraction only, not
commissioning, home readiness, or Phase1. Active full goal remains incomplete.

## Changes and scope

Three implementation paths only: new contracts/reachy_commissioning module,
existing Edge commissioning imports/reexports, and one new contract test module.
Same five public class objects now belong to contracts and are used by actual
Edge generator/service/protocol/state boundaries. Private artifacts, keys, proof,
assurance, state and lifecycle implementation stay on Edge. No factory, CLI,
package-root registration, dependency, lockfile, existing test or live path changed.

Root AST comparison4ff546 verifies all8moved definitions and11moved assignments
identical to the SHA-pinned pre-edit source, with all50retained definitions and
9retained assignments unchanged. This supports exact validation/error preservation;
the five frozen pre-edit JSON-schema hashes and runtime identity also pass tests.

## Fresh final evidence

- Combined selected commissioning/security/CLI/Reachy-contract/event tests:
  root session5416, terminal3265d3 exit0;826passed,2deselected,2inheritedwarnings,
  9.41s. Includes all197new tests and the isolation subprocess which blocks Core
  and Edge imports from the standalone shared contracts dependency path.
- Root Ruff187db2 and formatting5d6886: all3files pass without broad waivers.
- Root strict mypy836a21: all3sources pass. Python3.11-target Ruffbbcadb and
  mypy8e6373 pass for shared module. This is static floor checking, not an actual
  Python3.11 runtime claim; the existing runtime is Python3.12.
- Final3hashes freshly match9a6902; exact manifest shared-commissioning-final.sha256.
- Full raw commands/results: shared-commissioning-root-final-terminal.json.

The author's initial compatibility selector also matched3new shared-alias cases
whose parameter IDs contain canonical. Those missing-module failures were selection
contamination, not accepted compatibility success. Root resolved this on the exact
SHA-pinned old source without reverting production:170behavior tests passed,
27deselected,1inheritedwarning (80134/916ce7 exit0). Full command/import-binding and
output: shared-commissioning-baseline-compatibility-terminal.json. Author separately
recorded the required5ordinary ownership assertion failures before production edits.

## Independent review and limitations

Independent task review initially required removal of unplanned file-wide Ruff
I001/B009 waivers. A bounded fix removed the waivers, sorted imports and replaced
constant-name getattr calls with equivalent attributes. Dynamic lookups and all
assertions remain. Final review: Spec COMPLIANT, quality APPROVED, no source findings;
full history retained in shared-commissioning-task-1-review.md. Root freshly resolved
all runtime/static/schema/identity/hash/AST cannot-verify items with the evidence above.

The two unchanged distribution tests intentionally were NOT run: their fixture
builds/installs, outside the user's current hold. They are not claimed as passed.
LangChain/audioop deprecations and mypy unused-macOS-config note were present in
pre-edit baselines and remain unsuppressed. No Git write/commit, install/download,
network/listener/SSH, installed DB/Keychain/credentials, provider/native capture,
Reachy or VPN action was performed. All root runtime handles are terminal.

## Next actual delivery work

Implement the real Mac durable issuer and authenticated public exchange with the
actual Edge-local physical ceremony, live collectors, owner authority, installed
readers and production factory. Do not substitute a detached issuer or static
descriptor for that composition. Source inputs are mac-commissioning-durable-authority-
design-input.md, mac-commissioning-durable-authority-root-review.md and
mac-commissioning-certificate-policy-input.md (all in this directory).

Those producer inputs are NOT yet an adopted implementation design. They require
CA-Keychain versus leaf0600FileVault split, journaled external effects outside SQL
writer locks, exact durable/current reader admission and publication proof, adopted
24hmaximum ordinary rotation overlap with zero recommission overlap, and concrete
certificate/trusted-clock policy. Retain first-owner bootstrap requirements and
all outstanding Phase1 decisions, source integration, installed/home qualification,
timed validation and release gates. Do not mark the full goal complete or blocked.
