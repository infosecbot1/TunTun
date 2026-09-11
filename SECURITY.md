# Security Policy

## Supported Scope

This repository currently supports a Phase 1-only standalone preview implementation path. Production P1R0 remains deferred until the frozen-commit ceremony described in the release plan. Preview tooling is tested with synthetic fixtures only.

## Reporting

Please send private vulnerability reports to the repository owner before opening a public issue. Reports should include the affected commit, observed behavior, and a minimal reproduction using synthetic data.

Security reports must not include household credentials, private family evidence, biometric material, recordings, model prompts, memory contents, or child data. The release evidence tooling is designed so no conversation content in security reports is required.

## Release Boundaries

Release-candidate assembly is offline and local. It verifies already-qualified bytes, signed evidence hashes, the contained P1R0 approval envelope, and Reachy archive sidecars. It does not publish artifacts, mutate GitHub releases, contact providers, use Keychain, or collect hardware evidence.

## Disclosure Expectations

Do not publish exploit details until the owner has acknowledged the report and a fix or mitigation has been prepared. If a report depends on private household state, replace it with synthetic fixtures before sharing.
