# Installed commit: startup provenance source audit

2026-09-23. Read `unblocked-release-source-audit.md` and traced production source.
Source only; no Python, tests, statics, native calls, installed data, credentials,
network, devices, Git writes, or production edits. All `core/` paths below mean
`apps/core/src/tuntun_core/`. This report is the sole authored artifact.

## Verdict

There is no authenticated candidate identity or immutable installed-artifact
binding carried into actual service startup today. The missing status consumer
is real, but a commit field cannot yet be connected by ordinary field plumbing.
The exact gap is between verified installation/finite-command execution and the
long-running service's executing interpreter, imported modules, and process.
No new signing scheme is necessary; establishing a service launch closure and
its lifetime is necessary. Do not dispatch a bare manifest reader or an unused
identity helper as the completed release-plan consumer.

## Actual startup chain and existing authenticated values

1. `core/cli/commands/service.py` calls
   `lifecycle.run_installed_service(layout)` (`lifecycle.py:1499`), which calls
   `ProductionLifecycleOps.run_service_runtime()` (`:1282`). That opens only the
   current service executable and calls `execve('/dev/fd/N', (..., '--config', ...))`.
   `_open_current_runtime_executable(layout, name)` (`:2497`) checks directory/
   file ownership and path identity, not signed candidate bytes or a digest.
2. launchd does not use that wrapper: `render_launchd_plist(layout)` (`:1528`)
   directly names `current/bin/tuntun-core-service`. `apps/core/pyproject.toml:34`
   declares it as console script `tuntun_core.deploy.lifecycle:service_main`.
   `service_main(argv)` (`:1509`) checks the config then invokes
   `run_production_service_runtime(config)`; no release identity crosses this call.
3. `runtime_control.run_production_service_runtime(config_path)` (`:995`) loads
   settings and constructs `ProductionServiceRuntime(layout, settings)` (`:416`).
   `_start()` creates `ServiceRuntimeStatus` (`:483`), registers `/health/protocol`,
   starts the application/listeners, then writes `service-runtime-status.json`.
   Neither constructor, status, disk record nor protocol includes candidate data.
4. The existing authenticated candidate is
   `native_bootstrap.CandidateContext(root, manifest_path, manifest,
   manifest_file_sha256)` (`:101`). Its frozen `ReleaseCandidateManifest` (`:86`)
   includes commit, tree, version/tag, runtime-entrypoint path/hash/size records,
   bootstrap-launcher hash, source-policy hash, and preflight manifest/tar hashes.
   `_signed_release_manifest_payload_from_bytes(raw)` (`:913`) verifies canonical
   bytes, pinned `RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256`, key ID and Ed25519
   domain signature. `read_candidate_manifest_descriptor(candidate_dir, fd)`
   (`:1040`) adds bounded, owner-only, single-link descriptor reading.
5. `lifecycle._verify_release_candidate_directory(root, version)` (`:2089`) uses
   that candidate and `_verify_manifest_bound_runtime_entrypoints` (`:2108`) hashes
   each opened entrypoint descriptor. Installation checks source and materialized
   destination (`:1114`), but discards the candidate context and closes descriptors.
   `authority._verified_bootstrap_candidate_runtime(...)` (`:164`) can bind its
   own CLI argv0 descriptor to the signed CLI entrypoint; it returns a Path and is
   restricted to authority bootstrap. It is not a service-startup consumer.
6. `native_bootstrap.verified_candidate_context_from_native_descriptors(...)`
   (`:1496`) retains native launcher and materialized preflight descriptors, with
   parent process/launcher matching (`:823`) and runtime closure checks (`:847`).
   This clean-bootstrap context is not supplied to the installed service.

## Closure and race limits that prevent a truthful status claim

- Signed launcher bytes do not establish the Python interpreter or imported
  module bytes. The project console script can launch ambient Python/modules;
  `ps -o comm=` (`lifecycle.py:1394`) identifies the interpreter, not that closure.
- The preflight builder does inventory the whole `tuntun_core` source tree
  (`scripts/build_preflight_runtime.py:93,523`), so its service source is indirectly
  authenticated by candidate preflight hashes. Its dependency list (`:82`) is
  limited to cffi/cryptography/pydantic-related packages, not the service's FastAPI,
  SQLAlchemy and other runtime dependencies. No service launch uses this closure.
- `trusted_commands.TrustedCommandRegistry.prepare(argv)` (`:569`) launches only
  isolated `python -I -S -m tuntun_core.cli` or fixed system commands.
  `CommandRunner.run_prepared(prepared)` (`:612`) and the signed source policy
  enforce a 30-second finite-command lifetime. Promoting it to a daemon changes
  launch policy, packaging and process/resource ownership; it is not a status edit.
- `_current_release_path(layout)` (`lifecycle.py:2514`) rechecks its symlink inode
  and directory snapshots during that observation. It cannot tie a later link
  target to an older running process. Open descriptors pin inodes, not immutable
  bytes; installed file modes 0400/0500 are not an owner-proof immutable closure.
- `verify_protocol()` (`runtime_control.py:299`) uses PID liveness plus echoed
  PID/protocol/listeners over HTTP. There is no process-generation token, binding
  of the responding socket to that process, or verified executing-code identity.
  PID reuse, an old status file and a switched current link need explicit rejection.
- `scripts/run_release_ceremony.py:1136` also writes `release-manifest.json`, but
  as unsigned `tuntun.installed-release.v1` containing commit and artifact hash.
  `_verify_evidence_pending_install` (`:1072`) authenticates it against external
  qualification and the actual tree during that ceremony. Service startup has
  neither that verified result nor its evidence. Do not substitute this schema
  for the pinned signed candidate, or accept a manifest's self-asserted tree hash.

## Concrete connected integration, after launch ownership is selected

The producer must be the real launchd service admission path, covering both direct
launch and `service run`. It must consume one descriptor-held candidate manifest
under the existing pin, bind its full authenticated runtime inventory to the code
actually launched, and retain that binding throughout the daemon lifetime.
The result should own verified commit/tree, manifest digest, closure identity,
release-directory identity and process generation. Values from argv/environment,
an unsigned disk record, or a caller-constructible identity are not authority.

Thread that verified admission result through `lifecycle.service_main` /
`run_production_service_runtime` into `ProductionServiceRuntime`; publish its
identity from the same `ServiceRuntimeStatus` to disk and `/health/protocol`.
Do not rediscover `current` in the producer after admission. The status command's
real consumer must compare the live process generation and release identity with
the authenticated admitted closure and a stable current-link observation before
printing only its commit. Restart, link switch, digest/closure change, stale disk
status, missing identity and any observation race must fail closed without output.
Process/current checks need revalidation around the live exchange; PID alone
cannot serve as the generation. This is observational evidence at that instant,
not a promise that the process or current link cannot change after return.

The unresolved boundary is the authenticated daemon launch/closure and live
process binding, including script/interpreter handling and lifetime ownership.
Current finite-command descriptors cannot simply be passed into the existing
console-script launch to fill that gap. Coordinate this with the pending sole-Core
runtime/launcher design; no source evidence establishes an already-produced native
service artifact that would justify a separate native-only success branch.
