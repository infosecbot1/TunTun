# Exact production subject read: ROOT preflight and beforeimage

2026-09-24. The one-task plan
`docs/superpowers/plans/2026-09-24-search-exact-subject-read-first.md` was fully
ROOT-read f72768/00b02d, with final Python floor correction. Plan SHA256:
bf019f11d997ca15378d8e725bd9431fba35027c64aea3226ba228f7d8a63c71.

Accepted implementation scope: this existing private production read plus the
new regression module only. Not full subject binding, atomic start fencing,
profile deletion, restart proof or Phase 1 acceptance. No new user approval is
needed for this bounded implementation of the adopted profile safety direction.

ROOT read all proposed test bodies; actual answer_fixture, _database_at/_snapshot,
conftest, budget fixtures, synthetic keys/credential bootstrap, synthetic persona
projection source and imported provider leaves were source-audited. They use
private temporary SQLCipher only; forbidden provider/identity/search tripwires
remain. No autouse fixture was found in the inspected pytest fixture providers.
The corruption isolation stub retains a real projection and isolates only its
reload; actual SQL, storage-type assertion, worker and production parser remain.
The existing runtime is available without installs. All jobs currently terminal.

ROOT authorizes the exact plan RED, then minimal method replacement only after
behavioral failure, finite three GREEN gates, and Ruff/format checks on exact two
paths plus strict mypy of the production path. Any unexpected runtime or source
expansion requires ROOT reconciliation first. 180-second process-group bound;
no simultaneous runtime owners. No installed/external/Git/robot/VPN actions.

Beforeimage verified5820bb: production file SHA256
783837597b5a6dd098a1b9fdf8d71c68d0bffa5ed51d2bdd502d4a195dd4f677.
New `tests/integration/search/test_production_search_subject_read.py` absent.
Outside-method SHA25670f7fe is
8450bb1891741d6aee3e175d8e9ac978e3477287b93fe315dd6330820f1cfc48,
using `sed '/^    async def _subject_authority(/,/^    async def _cloud_reasoning_consent_receipts(/d' apps/core/src/tuntun_core/bootstrap/container.py | shasum -a 256`.
This must remain unchanged after the task; the large dirty file is otherwise
out of scope. Exact method beforeimage follows for independent delta review.

```python
    async def _subject_authority(
        self,
        session: ActiveSessionContext,
        subject_id: UUID,
        now: datetime,
    ) -> tuple[ProfileClass, int]:
        projection = await self._profiles.get_persona_projection(
            session.household_id,
            subject_id,
            now,
        )
        if type(projection) is not PersonaProjection:
            raise TypeError("profile projection must be exact")
        try:
            projected_profile = ProfileClass(projection.role)
        except ValueError:
            raise PermissionError("search_profile_projection_stale") from None

        def require_subject(transaction: UnitOfWorkProtocol) -> tuple[str, int]:
            row = transaction.exec_driver_sql(
                "SELECT profile_class,active,revoked_at,authority_generation "
                "FROM subjects WHERE id=? AND household_id=?",
                (str(subject_id), str(session.household_id)),
            ).fetchone()
            if row is None:
                raise PermissionError("search_subject_authority_unavailable")
            try:
                profile_class = ProfileClass(str(row[0]))
                active = int(str(row[1]))
                revoked_at = row[2]
                authority_generation = int(str(row[3]))
            except (TypeError, ValueError):
                raise PermissionError("search_subject_authority_unavailable") from None
            if active != 1 or revoked_at is not None or authority_generation < 1:
                raise PermissionError("search_subject_authority_unavailable")
            return profile_class.value, authority_generation

        async with self._uow_factory() as uow:
            profile_value, authority_generation = await uow.run_sync(require_subject)
            await uow.rollback()
        profile_class = ProfileClass(profile_value)
        if profile_class is not projected_profile:
            raise PermissionError("search_profile_projection_stale")
        return profile_class, authority_generation
```
