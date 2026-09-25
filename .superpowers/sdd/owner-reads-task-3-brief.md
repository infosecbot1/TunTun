## Global Constraints

- Existing .venv only; no installs/network/new venv.
- No production data/secrets/Keychain/providers/hardware/listener/activation/release.
- No staging/commits/reset/clean/reclone/push/merge. Preserve all prior dirty work.
- Keep existing public OwnerReadPorts, DTO field schemas, routes, nonce/no-store behavior and post-await authority revalidation unchanged. Task4 narrowly preserves exact stored display-label Unicode through profile read DTO validation, matching existing exact-label mutation semantics; do not disable normalization globally.
- Use one exact existing ProductionOwnerPasskeyAuthService across owner auth, mutation and read composition. Never accept synthetic AuthContext as owner-read authority.
- Require current owner/session/credential authority before scoped metadata SQL or label decryption in the same UoW; roll back metadata-only reads.
- No persona, memory, consent-body or biometric payload decoding. Never try historical ciphertext versions or alter encryption formats.
- Inactive/revoked profile metadata policy is unanswered. Those encountered records remain explicitly unavailable, not silently omitted or reported as a successful empty result. This is temporary incompleteness, not the final visibility policy.
- Preserve all unfinished Phase1 scope. This slice does not complete Group1 policy coverage, installed owner transport, all19 sources, or project delivery.
- Work only in the existing linked worktree at unchanged HEAD f779ee813929fdcf142d4adc681d2704c83f3a09.
### Task 3: Connect real read ports to existing owner runtime
**Files:** create apps/core/src/tuntun_core/bootstrap/owner_read_views.py; modify apps/core/src/tuntun_core/bootstrap/owner_mutations.py and apps/core/src/tuntun_core/services/auth/owner_passkeys.py only at passkeys guard; create tests/unit/api/test_owner_read_composition.py and tests/integration/storage/test_owner_read_runtime.py. No existing test or API DTO/route changes.
**Interface:**
```python
def build_owner_read_ports(
    *, household_id: UUID, async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort, keys: Task1IdentityKeyBundle, auth: OwnerAuthPorts,
) -> OwnerReadPorts: ...
```
- [ ] Write failing composition/read tests first. Existing runtime must gain reads:OwnerReadPorts required dataclass field; builder calls build_owner_read_ports once with its existing ports/factory/clock/keys/household and returns that exact read bundle. No second auth builder. Tests can observe constructor identity but final integration must use real metadata sources.
- [ ] Validate exact installed household/factory/keys/auth/service and identity equality across all5 auth slots (login,loopback_proofs,sessions,step_up,credentials). Reject split/incomplete services before any read. Instantiate Task2 SqlOwnerMetadataReader with exact sources and service.
```python
service = auth.sessions
if type(service) is not ProductionOwnerPasskeyAuthService or any(
    slot is not service for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
):
    raise TypeError("owner read composition authority is incomplete")
```
- [ ] Passkey wrapper rejects exact-context/installed-household mismatch before delegation to service.passkeys. Change only the latter's existing guard in its own UoW from admin_sessions.require_principal_in_uow to self.require_current_in_uow(uow,context,now), retaining current projection/transaction semantics. RED regression must first show stale WebAuthn credential binding can currently pass this direct reader; after fix require rejection before list_active_for_subject_in_uow. Test healthy credential listing and changed/revoked/expired authority. Do not modify other auth policies/methods.
- [ ] Construct all19 exact OwnerReadPorts slots explicitly: passkey wrapper and metadata profile/list/enrollment; other15 use bounded async unavailable callables, e.g. async def _unavailable(*args:object)->Never: raise PermissionError('owner_read_source_unavailable'). No successful empty placeholders or new API fields. Call same builder in existing owner mutation runtime and add reads field; installed ProductionContainer/listener unchanged.
- [ ] New real runtime integration test uses migrated SQLCipher and existing synthetic production passkey/identity/action/lifecycle fixture construction from test_owner_profile_mutations.py, then obtains reads only from returned runtime.reads. Verify all4 supported sources, all15 unsupported operations raise, same source identities/auth instance, exact returned types. Build existing owner app in-process with reads=runtime.reads and prove authenticated profile/passkey/enrollment/list success through accepted route contracts and unsupported overview sanitized503/no-store/rotated nonce. Verify stale authority before source and authority change before route publication rejects. No fake authoritative read DTO in this integration proof.
- [ ] Run new unit/integration modules plus tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/api/test_owner_app_composition.py. Ruff/format/compile owned files, strict mypy production modules; compare existing baseline errors without suppression. Report exact RED/GREEN/hashes/limitations to .superpowers/sdd/owner-reads-task-3-report.md; freeze, no commit.
