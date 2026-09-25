# Owner identity reads Task 3 report

Date: 2026-09-20

Status: DONE_WITH_CONCERNS. The existing owner mutation runtime now retains one real
`OwnerReadPorts` bundle built from its exact installed household, SQLCipher factory,
clock, Task 1 keys, and single production passkey auth service. Profile detail/list,
enrollment detail, and passkey list are concrete. The other fifteen read ports raise
`PermissionError("owner_read_source_unavailable")` and never fabricate empty success.

## Scope and preservation

- HEAD remained `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- No install, network, production secret/database, provider, Keychain, hardware,
  listener, git staging, commit, reset, or cleanup operation was used.
- Root's pre-edit baseline completed before either existing owned source changed:
  selected existing suite `176 passed, 1 inherited warning` in `76.89s`, exit 0;
  strict mypy on the two existing sources succeeded with only the inherited unused
  `LocalAuthentication` configuration note.
- Exact pre-task copies came from
  `/private/tmp/tuntun-owner-reads-before.YOpkUU`.
- Pre-task SHA-256:
  - `bootstrap/owner_mutations.py`:
    `047bf8bf455fa3c083e4cfea22a5cdd36d45838f81251b21ea8dfdcd581a4be1`
  - `services/auth/owner_passkeys.py`:
    `7c4e8f818d031281636b5de2c01b0d937e78eab1b9e8605fa49becc84fcdc043`

## Chronological TDD evidence

1. Composition RED, before production edits:

   ```text
   .venv/bin/python -m pytest -q tests/unit/api/test_owner_read_composition.py
   5 failed, 1 warning in 3.91s
   ```

   Failures were the missing required `OwnerProfileMutationRuntime.reads` field and
   missing `tuntun_core.bootstrap.owner_read_views` module. The tests also specify
   exact source identity, single-builder invocation, all-five auth-slot identity,
   household wrapper rejection, and fifteen explicit unavailable ports.

2. Passkey authority RED, before the guard edit:

   ```text
   .venv/bin/python -m pytest -q tests/integration/storage/test_owner_read_runtime.py
   3 failed, 2 passed, 1 warning in 2.07s
   ```

   Two failures were the meaningful regression proof: a changed credential version
   and a revoked WebAuthn credential were both accepted by the direct passkey reader.
   The third failure was only a test-fixture setup error: directly setting absolute
   expiry to authenticated time violated the database's
   `authenticated_at < idle_expires_at <= absolute_expires_at` CHECK. That case was
   corrected to advance the service clock to the half-open expiry boundary; it is
   not counted as behavioral RED evidence.

3. Minimal passkey GREEN: only the existing guard inside `passkeys()` changed from
   `admin_sessions.require_principal_in_uow` to
   `self.require_current_in_uow(uow, context, now)`. Projection and commit semantics
   remain unchanged.

   ```text
   .venv/bin/python -m pytest -q tests/integration/storage/test_owner_read_runtime.py
   5 passed, 1 warning in 1.17s
   ```

4. Composition GREEN after Task 2's real reader became importable:

   ```text
   .venv/bin/python -m pytest -q tests/unit/api/test_owner_read_composition.py
   6 passed, 1 warning in 0.42s
   ```

5. Real runtime/HTTP GREEN before the later exact-label dependency refinement:

   ```text
   .venv/bin/python -m pytest -q tests/integration/storage/test_owner_read_runtime.py
   6 passed, 1 warning in 2.92s
   ```

   This used migrated SQLCipher, real `SqlOwnerMetadataReader`, real production auth
   service and persisted synthetic authority fixtures, the existing identity/action/
   lifecycle composition, and in-process ASGI. It verified the four exact DTO types,
   source/factory/key/clock/auth identities, all fifteen unavailable operations,
   authenticated detail/list/enrollment/passkey routes, sanitized overview 503,
   no-store, DPoP nonce rotation, stale authority before a source, and authority
   change after a source but before route publication.

6. Exact Unicode fidelity RED requested during integration:

   ```text
   .venv/bin/python -m pytest -q \
     tests/integration/storage/test_owner_read_runtime.py::test_owner_mutation_runtime_exposes_real_reads_and_http_routes
   1 failed, 1 warning in 1.40s
   ```

   The real reader changed stored `"Shalini e\u0301 🌻"` to NFC
   `"Shalini é 🌻"` during DTO construction. After the separately owned narrow DTO
   repair froze, the same runtime and both HTTP detail/nested-list assertions retained
   the exact decomposed label. No fallback rejection or normalization workaround was
   added here.

7. A test-only UoW boundary spy was added to prove an authority rejection occurs
   before `list_active_for_subject_in_uow`; combined with the real SQL changed,
   revoked, owner-epoch, and expired cases it prevents a projection-after-rejection
   regression.

   ```text
   .venv/bin/python -m pytest -q \
     tests/integration/storage/test_owner_read_runtime.py::test_direct_passkey_read_rejects_authority_before_credential_projection \
     tests/integration/storage/test_owner_read_runtime.py::test_direct_passkey_read_returns_current_credential_metadata \
     tests/integration/storage/test_owner_read_runtime.py::test_direct_passkey_read_rejects_changed_revoked_or_expired_authority
   6 passed, 1 warning in 4.91s
   ```

8. Final owned integration module after all frozen dependencies:

   ```text
   .venv/bin/python -m pytest -q tests/integration/storage/test_owner_read_runtime.py
   7 passed, 1 warning in 6.10s
   ```

## Final regression and static gates

Required Task 3 selection:

```text
.venv/bin/python -m pytest -q \
  tests/unit/api/test_owner_read_composition.py \
  tests/integration/storage/test_owner_read_runtime.py \
  tests/unit/api/test_owner_profile_composition.py \
  tests/integration/storage/test_owner_profile_mutations.py \
  tests/integration/storage/test_owner_profile_results.py \
  tests/integration/storage/test_production_owner_passkeys.py \
  tests/integration/api/test_owner_app_composition.py
226 passed, 1 warning in 191.61s
```

The sole warning is the inherited LangGraph `allowed_objects` pending-deprecation
warning; no suppression was added.

Static gates on the three production modules and two new tests:

```text
.venv/bin/ruff check <five owned source/test files>
All checks passed!

.venv/bin/ruff format --check <five owned source/test files>
5 files already formatted

.venv/bin/python -m compileall -q <five owned source/test files>
exit 0

env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src \
  .venv/bin/python -m mypy --strict --follow-imports=silent \
  apps/core/src/tuntun_core/bootstrap/owner_read_views.py \
  apps/core/src/tuntun_core/bootstrap/owner_mutations.py \
  apps/core/src/tuntun_core/services/auth/owner_passkeys.py
Success: no issues found in 3 source files
```

Mypy emitted only the same inherited unused `LocalAuthentication` configuration
section note.

## Exact final hashes and diff audit

- `bootstrap/owner_read_views.py`:
  `6c7439913c0b77949d2036ac13574bb37008e7a70f92df089bcb87b7354d3349`
- `bootstrap/owner_mutations.py`:
  `d6f874f6dc166d66cf5b8f44184230bf93b92eb2fb7e515006da152940b51198`
- `services/auth/owner_passkeys.py`:
  `cd25aab4bcf39c3e1ffdc5892fd5f4f64316d01e2dae41f63403639923742a8b`
- `tests/unit/api/test_owner_read_composition.py`:
  `e33736d4f0ef503190e01e253429bbc930344012cebd7226dd371aac85662257`
- `tests/integration/storage/test_owner_read_runtime.py`:
  `164fd778cdfb1df735c377be8e1e56b14e3914e386214df95ef7d6de0e96d01d`

`diff -u` against both exact pre-task copies confirms:

- `owner_passkeys.py` has exactly the one authorized guard-line change.
- `owner_mutations.py` has only the `OwnerReadPorts`/builder imports, required
  `reads` field, one builder call using existing sources, and exact returned bundle.
- No installed container or listener file changed in this task.

## Deliberate limitations

- Fifteen read sources remain explicitly unavailable; this is not all-19 delivery.
- Inactive/revoked profile visibility and the child 365-day enrollment DTO conflict
  remain the documented Task 2 policy/contract gaps.
- SQL fixtures persist production-shaped session/credential authority but are
  synthetic; they are not evidence of a real user/hardware passkey ceremony.
- In-process ASGI proves accepted route contracts, nonce rotation, no-store and final
  authority revalidation, not installed listener/ingress behavior.
- This slice does not complete Group 1 policy coverage, installed owner transport,
  or overall project delivery.

Owned sources and tests are frozen at the hashes above. No commit was created.
