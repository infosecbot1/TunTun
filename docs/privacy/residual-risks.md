# Phase 1 Residual Risks

This register records risks that remain after the controls in the threat model. “Accepted for
private beta” still requires the final owner P1R0 receipt bound to the exact frozen commit and
evidence hashes; this document alone accepts nothing.

| ID | Residual risk | Current mitigation | Release treatment | Future reduction |
| --- | --- | --- | --- | --- |
| RR-01 | A software mute/privacy indicator cannot prove electrical microphone disconnection. | Independent stop phrase/input, bounded capture state, visible/audible state and physical frozen-build tests. | Owner-visible limitation; any failed stop/capture test blocks. | Hardware mute/power attestation if Reachy exposes a trustworthy signal. |
| RR-02 | An unlocked same-user process can inspect application memory or invoke user-authorized Keychain operations. | Dedicated process surface, fixed launcher/environment, least privilege, short-lived buffers and receipts. | FileVault/Keychain/process checks required; unexplained process or path state blocks. | Dedicated host/account or secure enclave-backed narrowly scoped keys. |
| RR-03 | FileVault protects powered-off storage, not an already unlocked Mac; swap/crash artifacts may contain plaintext. | SQLCipher, no plaintext fallback, bounded buffers, private-data/sandbox scans and encrypted external-storage guidance. | Scanner residue or plaintext sentinel blocks. | Dedicated encrypted volume, hardened swap policy and memory-locking where supportable. |
| RR-04 | OpenAI may retain/provider-process data despite `store=false`, including abuse monitoring or prompt-cache state. | Consent, minimization, redaction, no verbatim local retention and provider-policy owner review. | Cloud route remains optional; missing current policy evidence blocks production cloud activation. | Qualifying contractual zero-data-retention controls or a capable local model. |
| RR-05 | Provider or public-web output may be wrong, biased, unsafe or prompt-injected. | Closed output schema, source/citation gates, child/guest zero-call rules, action confirmation and adversarial evaluation. | Critical safety/evaluation failure blocks; answers remain advisory. | Broader multilingual household evaluation and local retrieval. |
| RR-06 | Reachy OS/daemon compromise can act as the commissioned robot until detected and revoked. | mTLS/device signatures, sequence checks, pinned generation, firewall, competing-controller latch and recommissioning. | Any identity/firewall/replay discrepancy blocks. | Hardware-backed device keys and measured boot if available. |
| RR-07 | Face/voice recognition can misidentify a person and has spoofing/bias risk. | It is personalization-only, confidence/ambiguity guarded, never an authentication factor; sensitive actions use owner passkey. | Family calibration required before enabling; ambiguity falls back to guest/no-memory behavior. | Liveness and broader per-household calibration in a later phase. |
| RR-08 | Owner-exported profile or backup files can be copied outside Tuntun custody. | Encrypted backup format, one-time authenticated download, secret fields excluded from profile transfer manifest. | UI/runbook warning; Tuntun makes no deletion claim for owner-made copies. | Optional managed encrypted NAS/SSD policy and export expiry inventory. |
| RR-09 | A compromised maintainer or signing account can produce malicious but correctly signed artifacts. | Independent review, reproducible builds, lock/license/SBOM scans and separate publication authorization. | Reproducibility/signature/review mismatch blocks. | Multiple independent signers and hardware-backed threshold approval. |
| RR-10 | Family beta may reveal usability, latency or culturally specific Hindi/Hinglish child-safety gaps. | Supervised staged owner/adult/child trial, local fallback and feedback/incident review. | No unsupervised child use; P1R0 requires completed staged evidence without resets. | Ongoing opt-in evaluation and later guarded-learning improvements. |

Qwen, remote access, home automation, camera/NAS surveillance and internet-facing administration
are not residual Phase 1 risks because they are outside the authorized Phase 1 feature surface;
their accidental presence is a release blocker.
