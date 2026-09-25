# Event-storage transactions implementation plan

Goal: migrate the three original caller-transaction/schema/trigger definitions (7cases) preserving actual same-transaction staging, commit/rollback, enabledconstraint failures and exactbyteoracles.
Architecture: exactproposal59b9763b, spec/qualityreview1515aa66; existingowner/canonical/production/eventhelpers only. Python3.12/pytest/SQLCipher unchanged.
Globalconstraints: ROOTonlysource/Python/import/static/native; source-onlyagents. Nativealone180s/512MiB/no bytecode-cache/uniqueprivate scratch. Existinglinkedworktree; no Gitwrites/install/installedDB/credentials/VPN/network/robot changes.

- [x] ROOT read completeoriginals and proposal, accepts small existing-capability design; no extraapproval required.
- [x] Independent exactproposal SPEC/QUALITY PASS; save beforec0ea after worker9pass71d79c.
- [x] Apply only three exactdefinitions; preserve worker6/prior92 andallhelpers/imports.
- [x] AST normalizedexactoriginalbodies/matrices,5asserts/2raises/4originals; Ruff/format.
- [x] Independent appliedsource review against complete before/diff.
- [x] Run7cases+worker6+3compositioncontrols=16; cumulative full108gate afteradjacent integration.
- [x] Saveevidence/finalpins/checkpoints/audit; no broadhomecompletionclaim.

Target tests/integration/storage/test_owner_approval_event_storage.py, completecode in transactions-proposal.md. Existinglegacyfixture RED alreadydiagnosed; no uncontrolledlegacy rerun or productioncodechange. Keep realIntegrityError scope narrower than setup/read/rollback.

Closure: final module149+3controls152 passed78f98a/session51125 exit0,87.72s; all planned narrower selections are covered by that full gate, not asserted as separate runs. Independent complete execution/99-pin auditb9912c52 ACCEPT, ROOT fully read11a546. Goal remains ACTIVE/incomplete beyond this module.
