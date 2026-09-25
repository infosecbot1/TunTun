# Release-script fixture correction report

Status: **PREPARED / AWAITING ROOT RUNTIME AND STATIC VERIFICATION**

## Scope and diagnosis

This is a source-only correction to the two acceptance modules already owned by the
release-script typing brief:

- `tests/acceptance/test_release_action_approval.py`
- `tests/acceptance/test_release_ceremony_family_actions.py`

The prior acceptance fixture was `tests.identity_support.migrated_sqlcipher_engine`,
which is a historical partial-schema plain-SQLite fixture. The current release action
environment requires the genuine migration-head schema through migration `0022`.
Root's affected runtime run `40155 -> b3f3f8` supplied the genuine red evidence:
`13 failed, 176 passed, 1 warning`; all 13 failures reported the missing
`action_proposals.approval_evidence_format` column. Root separately observed the
schema-only missing-four-table red (`89972/f090d6`, exit 1) while the actual migration
head remained `0022`.

## Correction

- Both modules explicitly re-export and consume the existing
  `head_sqlcipher_engine` fixture from
  `tests.integration.actions.test_external_execution` as an `Engine`.
- The action-approval tests pass that full-head engine directly; only obsolete
  `.engine` wrapper access was removed.
- The production-composition test obtains the SQLCipher fixture's actual main
  database path through read-only `PRAGMA database_list`, because the creator's
  `engine.url.database` is `None`.
- Both family-review and P1R0 approval sections now use database kind `sqlcipher`
  with the actual path and `tuntun.database` / `root-v1` key lookup.
- The existing fixture's synthetic `_SQLCIPHER_KEY` is base64-encoded and appended
  to the existing scratch static-file secret document, which is rewritten with the
  canonical serializer. No real secret is introduced.
- Authorization, tampering, result, cleanup, and async-lifetime assertions were not
  weakened or removed. No production or global fixture source was edited.

## Frozen evidence

Exact current before-images were created with `apply_patch` before either source was
edited and authenticated byte-for-byte with `cmp`. The first before-image includes
root's already-present format-only edit. The separate
`release-script-typing-format-before/` artifacts remain untouched.

| Artifact | SHA-256 |
|---|---|
| `.superpowers/sdd/release-script-fixture-before/tests/acceptance/test_release_action_approval.py` | `270742a0cde5e57c40f293b89e51d903792af14d28b9e0750882bfb60416ffbb` |
| `tests/acceptance/test_release_action_approval.py` | `d93f26de9d8366d0c0f03b560afdc904a053946785a52ce0e6586fbe0f67cc8a` |
| `.superpowers/sdd/release-script-fixture-before/tests/acceptance/test_release_ceremony_family_actions.py` | `941a5a662c52cc05d05780df7ef5afdbb36e4840f546729ed60ff06ba38c17a8` |
| `tests/acceptance/test_release_ceremony_family_actions.py` | `7441f8046a9854d81cd5c490788c783ac12c0a68566dbf69ffdb39bc6ebb4486` |
| `.superpowers/sdd/release-script-fixture-correction.diff` | `9f521aea1a6c4280d0060cca9a5bfae62a9593cc443872fe6813dd49362e4e6a` |

The frozen diff is 236 lines and contains exactly the two source paths above. It was
independently regenerated from the frozen before-images and current sources, then
authenticated with `cmp`. Source inspection found no remaining
`migrated_sqlcipher_engine` or `engine.url.database` reference in either target.

## Verification boundary

Per the explicit handoff, this agent ran no Python, imports, pytest, mypy, Ruff, SQL,
Node, Git writes, dependency/install, network, external provider, device, credential,
or installed-database operation. The red runs above are root-provided observations,
not executions by this agent. No green result is claimed. Root retains sole runtime
and static-gate ownership; the two corrected sources are frozen pending those gates
and independent review.
