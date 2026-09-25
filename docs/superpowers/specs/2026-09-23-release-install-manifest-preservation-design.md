# Preserve the exact candidate during evidence-pending installation

Status: adopted minor internal repair under the user's delegated design authority.
No installation, publication, credentials, daemon migration or first-owner choice
is authorized. Full Phase 1 remains the objective.

## Reproduced defect

ProductionReleaseRunner.install_evidence_pending_exact_bytes copies the complete
candidate and then overwrites its release-manifest.json with an unsigned
tuntun.installed-release.v1 observation. Its verifier excludes that pathname,
so a candidate containing its own manifest cannot match the original full tree.
Root regression19727b: one control passed, one candidate-manifest case failed at
the actual tree comparison. Only synthetic temp files/keys and a recording executor
were used. No installed system or external command was touched.

## Decision

Keep installer metadata outside the candidate namespace, associated with its exact
release directory:

```text
runtime/
  current -> releases/<candidate>
  releases/
    <candidate>.installed-release.json   # installed-release.v1 observation
    <candidate>/                        # exact full qualified candidate tree
      release-manifest.json             # preserved if present; never replaced

```

An alternate in-tree name would reserve another candidate pathname. One global
runtime-root record would stop following current during a release switch. The
per-release sibling avoids both defects and retains existing selection semantics.
The initial global-record proposal was amended before any production edits.

The clean installer writes the sibling in the existing runtime staging directory
and publishes it with the existing runtime rename. Both readers resolve current
and require a proper contained release directory: not the releases root itself,
not outside it, and not a regular file. They read only that directory's sibling,
with existing no-symlink/canonical/frozen-reader protections. Missing sibling
metadata denies; the prior release's record or candidate-local files never substitute.

The ceremony verifier hashes the entire installed candidate without exclusions.
The record schema, canonical bytes, qualification/commissioning checks and later
evidence bindings remain unchanged. This observation is not a signed native
candidate manifest or proof of the executing service's code identity.

Only clean evidence-pending installation is changed. There is no legacy fallback,
automatic migration, repair of overwritten installed bytes, or new installed-state
trust. Old layouts without sibling records deny verification. Any attended
reinstallation/recovery remains separately authorized. Existing copy/publication
race controls are unchanged; this task makes no stronger race guarantee.

## Required proof

- Actual installer/verifier succeed with neither candidate manifest name, either
  release-manifest.json or installed-release.json, and both together.
- Full installed tree equals input, and both candidate filename contents remain exact.
- Existing qualified-artifact tampering and candidate-manifest-only tampering fail.
- Both readers reject missing/symlinked sibling metadata despite candidate-local or
  global runtime-root metadata decoys.
- Successful target collection hashes the sibling bytes even with both decoy names.
- A current switch cannot reuse the previous release's sibling observation.
- Both resolvers reject current pointing to the releases root, a regular file, or
  a directory outside releases, even when a corresponding sibling record exists.
- Synthetic target collection, qualification and release tests retain their binding.

## Constraints and self-review

Python3.12, existing dependencies only; one explicitly designated runtime owner.
No Git writes, installs/downloads, listener/network, installed DB/Keychain/native
clock/robot/VPN/provider action. Existing isolated worktree and private synthetic
fixtures only. Scope is one real producer and both readers, not a new signing
scheme, public ceremony or daemon policy. No installed/home/Phase1 acceptance claim.
