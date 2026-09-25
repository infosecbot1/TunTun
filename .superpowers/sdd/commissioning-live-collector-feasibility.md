# Live commissioning collector feasibility

Source inspection only, 2026-09-23. No execution, device inspection, credentials,
network, installed-state inspection, tests, or hardware qualification performed.
This supplements `commissioning-exchange-design-input.md`; paths are repository-relative.

## Concrete findings that change the implementation estimate

1. There is no hidden live ceremony behind the existing probe command.
   `apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py:9` accepts the fixed
   argv then returns 70; `cli/main.py:93` independently exposes another rejecting stub.
   `bootstrap/commissioning.py:75` also rejects. Both CLI surfaces need deliberate
   treatment; implementing only the standalone module leaves the public command dead.
2. The dispatcher really observes its EUID/account/home through `pwd.getpwuid` and
   rejects root or a principal/root mismatch (`scripts/reachy_a05_forced_dispatcher.py:2536`).
   That is reusable local-account evidence, but `status` merely echoes saved boot,
   authorized-key, dispatcher, capability and runtime hashes (:1188). It neither
   opens `authorized_keys` nor reads current boot identity or effective SSH policy.
3. Real runtime collection already exists: `reachy/probe.py:274` observes the exact
   `/venvs/apps_venv/bin/python3`, CPython 3.11/3.12 ABI, qualified `packaging` 26
   tags, installed metadata and imports. It checks the active SDK requirement accepts
   `websockets==15.0.1` (:409,525), and reads only fixed loopback daemon status at
   `127.0.0.1:8000/api/daemon/status` with strict HTTP/body bounds (:165).
   Its `network=False` parameter does NOT mean zero sockets: loopback is used.
4. This collector cannot produce the descriptor's complete `RuntimeEvidence` as-is:
   it returns digests, not tag/package observation tuples; it performs no offline
   scratch-venv install/removal. Its import deadline checks surround synchronous
   imports, so a stuck import is not forcibly interrupted. A bounded supervised
   worker and an explicit full observation return type are needed.
5. The production Task-0 capability collector is still incomplete. It records
   SDK/daemon compatibility as UNKNOWN (:1435); media tests, safety/local inputs,
   topology, SSH boundary, resources and RTC remain UNKNOWN (:1440-1488).
   Declared native audio formats are not observed playback/capture success.
   Its daemon artifact hashes a status observation, not installed daemon executable
   bytes (:1402). Do not silently reinterpret that digest as a binary measurement.
6. The current route descriptor is internally unsuitable for two OS collectors:
   `transport/reachy_local_ceremony.py:299` permits only Linux `ip` binary paths,
   but :431 requires that route to originate at the Core Mac. Existing Mac
   `deploy/preflight.py:81` only finds a default-route interface and its RFC1918 IP;
   it does not prove a gateway-free route to Reachy or its neighbor MAC.
7. No concrete Linux route/neighbor verifier was found under Edge source.
   `transport/secure_time.py:142` declares the verifier port and invokes it later;
   it supplies no implementation to reuse. `services/reachy/release_qualification.py:26`
   has a boot-identity runner, but every concrete runner method raises unavailable.

## Keeping the existing restricted SSH installation intact

`ssh_forced.py:344-395` selects public-key authentication, disables password and
keyboard-interactive methods, requests no TTY, and supplies no remote command.
The intended authorized key is `restrict,command="<python> <dispatcher>"`
(`docs/superpowers/specs/2026-08-31-reachy-a05-supervised-ptt-design.md:67`).
The dispatcher rejects nonempty SSH_ORIGINAL_COMMAND (:3685). Consequently:

- A successful pinned exchange is fresh key-authenticated access as the selected
  account; it is not proof that the server refuses other authentication methods.
  The current client disables those methods itself. Never derive password/default-
  password rejection from that successful connection or its client options.
- A local console login can coexist with a restriction on this particular SSH key.
  It requires an actual supported local login/recovery facility and login-capable
  account; neither fact is established by source. An SSH PTY cannot substitute for it.
- `_closed_exec_environment` (:3832) deliberately removes SSH_CONNECTION/SSH_TTY
  while setting a hardware opt-in. Thus absence of SSH environment is specifically
  expected in remote children. No helper child can claim console provenance using
  that absence, hardware opt-in, module argv, or the dispatch launch acknowledgement.
- Add a fixed local launcher `scripts/reachy_commission_local_launcher.py`, installed
  by the attended installer, that validates the active generation and launches
  `tuntun_edge.cli.reachy_commission` with inherited verified local terminal FDs.
  That module currently has no `main()` or `__main__` guard: add an explicit local
  entrypoint and include its source chain in generation validation before launching.
  Share factored handoff validation, not a new remote dispatch verb for the ceremony.
  The helper remains remote; only the independent local process consumes the code.
- Updating a bundle alone cannot teach the OLD dispatcher the exchange verb or
  new manifest keys. Current acceptance admits exactly two manifest key sets (:1486),
  three module/field pairs (:1737), and fixed source-entrypoint chains (:1787).
  Upgrade the fixed dispatcher through the existing attended installation/recovery
  procedure, refresh its binding, then activate the new bundle. `stage` is not an
  arbitrary dispatcher/self-install channel. Materializer :65-79 only emits that
  installation checklist; it does not implement a privileged upgrade service.

## Proposed concrete collectors and interfaces

These names are new implementation seams, not existing capabilities. Edge paths
below are under `apps/edge/src/tuntun_edge/`; Core paths under `apps/core/src/tuntun_core/`.

- `diagnostics/commissioning_linux.py`: `LinuxAccountBootCollector.collect(binding)`
  returns EUID/UID/GID/groups, passwd account/home, kernel boot UUID and process
  start identity; reuse dispatcher account checks, add bounded no-follow `/proc`
  reads. Bind both helper and console observations to the same boot and account.
- `diagnostics/console_linux.py`: `LinuxLocalConsoleInspector.observe_process(pid)`
  binds `/proc` start/session/controlling-TTY, actual terminal device/foreground
  process group, and OS login-session origin. Prefer a supported logind session
  query by PID with Remote=false and approved console/seat/TTY characteristics;
  do not trust XDG_SESSION_ID, argv or environment. Serial/no-logind systems need
  a separately qualified local-login implementation; unsupported origin rejects.
  Neither a logind dependency nor a Linux console inspector currently exists.
- `diagnostics/commissioning_runtime.py`: `ReachyRuntimeCollector.collect(binding)`
  wraps the live compatibility observations and immutable runtime/manifest binding;
  `OfflineScratchImportCollector.collect(wheel_fds)` uses only the two validated
  project wheels with fixed offline `--system-site-packages`/`--no-deps` installation,
  complete imports, bounded worker lifetime, and verified cleanup. No user command,
  wheel URL, install target, pip configuration, or extra dependency is accepted.
  The scratch proof is new work, not satisfied by the dispatcher's sealed imports.
- `diagnostics/commissioning_network_linux.py`: `LinuxPeerRouteCollector.collect(core_ip)`
  obtains kernel route, selected source/interface/prefix and neighbor/link identity
  via a bounded rtnetlink reader, plus forwarding/bridge/interface observations.
  This avoids adding an unpinned `ip` executable; rtnetlink support is new code.
  Core `adapters/reachy/commissioning_network_macos.py` supplies
  `MacPeerRouteCollector.collect(reachy_ip)` using validated fixed Darwin tools/APIs.
  Introduce OS-specific observation models in the new exchange contracts and
  normalize their actual facts; do not fake Linux `scope link` output on Darwin.
- `diagnostics/commissioning_ssh_linux.py`: `LinuxSshPolicyCollector.collect(binding)`
  observes the exact key restriction, host public-key fingerprint and effective
  server policy for the actual principal/source/local-address connection tuple.
  Full Includes/Match policy and running daemon/config identity must be accounted
  for; parsing one sshd_config file is insufficient. Unreadable policy, privilege
  policy, or daemon state needs `PrivilegedCommissioningObservationPort` with fixed
  query kinds and nonce-bound responses. Such a privileged provider is absent.
  Core `adapters/reachy/commissioning_ssh_checks.py` owns a separate fixed
  authentication-method observation; it must not weaken the normal pinned bridge.
- `transport/physical_code.py`: `LocalPhysicalCodeConsumer.consume(challenge, tty_fd)`
  accepts input only after console provenance and rendezvous binding succeed.
  Existing `ReachyOneTimeCodeReceiptRepository` (:473) has useful no-follow,
  owner-only, fsync + exclusive hard-link publication for one-use receipts, but
  its receipt contains only a code-derived ID. Add attempt/boot/transcript/expiry
  binding. Current descriptor-hash comparison (:670) neither generates a code nor
  establishes where a person saw it. There is no source-backed vendor display,
  button, manufacturing-code, or physical-code issuance adapter to call.

## Dependencies and qualification that source cannot settle

The bundle contains exactly two pure project wheels (`build_reachy_a05_bundle.py:26`);
no third-party wheel can be smuggled into this extension. Runtime imports require
SDK, websockets, numpy, gi, packaging and project dependencies already available
on the accepted interpreter. Edge pyproject also requires cryptography and Typer.
Use stdlib OS interfaces or explicitly qualify any new OS/library dependency.
The existing Core trusted-command manifest lists Linux x86_64 only and just
uname/id/stat (`deploy/trusted_commands.py:44-62`); it is not a ready Reachy
ARM console/SSH-policy command runner. Mac console evidence can reuse
`services/auth/local_presence.py:120`: Security/Quartz session observations and
LocalAuthentication are stronger existing evidence than a TTY flag.

Installer authority is required to provision `/run/tuntun/...` on every boot,
the fixed local launcher and `/etc`/`/var/lib` roots; the non-root helper cannot
assume it may create their parents. Existing descriptor readers require the
configured non-root owner and mode 0700/0600 (:737,955); they cannot authenticate
root-owned policy evidence merely by reusing the same reader.

Hardware attendance must establish available local console/recovery access,
the accepted login account and terminal origin, actual runtime/daemon dependencies,
kernel peer-inspection support, readable or privileged SSH/privilege evidence,
and a real code issuance/display path. A code shown on an authenticated Mac and
typed at an authenticated Edge console is a possible dual-local ceremony, but
selecting that origin must be explicit; it is not evidence of a vendor robot
display/button or a hardware-backed secret. DHCP reservations and ASUS/BE800
physical attachment also require authoritative router/installation observations;
current IP/neighbor state cannot prove reservation persistence or cable absence.
Host observations cannot alone prove an unreachable secondary listener from every
network vantage. None of these missing facts may become saved Literal[True] fields.

Conclusion: the fixed helper can reuse substantial launch/runtime/file machinery,
but full live production assurance is not a transport-only addition. Console and
code delivery, effective SSH/privilege observation, two-OS topology collection,
scratch installation and missing capability collectors remain concrete work and
hardware qualification dependencies. The same-UID limitation in the earlier
design remains; none of these proposed interfaces creates process attestation.
