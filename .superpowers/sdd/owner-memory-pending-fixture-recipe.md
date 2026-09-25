# Source-verified actual pending-delete fixture recipe

Root prepared and ran the isolated diagnostic test
.superpowers/sdd/test_owner_memory_pending_fixture_probe.py while Task1/2 proceeded.
It uses only existing production APIs, the real private SQLCipher fixture and the
existing ephemeral P256 writer harness. No production/test-owned file was edited.

Command: `.venv/bin/python -m pytest -q .superpowers/sdd/test_owner_memory_pending_fixture_probe.py --tb=short`
Result:1passed,1 inherited LangChain warning in2.81s. Session76606 terminal.
After one formatter-only assertion wrap, same command passed1 with1 inherited
warning in2.63s (session48981 terminal); Ruff and format checks pass. This final
probe ran after Task1 began its compatible consent change; it is not Task1 review.

Verified sequence for Task3's direct-action tests:
1. `_owner_memory_runtime`, `_prepare`, `_verify`, then actual owner mutation
   execute produce child memory with real signed approval; retain result memory ID.
2. Construct closed MemoryActionDraft memory.delete targeting that child record and
   exact version, with a test-local canonical parameter mapping committed using the
   existing action_parameter_commitments. This probe does not execute the delete
   or establish a production delete command mapper/parameter vocabulary.
3. ProposalContext actor/subject is the owner, session is actual admin_session_id,
   fresh turn. Draft subject is the child: deliberately distinct actor and target.
4. Existing local_action_sources.issue_in_uow(origin=admin), commit actual source
   receipt, then action_provenance.attach_local with that source/context.
5. Existing action_proposals.stage then reload_validated_in_uow in a fresh UoW;
   exact staged/reloaded equality, pending status, actor!=target and version hold.
6. Record deleted_at stays null. No grant or provider execution for delete occurs.

Source routing: source_receipts.py:115 creates real minimized signed audit evidence;
proposals.py:310 authenticates exact source/context, current actor, encrypts validated
draft and persists indexed projection; :360/:410 authenticates reload and checks
index/envelope/provenance consistency. ActionValidator accepts memory.delete as a
registered proposal action. MemoryActionDraft.expected_version is the target version;
binding.subject_id and indexed subject are actor, draft.subject_id is target.

Use the working pattern inside Task3's owned tests, not an import from ignored
scratch. The probe demonstrates fixture feasibility, NOT pending-count implementation,
read authorization, actual deletion or final owner-reader acceptance. The isolated
probe file is root-owned diagnostic evidence and is not a shipped project test.
