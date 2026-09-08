# Phase 1 Privacy and Security Threat Model

## Release rule

Phase 1 is a local-first, supervised family beta. A critical/high finding, a configured
block code, an undocumented observed network flow, a missing required listener, an
unexpected listener or egress destination, an invalid audit chain, or a failed privacy,
child-safety, authentication, or motion check blocks release. A suppression is valid only
when a live verifier reopens an exactly bound, already-consumed owner-passkey grant for
`security.finding.suppress`; a timestamp written into a findings file is not authority.
The suppression verifier binds security-policy version `1.0` in the action parameters while
requiring the independently versioned production action binding `phase1-v1`; neither version
may be substituted for the other.

## Assets

- Raw microphone audio, transient camera frames, transcripts, model prompts and outputs.
- Per-person profile, consent, memory, child/guardian, session and persona state.
- SQLCipher databases, encrypted backups, one-time exports and their integrity metadata.
- API/provider credentials, household CA material, Reachy keys and macOS Keychain roots.
- Action, authentication, privacy, provider, budget, audit and release-evidence receipts.
- Model weights, signed manifests, dependency locks and reproducible release artifacts.
- The inherited Foundation assets include the SQLCipher database and Keychain roots.

## Actors

- Owner, adult family member, guardian-supervised child, guest and local administrator.
- An unauthenticated LAN peer, compromised browser tab, malicious web result or provider.
- A different local macOS account, same-user malware, stolen powered-off or unlocked Mac,
  and a stolen/reimaged Reachy Mini.
- A compromised dependency, model artifact, CI runner, release artifact or DNS/network path.
- A faulty or competing robot controller able to replay, delay or reorder commands.
- The inherited role taxonomy includes the owner, family subject, and Guest, while the local
  filesystem attacker model includes an account under a different EUID.

## Trust boundaries

The release model retains the human-readable Foundation boundaries Reachy ↔ LAN ↔ Mac,
browser ↔ owner API, Mac ↔ provider, and build ↔ dependency and model sources. The table maps
those boundaries to stable machine-facing identifiers.

| Boundary | Asset and attacker | Representative abuse | Enforced control | Residual risk | Control owner | Required release proof |
| --- | --- | --- | --- | --- | --- | --- |
| `reachy_hardware_daemon_edge` | Microphone/camera/motion against a faulty or competing daemon | Capture outside a grant, replay motion, continue after privacy/stop | Current-generation commissioning, mTLS, signed/HMAC frames, sequence/replay checks, bounded media grants, independent stop and error-safe latch | Software privacy indication cannot prove physical microphone power removal | Edge/runtime | Physical capture-window, stop, disconnect/reconnect, replay and competing-controller tests on frozen bytes |
| `lan_pairing_ssh` | Reachy install identity against a LAN peer or stolen host key | Password login, DNS redirection, arbitrary SSH command | Numeric RFC1918 reservation, pinned host key, key-only non-root account, forced bounded dispatcher, no router port forwarding | A compromised Reachy OS can act within the commissioned device identity until revocation | Owner/deployment | Local ceremony receipt, negative password/default-password probe, firewall and neighbour evidence |
| `mac_account_keychain_filesystem_process` | Database/provider/root keys against another account or same-user malware | Read key material, swap a control file, inject a process/environment override | Keychain access control, FileVault prerequisite, owner/root-only paths, descriptor/no-follow reads, inode revalidation, fixed environment and native launcher | Unlocked same-user malware or memory inspection can still observe plaintext in process memory | Core/deployment | Keychain probe, FileVault state, path/ACL scan, native-launcher and process-inventory evidence |
| `browser_admin_session` | Owner mutations and private projections against a LAN peer or hostile tab | CSRF, host-header confusion, DPoP replay, oversized parser input, cached export | Loopback by default; optional exact LAN HTTPS origin; direct-peer/Host/Origin checks; passkey step-up; DPoP/session binding; 1 MiB input and 64 KiB error caps; `no-store`; one-time downloads | A compromised authenticated browser can act with that session until expiry/revocation | Owner API | Listener scan, negative origin/peer tests, WebAuthn ceremony and browser artifact scan |
| `sqlcipher_backup` | Canonical state, backup keys and exports against disk theft or rollback | Plaintext fallback, forged archive, WAL inconsistency, clobber a replacement database | SQLCipher-only open, Keychain roots, authenticated chunked backup, exclusive restore quiescence, WAL/SHM handling, inode-safe atomic publication, one-time export | Exported files are outside Tuntun custody after owner download | Storage/lifecycle | Wrong-key/tamper tests, backup scan, crash/rollback campaign and real restore drill |
| `model_weights` | Local ASR/model code against malicious model archives | Path traversal, unexpected code, startup download, substituted weights | Signed/hash-pinned manifest, bounded archive extraction, fixed source, explicit install command, no startup download | Upstream model behavior can be biased without violating artifact integrity | Model governance | Offline boot plus manifest, license, archive and digest verification |
| `openai` | Audio and minimized prompts against provider/account/network compromise | Retain content, redirect/proxy exfiltration, retry duplicates, unbounded response | Exact `https://api.openai.com/v1`, TLS, no redirects, no ambient proxy/base URL, zero SDK retries, bounded deadlines/bytes, consent/budget receipts, `store=false` | `store=false` is not a contractual zero-retention guarantee; account/provider policy still applies | Provider gateway | Client-construction tests, observed egress, provider policy record and owner acceptance |
| `qwen_disabled` | Sanitized reasoning input against an unapproved second provider | Silent fallback or activation without comparative review | No production activation/composition in Phase 1; fail-closed route checks; endpoint absent from egress allowlist | Future activation adds jurisdiction, retention and account risks | Provider governance | Feature-absence scan, route denial and observed-egress evidence |
| `prompts_model_outputs` | Profile/memory context against prompt injection or cross-profile disclosure | Model emits internal IDs/actions, remembers unissued subject, leaks another person’s memory | Server-built minimized context, pseudonymous provider refs, strict output union, server-only proposal mapper, provenance receipts, policy/action confirmation | A permitted response can still be socially inappropriate or factually wrong | Conversation/policy | Cross-profile, child-safety, structured-output, memory-ref and adversarial evaluation suites |
| `source_supply_chain_ci` | Release bytes against dependency or build compromise | Lock drift, secret/family fixture, unsigned artifact, irreproducible build | Locked hashes, allowlists/licenses, secret/private-data scanners, deterministic generators, signed manifests, two clean builds and final frozen-commit ceremony | Developer account or signing-key compromise can produce malicious but correctly signed bytes | Maintainer/release | SBOM/license/lock scans, reproducibility comparison, signature verification and independent review |

## Foundation mitigations

- Task 3 private-data and structural scans continue to fail closed on unsafe paths and
  artifacts; strict contracts, explicit authorization receipts, manifest hashes and audit triggers
  constrain every boundary.
- The maintainer-only fixture writer rejects group/world-writable creation parents and
  non-owner write ACLs, proves a stable process umask, and retains the parent descriptor and
  lock throughout publication.
- Darwin rejects `ACL_TYPE_EXTENDED` ACLs. Linux accepts only the inspected POSIX-ACL
  filesystem set; non-POSIX ACL filesystems are unsupported when their semantics cannot be
  proven safe.
- Creation parents exclude non-owner writers. Concurrent noncooperative same-EUID filesystem mutation
  remains outside that narrow writer boundary, and cooperating writers must
  honor the retained parent-directory flock.

## Out of scope

- Router port forwarding, a public admin API, public domain exposure and remote write access.
- Background camera surveillance, Reolink/NAS recording and cloud camera upload.
- Unsupervised child use, autonomous purchases/messages/locks or unrestricted home automation.
- Qwen production fallback and face recognition as an authentication factor.

These may be designed in later phases but must not appear in the Phase 1 listener, action,
provider or egress surface.
