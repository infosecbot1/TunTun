# Approval stateless tokens — Task4A report

Status: DONE, two-file isolated codec slice frozen for independent review. This is not full Task4, actual resolver admission, Task6 reader composition, HTTP or installed acceptance.

## Changes / ownership

Created only the authorized `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py` and `tests/unit/api/test_owner_approval_tokens.py`, plus this report. All source/test edits used apply_patch and normal Ruff formatting. No existing file, package init, old token source, resolver, DTO, evidence/schema, staging/bootstrap or shared fixture was edited. No Git, installs, network, live service, provider, database or credential access.

- Frozen/slotted exact handle/cursor targets; accepted ApprovalRequestKey version1 preserved.
- Actual AESGCM/HKDF-SHA256 with the exact brief's separate salts/info/purposes, real random12-byte nonce, canonical AAD and fixed binary layouts. Handle114/cursor127 characters, within existing DTO limits.
- Common scope binds the current exact principal/context, normalized context timestamps, household, owner/session/generations, mode/LAN None and key ID. Cursor additionally binds all nullable filters/limit/order, excluding cursor text. Current idle expiry is checked, not put in AAD.
- Integer-only microsecond expiry conversion, exact UTC target/now checks, session boundary validation, strict canonical unpadded base64url, pre-decrypt lengths and strict authenticated payload reconstruction. All opening failures expose only `PermissionError("owner_approval_token_invalid")`.
- Exact-model reconstruction checks original representations, including copied/constructed models and scalar subclasses; target/key validation reruns on every seal.
- No SQL, source lookup, persisted nonce, legacy fallback, mutable-authority claim or wall-clock sampling.

## TDD evidence and terminal handles

All commands used the authorized worktree's existing .venv. Every pytest invocation included --noconftest and only the new self-contained test module; no changing Task2C graph/fixture was imported by tests.

Repeated exact full unit command:
```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_tokens.py -q --tb=short
```

1. Authored tests first and an importable minimal NotImplementedError seam. Behavioral RED session **4183**, initial1b1ce9 → terminal **734894**, exit1: **70 failed in2.59s**. Representative failure: `test_handle_real_roundtrip_shape_and_random_nonce` → `ApprovalHandleTarget` → `_Pending.__init__` → `NotImplementedError: approval token codec not implemented`. Not an import/collection error. Tool display truncated the repetitive900-line failure output; this report does not claim an untruncated retained log.
2. Implemented actual codec. First GREEN session **24394**, initiale78f79, result80fb23, terminal **63cd51**, exit0: **70 passed in12.14s**.
3. Self-review added exact UUID/datetime-subclass, model_construct, modified target and offset/session-boundary witnesses. Exact focused command:
```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_tokens.py -q --tb=short -k 'scalar_subclasses or constructed_models or canonical_context'
```
RED session **96870**, initial33a197 → terminal **8786d2**, exit1: **1 failed,3 passed,70 deselected in1.96s**. `test_principal_scalar_subclasses_cannot_survive_model_validation[admin_session_id]`: `Failed: DID NOT RAISE any of (ValueError, TypeError, PermissionError)`. Pydantic preserves UUID subclasses; exact original/rebuilt equality alone was insufficient. Added explicit exact flat-scalar type admission to the model boundary.
4. Full GREEN session **35803**, initial9b620b → terminal **a4ebd4**, exit0: **74 passed in4.07s**.
5. Additional coverage verifies random cursor nonces, wrong mode, exact outer classes and limit100; changed generic syntax only to satisfy Ruff. FINAL full gate session **33848**, initial88eca7 → terminal **499c72**, exit0: **75 passed in3.17s**, no warnings.

All test handles are terminal. No tests were killed, no ordinary integration suite was run.

## Static verification

Exact final commands:
```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py tests/unit/api/test_owner_approval_tokens.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py tests/unit/api/test_owner_approval_tokens.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-token-mypy apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py
```

- Final Ruff check **b0e52d**, exit0: `All checks passed!`.
- Final format check **d9b73d**, exit0: `2 files already formatted`.
- Final strict mypy **d30ae2**, exit0: `Success: no issues found in 1 source file`; existing note `unused section(s): module = ['LocalAuthentication']`.
- Earlier strict runs session85734/97966f→fee146 and48868/d3631f→075288 also passed and are terminal.
- Intermediate Ruff31870a exit1 flagged UP047 (generic function should use type parameters); changed TypeVar to supported PEP695 syntax without suppression, then reran all final gates.
- Formatting command was `ruff format` on the same two paths; b55b5f:2 reformatted,5ee996 and786099:1 reformatted/1 unchanged, all exit0.
- Final scoped `rg -n 'NotImplemented|_Pending|bootstrap|validator|local_memory|proposals'` on the same two files, **73cf23**, exit1/no matches: no seam or changing graph import remains.

## Final SHA256 / freeze

Exact `shasum -a 256` on both assigned paths, **b4b989**, exit0:
```text
2d6865823722a4331f9d40bd310ac694565a326c3deebd9c6dddeb3736318bcb  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py
43c1a06e0581be4175b8d13fa6d715669f20e3d990d32fdbb624f84cc89d7b7d  tests/unit/api/test_owner_approval_tokens.py
```
No source/test edits after these hashes. Both files frozen.

## Self-review / remaining obligations

Read complete source after implementation. Tests independently derive only synthetic AESGCM keys/AAD to inspect exact layouts and authenticate invalid formats/namespaces/flags/absent-target/version/time; no fake verifier or production private-key extraction. Tests cover both namespaces, UUID zero versus absent target, history/pending, every finite nullable filter value, filter mismatch and cursor-text exclusion, key/context mismatch, nonce/ciphertext/tag tamper, canonical trailing bits, unsupported expiry overflow, UTC/session boundaries, constructed/copied/frozen-bypassed inputs, and public DTO character/length constraints. Cursor creation before1970 is allowed; only expiry has the epoch lower bound. Context timestamps normalize equivalent offsets.

Task4B still must extend the actual memory resolver, compare authenticated target before profile/body access and retain every current guardian/consent/state admission check. Full ordinary Task4 tests await Task2C source freeze and that resolver implementation.

Task6 MUST calculate expiry using captured-now+5minutes, current idle/absolute limits and pending request deadline, with historical handles/cursors omitting elapsed historical deadlines, then perform the planned post-exit fence. The adopted codec API has no issuance clock/deadline input and honestly does not prove this clamp. It validates supplied expiry/session/time only. No unresolved codec interface concern was found; root independent review/verification remains required.
