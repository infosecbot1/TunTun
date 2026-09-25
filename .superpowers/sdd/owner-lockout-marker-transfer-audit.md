# Owner-lockout marker transfer audit

Source-only continuation checkpoint. No imports, execution, tests, Git, or production edits were performed by this audit. ROOT separately reports local five GREEN, four compatibility selectors GREEN, and strict mypy clean; those are ROOT results, not independent runtime verification here.

## Decision

One additional narrow composition correction is required: append `_CredentialStepUpGrant.revoked_at: datetime | None` **without a default**. Keep the approved `authority_retired_at: datetime | None = None` defaults on `PreparedMutationRecord`, `StagedActionProposal`, and `PersistedActionProposal`. Their existing adapters construct those records after worker results have crossed as scalar containers/packed bytes. No facade relaxation, new transfer mechanism, or test matrix is required.

ROOT's already-applied `_GrantState.revoked_at` required-field correction is present at `services/auth/local.py:151`; its sole constructor remains `_grant_from_row` at 1817. Do not reverse it when composing the frozen main plan's general default-field instruction.

All source paths below are relative to `apps/core/src/tuntun_core/`. Line anchors describe the inspected hashes, not future formatted positions.

## Exact transfer distinction

| Record | Actual current path | Marker treatment |
| --- | --- | --- |
| `_CredentialStepUpGrant` | `services/auth/owner_passkeys.py:1270` `_preflight_credential_grant` receives the actual record from `uow.run_sync` at 1284; sync `_require_credential_step_up_grant` at 1903 returns it. | Required nullable field; no `= None`. |
| `PreparedMutationRecord` | `adapters/sqlcipher/owner_auth_repositories.py` `_lock_by_scope_raw` 1201, `_lock_by_proposal_raw` 1233, and `_lock` 1386 return scalar row dictionaries from `run_sync`, then call `_prepared_from_row` on the caller loop. `insert_once_in_uow` 1142 transfers only `_insert_prepared`'s integer rowcount and returns the input record afterward. | Keep default for fresh source constructors; strict SQL parser must explicitly supply marker. |
| `PersistedActionProposal` | `adapters/sqlcipher/action_repositories.py` `find_scope_locked` 389 receives a row dictionary; `lock` 410 receives packed bytes. Both call `_proposal_from_row` after `await`. Insert/update operations return rowcounts. Existing `_pack_action_proposal_values` 300 handles TEXT/NULL fields and does not exclude the new marker. | Keep default; strict SQL parser explicitly supplies marker. Do not change packing. |
| `StagedActionProposal` | `services/actions/proposals.py` `_to_staged` 636 constructs it on the caller loop after reading/opening the persisted proposal. | Keep default; explicitly copy the persisted marker. |

`adapters/sqlcipher/async_unit_of_work.py:378–389` applies `_reject_worker_result` to the operation's returned value. A record captured as an input to an insertion lambda is not thereby a worker-return record. `repository_facade.py:964–983` rejects dataclass field defaults/default factories, and its frozen-record inspection at 1206 applies to actual returned records. This is why the private step-up grant needs the same narrow correction as `_GrantState`, but the three public caller-loop records do not.

## Next correction and exact constructor sites

At `services/auth/owner_passkeys.py:111`, append the following after `consumed_at` when applying the already-approved marker changes:

```python
    revoked_at: datetime | None
```

The sole `_CredentialStepUpGrant(...)` constructor is `_credential_step_up_grant_from_row` at 1958. Apply the already-planned explicit argument there:

```python
        revoked_at=retirement_time_from_row(row, "revoked_at"),
```

Its `_require_credential_step_up_grant` SELECT at 1920 must include `revoked_at`, as already required by the main plan. SQL NULL becomes an explicitly supplied `None`; an absent/invalid field still fails via the strict parser. The required dataclass field is not a fallback or a substitute for that parsing. `_consume_credential_step_up_grant` at 1871 calls the same sync reader, so it needs no additional constructor. No other direct constructor was found in production or tests.

Preserve the existing approved propagation at these remaining sites; no extra required-field migration is necessary:

- `adapters/sqlcipher/owner_auth_repositories.py:658`, `_prepared_from_row`: explicitly supply `authority_retired_at=retirement_time_from_row(row, "authority_retired_at")`.
- `adapters/sqlcipher/action_repositories.py:251`, `_proposal_from_row`: explicitly supply the same strict parsed marker.
- `services/actions/proposals.py:640`, `_to_staged`: explicitly supply `authority_retired_at=row.authority_retired_at`.
- `api/mutations.py:310`, fresh `PreparedMutationRecord`, and `services/actions/proposals.py:403`, fresh `PersistedActionProposal`: the appended `None` defaults preserve these genuinely new unretired producers. Existing source-created test records likewise remain compatible. Existing `replace(...)` operations preserve the appended marker.

Keep the frozen main's strict UTC validation and live-consumption guards unchanged. This audit changes only the planned private step-up field's default choice; it neither changes policy nor authorizes a generic validator expansion. Public/Task 4 exposure remains excluded.

## Inspected source pins

Frozen main: `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md`, SHA-256 `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`, especially 297–312.

| Source | SHA-256 |
| --- | --- |
| `services/auth/local.py` | `7c4019368029324c208f020432eb45c7eb169b73f58931294a6ab4c75a74806c` |
| `services/auth/owner_passkeys.py` | `7223c6ce3235a876d74259bd0ab9b91211e161d9c7893fbff51a4a3efcf6dd1f` |
| `services/auth/persistence.py` | `2877a71997973e128536453c2dbc310b0dad206462bb8f218c95834c6efba534` |
| `services/actions/proposals.py` | `8dcc5079e2b53fa053ca3bf905bce77e8aa885aa16e9c6ffff682118a77a9f8c` |
| `adapters/sqlcipher/action_repositories.py` | `d3c0a607fad8284c689d498aacfaed694f599fc9cd0f19c1009863cd46484b34` |
| `adapters/sqlcipher/owner_auth_repositories.py` | `6f26a6cec1f1d8193e1dbfa081ebe73a37403ce6587f92b02f757a8f1a675a97` |
| `adapters/sqlcipher/repository_facade.py` | `dee0e2a762904c6dde8947ed8708a45a2984cca4749e24f7a8d9aa30d5694c21` |
| `adapters/sqlcipher/async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| `api/mutations.py` | `d9d9d4dbb9aefd7a2232d372b3a783c9e2f4c35dc1acdfba406fd8044f596144` |
