# Subject-memory closure — root implementation step

2026-09-22. Partial implementation of Task2A in the accepted twelve-path closure plan, NOT final closure acceptance. Root owns this step while the author corrects isolated consent/profile/overview drafts.

Three changed live paths: subject_revocation.py, container.py (memory-subject construction only), test_sql_memory.py. Nine immutable preclosure beforecopies verified91bd37 preserve all existing edits including accepted final direct history.

The actual subject handler now captures the exact original pending household/subject keys, performs its original UPDATE unchanged, validates canonical UUID/version, and calls the mandatory cycle-free closure port in that same callback with subject_revoked/actorNone/the original time. No through_generation/expiry filtering is added. Production builds a separate stateless same-key signer/repository before identity construction; Task4 action closure is unchanged.

The existing real staged-request test now owns one factory, opens the authenticated request/closure inside the actual UoW, proves rollback leaves pending source plus no event, then repeats with commit and proves exact signed event/source. The current constructor remained valid for the initial RED.

RED command:
```sh
.venv/bin/python -m pytest tests/integration/memory/test_sql_memory.py::test_memory_subject_revocation_expires_pending_proposals_transactionally -q --tb=short
```
Session10230 terminal48ce3f exit1:1failed1inheritedwarning1.38s, assertion expected one signed subject closure but actual empty events. No import/constructor/fixture error.

After the hook + required real-writer injection:
```sh
.venv/bin/python -m pytest tests/integration/memory/test_sql_memory.py::test_memory_subject_revocation_expires_pending_proposals_transactionally tests/contract/test_dependency_direction.py -q --tb=short
```
Session33024 terminal9a48ae exit0:3passed1inheritedLangChainwarning2.04s. Root exact3 Ruff check/format151754 pass. Strict subject_revocation.py+container.py with /private/tmp/tuntun-memory-closure-root-subject-mypy: session11207 terminal26f289 exit0,2sourcefilesclean, inherited unusedLocalAuthentication section note.

Frozen step hashes75f5ba:
- subject_revocation.py0808f2e0cae35c3ae6284fc32729b2f9f9e3a81e904032bd35cafbffd92dcc01
- container.py4b9327cab3b6f9f2fac52a9e8fb1b1590b13232abb9fc05fbaf8250cd9cb92bd
- test_sql_memory.py9eee160438fd506f711b1f1c07cbae2dcb3a0f4eb5ba877b70c4b202ceb6055e

All root handles terminal. Full-source author handoff must retain this regression and complete the subject negative/rollback/cancellation matrix, consent/profile hooks, remaining actual caller migrations and full twelve-path gates/review. Accepted manifests overlapping these3paths are preclosure baselines until final acceptance; do not advance prematurely. No Git/install/network/live changes.
