# Receipt Completion Unit Interface Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans only after ROOT reviews this bounded migration and releases it. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Align exactly two existing closed-interface unit assertions with accepted production interfaces, separating preexisting drift from the new receipt witness delta.

**Architecture:** Add seven explicit string entries to existing exact field/method allowlists. Retain strict equality, all frozen/slotted/no-dict checks, forbidden-method checks and every other test/helper byte. No production or fixture change is required.

**Tech Stack:** Existing pytest, Python dataclass introspection and the private search status bridge. No dependencies or new test module.

## Global Constraints

- This artifact is source-only planning, not permission to execute. ROOT first runs the unchanged unit module and decides whether to release this migration.
- Own only this Markdown artifact during planning. No Python edit, imports, runtime, collection, tests, lint/format, Git, network, installed-state access or native operation by the planner.
- After release, implementation scope is only the two named tests in `tests/unit/search/test_status_writes.py`; no `_ForbiddenReceiptWriter`, factory, fixture or import edits.
- Do not weaken closed sets to subsets, derive expected sets dynamically, skip assertions or introduce blanket optional checks.
- Historical accepted evidence remains historical. Do not attribute the preexisting `_subject` and process/subject-facet omissions to the receipt completion patch.

## Source identities and exact scope

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

```text
a11ac7f372aa7108af6bf1f2c0a82cdfe6ed9ea15f95c013afcf8b7fd75c4352  tests/unit/search/test_status_writes.py
b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242  .superpowers/sdd/receipt-completion-before/status_writes.py
8efffa756853261ad38fc628d8b9099f061864b41d6a1bfdc055428b44c7a332  apps/core/src/tuntun_core/services/search/status_writes.py
```

Only permitted implementation anchors:

1. `test_private_records_have_only_the_accepted_fields`, original test lines 117–171.
2. `test_worker_facet_exposes_only_ordinary_and_route_repository_operations`, original test lines 287–307.

## Distinguish existing drift from this production delta

| Exact omitted entry | Beforeimage already has it? | Classification |
| --- | --- | --- |
| Start field `_subject` | Yes, beforeimage line 89 | Preexisting subject-binding drift |
| Start field `_predecessor` | No; current line 120 | New minimized adjacent receipt proof |
| Facet `require_start_process` | Yes, beforeimage line 980 | Preexisting process-start proof interface drift |
| Facet `subject_for_start` | Yes, beforeimage line 985 | Preexisting subject-start proof interface drift |
| Facet `_record_inserted_receipt` | No; current line 1039 | New genuine producer witness hook |
| Facet `receipt_witness` | No; current line 1050 | New claimed close/completion proof accessor |
| Facet `start_predecessor` | No; current line 1055 | New claimed adjacent-start proof accessor |

All six existing route-removal facet methods are already explicitly accepted by
the current unit test; none needs to be added or removed. The resulting start
tuple has exactly ten fields in declaration order. The resulting facet set has
exactly fourteen callable names, not an open-ended category allowlist.

## Task 1: Reproduce, migrate exactly two allowlists, and requalify

**Files:** Modify only `tests/unit/search/test_status_writes.py` at the two anchors above.

**Interfaces consumed:** Exact production `SearchStatusStartPermit` dataclass
fields and `_WorkerFacet` callable method names. No new callable test support or
production interface is produced.

- [ ] ROOT records the unchanged module outcome using its existing accepted bounded launcher around this exact payload:

```sh
.venv/bin/python -m pytest tests/unit/search/test_status_writes.py -q
```

Source-predicted failures are the two stale closed allowlists. This is a prediction,
not executed evidence. The saved production beforeimage already contradicts the
old field tuple and facet set; no checkout/import/run of that beforeimage is needed
or proposed. Any additional runtime failure needs its own diagnosis and scope
decision; this migration must not hide it.

ROOT subsequently reported the unchanged 12-case baseline in terminal `11c6a0`:
exactly these two allowlist failures, ten passes and one known warning in 0.23s.
The reported missing entries match the table and patch exactly. This planner did
not run or independently observe that terminal; execution evidence remains ROOT's.

- [ ] ROOT verifies the unit beforeimage above, reviews the new production interface against the classification table, and authorizes only this exact patch:

```diff
--- a/tests/unit/search/test_status_writes.py
+++ b/tests/unit/search/test_status_writes.py
@@ -123,6 +123,8 @@ def test_private_records_have_only_the_accepted_fields() -> None:
         "_turn_id",
         "_context_session_id",
         "_admitted_at",
+        "_subject",
+        "_predecessor",
     )
     assert tuple(field.name for field in fields(SearchStatusMutationPermit)) == (
         "_issuer_id",
@@ -292,9 +294,14 @@ def test_worker_facet_exposes_only_ordinary_and_route_repository_operations() -> None:
         if callable(value) and not name.startswith("__")
     }
     assert methods == {
+        "require_start_process",
+        "subject_for_start",
         "claim",
         "require_claim",
         "_record_candidate",
+        "_record_inserted_receipt",
+        "receipt_witness",
+        "start_predecessor",
         "require_route_original",
         "_record_route_capture",
         "route_removal_write_capture",
```

- [ ] Confirm unchanged strictness and negative controls by source comparison: start fields remain tuple equality; mutation/source/candidate tuples remain exact and unchanged; `_SourceIds`/`_Candidate` retain no-post-init/frozen/no-dict assertions; permit opacity/frozen/no-dict tests and real-start frozen mutation check remain untouched. Facet set remains exact equality and its three forbidden methods remain absent assertions.
- [ ] Preserve every other byte. For a narrow inverse check, remove only the two added field lines from the start tuple and the five added facet strings from this set in a comparison copy. The reconstructed complete unit module must hash to `a11ac7f372aa7108af6bf1f2c0a82cdfe6ed9ea15f95c013afcf8b7fd75c4352`. Do not globally delete matching strings, rewrite the original or use a Git checkout/reset.
- [ ] ROOT runs the exact two selectors through its accepted launcher:

```sh
.venv/bin/python -m pytest tests/unit/search/test_status_writes.py::test_private_records_have_only_the_accepted_fields tests/unit/search/test_status_writes.py::test_worker_facet_exposes_only_ordinary_and_route_repository_operations -q
```

Expected after this precise migration: both pass against the reviewed current
interface. An unexpected method/field still fails closed rather than being
silently accepted.

- [ ] ROOT reruns the full unchanged-selector unit-module payload above and compares all failures with the recorded baseline. Do not claim a pass before its real result or change `_ForbiddenReceiptWriter` in anticipation of an unobserved need.

## Deliberate non-changes and handoff

No additional witness-field/minimization test is proposed here: the genuine
witness module already checks minimized retained proof, origin/promotion,
retirement and actual rollback behavior. Importing private witness records into
this no-SQL ownership probe would expand the requested two-test compatibility
patch without addressing either failing allowlist.

The forbidden writer remains appropriate: these isolated probes have no terminal
receipt and cannot legitimately reach native receipt completion. Its forbidden
factory and resource methods must continue to fail if these unit tests escape
their ownership-only scope. The new protocol member alone is not evidence that a
new fake writer method is needed.

Plan self-review: exact seven additions only, exact preexisting/new classification,
two finite selectors plus full-module requalification, strict closed sets and
existing frozen/slotted checks preserved. No runtime was performed. ROOT owns the
baseline outcome, migration decision and any subsequent execution.

ROOT execution: unchanged unit12 baseline a317c7/11537/11c6a0 returned2 closed-interface failures,10passes,1knownwarning in0.23s, exactly the seven omitted entries described above. ROOT accepts the minor seven-string test migration after source review. Saved exact beforeimage and applied only this patch; production unchanged. Requalification pending.
