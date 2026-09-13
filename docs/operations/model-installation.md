# Model Installation

The public repository does not distribute model weights. Model weights are governed downloads and must be obtained from their upstream projects or providers under their own terms.

Phase 1 defaults to the simulator path. Qwen is disabled by default and must not be enabled by release-candidate assembly.

For any model installation, record:

- source URL or package identity,
- license or terms reference,
- SHA-256 digest,
- storage path outside the public repository,
- route that uses the model,
- owner approval or disabled-state evidence.

Never commit downloaded weights, private prompts, household transcripts, or provider credentials.

## Edge Local-Inference Bundle Installation

The Reachy Edge loader accepts only an already pre-signed, governed local-inference bundle. Operators can verify the bundle without writing local state:

```bash
tuntun-edge local-inference verify-bundle \
  --bundle /owner-private/path/local-inference-bundle.zip \
  --trust-key-sha256 <expected-ed25519-public-key-sha256>
```

Publication to the fixed Edge loader root is a separate explicit mutation:

```bash
tuntun-edge local-inference materialize \
  --bundle /owner-private/path/local-inference-bundle.zip \
  --trust-key-sha256 <expected-ed25519-public-key-sha256> \
  --expect-current-generation none \
  --approve-local-state-mutation
```

For an update, replace `none` with the exact positive generation currently installed. Test and rehearsal runs must pass a temporary `--install-root`; production defaults to `/opt/tuntun/edge/local-inference`.

These commands do not sign assets, download weights, load a native runtime, exercise hardware, contact a provider, or make a model-quality or physical-POC acceptance claim. They only verify and materialize a bundle whose external governance signatures already exist.
