# Accounting constructor caller slice A — source-only handoff

Date: 2026-09-23

Status: mechanically prepared and frozen for the primary accounting author's combined verification. This is not a runtime-readiness or passing-tests claim.

## Caller inventory

All 78 full `build_task1_identity_container(...)` constructions in the 12 owned paths now obtain their factory and authentic matching `BudgetGuard` together from `build_test_task1_accounting_factory(engine, clock, keys)`, then pass that exact guard through `budget_guard=`. Existing clocks, keys, authority keywords, assertions, and cleanup remain in place.

| Path | Full identity callers |
| --- | ---: |
| `tests/integration/actions/test_action_repository.py` | 2 |
| `tests/integration/actions/test_external_execution.py` | 1 |
| `tests/integration/data_lifecycle/test_export_delete.py` | 10 |
| `tests/integration/faults/state_boundary_support.py` | 1 |
| `tests/integration/identity/test_enrollment_sql.py` | 11 |
| `tests/integration/identity/test_local_authentication.py` | 40 |
| `tests/integration/identity/test_profile_consent_migration.py` | 1 |
| `tests/integration/memory/test_child_memory_proposal_authority.py` | 1 |
| `tests/integration/storage/test_child_trial_consent.py` | 3 |
| `tests/integration/storage/test_enrolled_face_templates.py` | 4 |
| `tests/integration/storage/test_family_consent_release_runtime.py` | 3 |
| `tests/integration/storage/test_owner_approval_evidence_producers.py` | 1 |

Explicitly preserved boundaries:

- Enrollment's reopened factory-only repository check remains on `build_task1_sqlcipher_uow_factory`.
- Profile-consent's base `_build_sql_uow_factory` and three direct factory-only repository uses remain on the base builder; only the full-identity helper moved to the accounting helper.
- Child-trial's factory-only repository-capacity test remains on the base builder.
- Enrolled-face-template coverage that deliberately constructs a raw `AsyncUnitOfWorkFactory` to prove absent facades remains unchanged.
- Local-authentication's peer factory receives its own separately returned matching guard.

Unresolved cases: none found in the owned paths.

## Provenance

| Path | Dirty-before SHA-256 | Final SHA-256 |
| --- | --- | --- |
| `tests/integration/actions/test_action_repository.py` | `9aa2e225e4eae4deee5e2d6e574b0aec67816329beec9763c85b11fc61f953fa` | `498a2da589abdee7e52277db0ee93cc2672ae5fdce66ed7940a52879cb50f2c4` |
| `tests/integration/actions/test_external_execution.py` | `94b3e5f0c552a89f9b7207faf58391c69d247fe5bc2cfae639e03abcb1d9c930` | `ce7bfe7bae231add44e763d20ccba5acc8bf8d96e09a019f8720cf6bc91aaf83` |
| `tests/integration/data_lifecycle/test_export_delete.py` | `5d4121d9eeb7e6c49c8ea78144355d2ec9a206460abc51d8abb86ed03f19216f` | `d4aee98ea2b2cb45f708c14df187381a046140ce8a0dc50a1c797092f242cec0` |
| `tests/integration/faults/state_boundary_support.py` | `abcbba826aa227a90518c00feaab16450987fad9b8b10e6b346b4ba817b5cd40` | `c8f90ca70d49a23904aa8680288e005120ebfc1d95648c49b10dca5f0082b19a` |
| `tests/integration/identity/test_enrollment_sql.py` | `0f29a193270a15682097a69822b2ce38053a770029f6bf7d59e34461e1878c07` | `1c8882b6c36a73c6e1242f92191c561951ca798d7b64afae3ec3682c44c62914` |
| `tests/integration/identity/test_local_authentication.py` | `1b13dcef19974b752e6054a5dc84f6643c014a8f5af611b4e238faeb028aefc1` | `dcaf866837e2430f83ac65de5b02c01c34eaa86188a785493dd58d6f5bfeb406` |
| `tests/integration/identity/test_profile_consent_migration.py` | `db20fe5628bd9ee0fdc3b78a427f7f422e0cffec700b0fe4a70168714f8e6894` | `dbc9e103acf5d672ae39d9e882cb67a6f5cbb46d1d03be055e119775c737aa8d` |
| `tests/integration/memory/test_child_memory_proposal_authority.py` | `65abd9be5376dbcb5eb85c60fc039a664b990f334d99d5e23bd0de0d666e8d80` | `ae043d51c95ce1f4cf751a80547d6c54e12fc82673d4435de95f35d5952fc01a` |
| `tests/integration/storage/test_child_trial_consent.py` | `03234574e11dee3f78aba1a870048a34e4412da4271689d94a5321baba89ad8f` | `efc9cfffec5fa8543bd979a8c2ec08161910937455572cbbe95087d0fc686281` |
| `tests/integration/storage/test_enrolled_face_templates.py` | `a858ee51234e0b94dd2eb56963ba5c118e596ecd7dc602628691985176698e77` | `52891a9995618db766f661363aef983827bc05bc4195045cd258b4c2855eb2f1` |
| `tests/integration/storage/test_family_consent_release_runtime.py` | `a52b52ebbcb1e74c4229707a0e9c7b962d2ed8e0b521e4053009bcbb73de0cc0` | `5544005af9a424edec1600adeb56c7fc3d48da2eb9b141fba49c2f24495ab8c2` |
| `tests/integration/storage/test_owner_approval_evidence_producers.py` | `f47a4e9405c00439dfddab19cac5047a7ece92d89de1b71da83c3cf63c259c95` | `9701aef76134ddc6027bb84e364dfcde0a35d7eae7f12126214b40b66f70054f` |

The immutable before copies are under `.superpowers/sdd/accounting-caller-slice-a-before/`. The exact dirty-before review artifact is `.superpowers/sdd/accounting-caller-slice-a-review.diff`, SHA-256 `0a9271726de15641901c2d1aafb0803b13b61a3963831fb967f767698cf50c0f`.

## Verification boundary

Only shell reads, `rg`, SHA-256 hashing, and read-only before-copy diffs were used. Per lane authority, no Python/application import, test, static check, SQL, runtime, migration, Git, Node, network, or external action was run. The primary accounting author owns combined execution and acceptance.
