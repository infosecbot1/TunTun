# Architecture Overview

Tuntun is a local-authority family assistant. Phase 1 centers on an owner-approved Mac, a Reachy Mini Wireless surface, local encrypted household state, explicit action authority, and simulator-first development.

## Phase 1 Preview Boundary

This repository prepares a Phase 1-only standalone preview candidate. It does not approve the full six-phase program, does not publish a release, and does not bypass the later whole-program gates.

Production P1R0 remains deferred until the post-Task-10 frozen-commit ceremony. Until that ceremony has completed, release tooling and documentation are implementation evidence only.

## Runtime Shape

- The Core host is the authoritative local service boundary.
- The owner console and simulator use typed contracts and synthetic fixtures.
- Reachy packaging is copied as a closed archive with adjacent checksum and manifest sidecars.
- Household state, credentials, memories, and biometric material stay outside release artifacts.

## Release Candidate Shape

The release candidate is an immutable directory containing `release-candidate.json`, `SHA256SUMS`, signed evidence artifacts, qualification output, SBOM/license/model inventories, provenance, and the Reachy package triple. The assembler verifies bytes that already passed qualification; it never rebuilds or publishes them.
