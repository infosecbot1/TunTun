# Event-storage worker/failure implementation plan

> For agentic workers: use subagent-driven-development with ROOT-only implementation and source-only independent review.

Goal: migrate the original2definitions/6cases without changing their real worker-observer and failed-insert transactional oracles.
Architecture: exact proposal3648c982, reviewed9d484fca, reuses existing accepted production/owner/canonical helpers unchanged.
Stack: existing Python3.12/.venv, pytest, SQLCipher; no dependency change.

Global constraints: ROOT alone source/Python/import/static/native; agents shell/JS reads and Markdown only. Existing linked worktree verified998069; no Gitwrites/install. Native alone,180s process supervisor,512MiB disk floor,no bytecode/cache, unique private scratch. No installedDB/credentials/VPN/network/robot changes. User small-design autonomy applies; major capability expansion still needs approval.

- [x] Previous goal turn PROGRESS:95native/738pure/84producer-snapshot accepted. Revalidate current68af and all99pins.
- [x] Read existing original oracles/proposal/review; sevenasserts, oneRuntimeErrorraises, twoexplicit originals, exactobserverandfailure scopes. Existing unsafe legacy fixture RED is already diagnosed; do not launch it merely to repeat uncontrolled failure.
- [x] Preserve exact before-image68af in worker-failure-before.py.
- [x] Apply only two exact replacements; no helper/import changes.
- [x] AST exactoriginalnormalized bodies/matrices,7asserts/1raises/2originals/24neighbors; Ruff/format.
- [x] Independent applied spec/quality review against beforeimage and exactproposal.
- [x] Run sixcases plus three existingcomposition controls (9); full152 event/composition regression when adjacent reviewed work is integrated.
- [x] Save native/static evidence, finalpins and checkpoints; no fullproject/homeclaim.

Target file tests/integration/storage/test_owner_approval_event_storage.py; complete code in approval-event-storage-worker-failure-proposal.md. No production implementation. Preserve originals rather than weaken their assertions or replace native work with mocks.

Closure: final module149+3controls152 passed78f98a/session51125 exit0,87.72s; all planned narrower selections are covered by that full gate, not asserted as separate runs. Independent complete execution/99-pin auditb9912c52 ACCEPT, ROOT fully read11a546. Goal remains ACTIVE/incomplete beyond this module.
