# Release-script fixture correction v2 report

Status: **PREPARED / AWAITING ROOT RUNTIME AND STATIC VERIFICATION**

## Root-provided v2 red evidence

Root's v1 affected run `70159` completed as `6dae0e`, exit 1, with `39 passed`
and `1 failed`. The thirteen migration-schema failures from the original run were
resolved. The remaining failure occurred when
`release_verification_dependencies` opened the helper-generated
`latency_approval.database` as plain SQLite and received `file is not a database`.
The helper creates that latency section whenever `database_path` is supplied, while
the corrected test database is the full-head encrypted SQLCipher fixture.

Root's Ruff observation `c34424` additionally required the fixture re-export alias
to occupy its own import block and identified three formatter-owned expressions.
These observations are root-provided; this source-only agent did not execute runtime
or static tools.

## v2 correction

The two v1 source paths were reopened, corrected, and frozen again:

- `tests/acceptance/test_release_action_approval.py`
- `tests/acceptance/test_release_ceremony_family_actions.py`

The composition test now assigns
`raw["latency_approval"]["database"] = common["database"]`. Thus latency,
family-review, and P1R0 approval all use the identical mapping for the same migrated
encrypted fixture: database kind `sqlcipher`, the path discovered through read-only
`PRAGMA database_list`, and the `tuntun.database` / `root-v1` synthetic-key lookup.
All other helper-generated latency fields, including its expiry, remain unchanged.

In both modules, `head_sqlcipher_engine as head_sqlcipher_engine` now occupies a
separate explicit re-export import block. The action-close `asyncio.run` expression
and the composition `database_rows` and `main_database_paths` expressions match the
formatter shapes reported by root. No production/global fixture source, approval
authority, tampering check, result assertion, cleanup assertion, or async-lifetime
assertion changed.

## Cumulative frozen evidence

The v2 diff is cumulative from the original exact before-images, not from v1. It was
independently regenerated from those before-images and the v2 sources and
authenticated byte-for-byte with `cmp`. It contains exactly the two source paths.

| Artifact | SHA-256 |
|---|---|
| `.superpowers/sdd/release-script-fixture-before/tests/acceptance/test_release_action_approval.py` | `270742a0cde5e57c40f293b89e51d903792af14d28b9e0750882bfb60416ffbb` |
| `tests/acceptance/test_release_action_approval.py` | `711f1390a1a32b711e6cae5d116f2f7af8b7e77a452ce004bba65ba3804bbc72` |
| `.superpowers/sdd/release-script-fixture-before/tests/acceptance/test_release_ceremony_family_actions.py` | `941a5a662c52cc05d05780df7ef5afdbb36e4840f546729ed60ff06ba38c17a8` |
| `tests/acceptance/test_release_ceremony_family_actions.py` | `fb65e1b6222121a108009e1937fa0f161c44a34e2d17d9b3216fd15085f38bf2` |
| `.superpowers/sdd/release-script-fixture-correction-v2.diff` | `d20c40b12ef41113db252d057412f0c09d0ea390f36657d526939cb758dab6dc` |

The original v1 evidence is preserved unchanged:

| Immutable v1 artifact | SHA-256 |
|---|---|
| `.superpowers/sdd/release-script-fixture-correction.diff` | `9f521aea1a6c4280d0060cca9a5bfae62a9593cc443872fe6813dd49362e4e6a` |
| `.superpowers/sdd/release-script-fixture-correction-report.md` | `686292da8e7653d0b0fb75c391a57362d45e629f120f17791381fdd15db9581c` |

## Verification boundary

Per the explicit handoff, this agent ran no Python, imports, pytest, mypy, Ruff, SQL,
Node, Git writes, dependency/install, network, external-provider, device, credential,
or installed-database operation. No green result is claimed. Root retains sole
runtime and static-gate authority; the v2 sources are frozen pending those gates and
independent review.
