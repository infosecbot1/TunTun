# Shared subject binding implementation dispatch

ROOT, 2026-09-24. Complete plan ea0cea4eaa63dcf42c483c592e787ac2da5cef73214b8686504017ce2ace8854
and ROOT cleanup appendix54937f0a4181ff829d32fb0dbba4aa4dd4ea4c0d78bf93921d3e3a8fec96960d
adopted for one current-process functional implementation slice. ROOT read the
production code, both source/SQL fixtures, genuine composition corrections and
finite gates incrementally490f69/043e72/d2b093/23f7f4/11e0ae/d6b974/e2381c/
7c6e00/554e69; fixture/source callers independently compared as recorded in the
integration map. This is not approval of migration/quiesce/restart/completion.

Dependencies: strict subject read accepted27 and tiny persona default compatibility
accepted21+exact statics/mypy+independent review. ROOT primary race REDb59f55
verified the existing prepare methods perform two identity reads. Unchanged
behavioral assertions must pass after explicit mandatory-binding fixture setup.
Earlier setup failures retained in baseline-root-terminal.json, not counted as RED.
Exact baseline beforeimage991b23cc verified8cd85a. ROOT owns no live runtime.

Exact existing before hashes e0378d:

```
3e10a824fd105e0cfcc06e13baf45b037550144d60b5c24c3a864ed81115ce30  apps/core/src/tuntun_core/services/personalized_turn_context.py
0e52981267f3002f3db7ec3f15242629d7795634dc51d6811694be1786cfeff7  apps/core/src/tuntun_core/services/search/status_writes.py
62f13484817096ae508e622c268d25e699665bda2610f15e1d77fe11549302ab  apps/core/src/tuntun_core/services/search/operation_handoff.py
f75839782cd279d83aaccd03faa71086b61829e4ae6bf0c507006560948dcc0f  apps/core/src/tuntun_core/services/search/workflow.py
5c6051cbdf0c5d67ccb70903b7e31b30a7fe6e6f88fa3e1cbd93752e038c2386  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
bd65faabfd26b52d0795c58915a4ff6ac8a5eb5253b15c58286f605f4415390a  apps/core/src/tuntun_core/bootstrap/container.py
258e3818ae2ccba8f607c5bfdb45180239dc0f1b913e147cdde3006655cc43a9  apps/core/src/tuntun_core/workflows/conversation.py
3a2a3ecd01cd2d9db878c4062301f24707fcfd0cb2a5daa9917c13f7dd74676e  apps/core/src/tuntun_core/workflows/langgraph_adapter.py
991b23cc7766bc8bc0351eb20ef6f7d7d95a5f47c64e0c94470e64e4ba5ff933  tests/integration/search/test_search_subject_binding_baseline.py
4f3c5b322ca25fe5d2393a630b7a19852f73494484d169f40928906746139745  tests/integration/search/test_search_status_graph.py
c17a91f27a362b10c6a4a2103788f88fdd425285cf35ae81a72899f46eddb344  tests/integration/api/test_guest_bootstrap.py
```

Four declared new paths absent at e0378d: subject_binding.py,
search_subject_authority.py, test_search_subject_binding.py and
test_search_subject_preparation_cleanup.py, in exact plan directories. Worker
owns only these plus the eleven existing paths above and task-specific evidence.
Preserve every unrelated dirty change. No persona or lockout source ownership.

Author/implementer reuse exception: fresh agent spawn previously failed the thread
limit, so the existing source author is reused for implementation. Independent
reviewer remains separate. Worker must save exact beforeimages/task-only diff,
raw commands/results, final hashes and all-terminal runtime handback.

Only mechanical import/format/type adaptations are preapproved. In installer use
a distinct `search_workflow` local rather than shadowing later `workflow` with an
incompatible type. Type-check exact ten production paths with --strict,
--no-incremental and --cache-dir=/dev/null. Material source/test changes or new
failures require ROOT source checkpoint before expanding gates. Do not rerun RED
against already adapted fixtures or report new-interface setup failures as RED.

Runtime transfer occurs in the explicit worker follow-up: all finite plan gates
using existing .venv and bounded wrapper, one runtime owner. ROOT/other agents
SOURCE ONLY until worker handback. No Git/dependency/network/installed/provider/
native authentication/listener/robot/VPN actions. No broad test suite or cleanup.
Full Phase1 ACTIVE unfinished; connected7/8 HELD remains a later mandatory gate.
