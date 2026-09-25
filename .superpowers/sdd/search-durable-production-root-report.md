# Durable production ROOT verification

2026-09-24. Production implementation and focused verification complete; independent source review SpecPASS/QualityPASS, no findings (report0f3fb5a1). Later combined464PASS and scoped shared/local/reader acceptance are recorded in search-capture-integration-root-report.md. NOT full durable-slice or Phase1 acceptance. Full caller/receipt/answer/native fixture integration remains incomplete. No installed migration or robot/network action.

Scope: six worker paths plus two ROOT-authored production/migration testmodules, review-v2.patch. Frozen plan58147527 and implementation brief govern. ROOT read complete production delta, actual Makefile line100 byte-exact match to planned hunk, packaging/schema/test sources. Four beforeimages retained under durable-production-before.

Evidence (all bounded180s, storage>=512MiB, existing .venv, no bytecode/cache, synthetic scratch only):
- Fresh genuine original missing-linkage regression:4c10a2,1fail/1warning1.21s,DID NOT RAISE at intended projection; no fixture failure.
- First after full production writes/readers/migration: b465ba,30pass/1warning10.62s.
- Broader first pass ebbf4d:350pass/1fail,27.51s. Sole failure: old head-upgrade schema oracle omitted intentional new sidecar objects.
- Strict f1afdf: two redundant inline casts. Both removed; casts after helper guard retained.
- Corrected schema oracle preserves exact prior schema/source/backup checks and asserts exact six new objects plus zero rows. No broad prefix filter.
- Fresh final semantic checkpoint 81dfd9:351pass/1warning27.86s, exit0. Scope baseline,newproduction,newmigration,statusschema,processbaseline,subjectbinding,capturefixture.
- Strict347a04: two production sourcefiles PASS. Inherited unused platform override note only.
- Ruff6 d59c7a PASS. Format check df4bc3 required one comprehension wrap; ROOT apply_patch made that mechanical formatting-only change after351run; no semantics changed. Final format6 bdfe20 PASS. Do not claim a second postwrap351run.
- Initial lint/format failures and all raw commands retained in search-durable-production-root-terminal.json (5ba98bd4111cc01d6500a27254a5842fb7c2bbfeebca915bf934162e83bb5e84).
- Final eight-file review-v2 c7f0e673633357c08914cda4add279a7885b9d22765f637634b29e23aaa23db7.

New tests:12actual production guest/verified/atomic3/corruption5/historical/wrongroot;17migrationconstraints/preservation/immutability/downgrade/legacy/head-source checks;1unchanged genuine baseline. Original callback results remain plain/None, genuine factory/lease retained through actual shutdown. Initialnewtesterrors and fixes in raw do not constitute independently claimed RED for each coveragecase.

Known remaining: old five cancellation/cleanup failures not fixed; connected deletion7of8 HELD; shared fixture RED now search_subject_binding_required until genuine capture conversion; persistentseries/receipt, localmutation, answer/native lifetime conversion pending. No terminal-current erase/quiesce/restart recovery or audit lineage implementation. Major GateB choices unanswered. All Git/dependency/external/installed/robot/VPN holds unchanged.
