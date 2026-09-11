# Contributing

Thank you for helping with Tuntun. The current contribution target is the Phase 1 simulator and release-candidate toolchain.

## Development

1. Create an isolated branch or worktree.
2. Run `make bootstrap`.
3. Run focused tests for your change.
4. Run `make check` before proposing release-facing work.

Use synthetic fixtures. Do not add household data, credentials, provider tokens, Keychain material, model weights, or production evidence.

## Release-Facing Changes

Release tooling must remain offline, reproducible, and explicit about what has not happened. A release-candidate assembler may verify already-qualified bytes; it must not rebuild those bytes, publish artifacts, sign production evidence, or collect new hardware/provider evidence.

## Code Style

Python code uses Ruff and strict mypy for package sources. Frontend code uses the workspace pnpm tooling. Keep changes small, tested, and scoped to the relevant phase contract.
