Command: `.venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py::test_four_source_projection_preserves_unicode_and_decodes_real_backup_handle tests/integration/storage/test_owner_search_views.py::test_match_after_public_backup_page_one_is_found_in_full_corpus -q --tb=short`

Initial exec chunk 0b6655, session 86030; terminal poll chunk 3bcc4a, exit 1.
Four-source: test line 219, AssertionError assert 2 == 4; route and OpenAI only.
After-page: test line 275, AssertionError assert 0 == 1; empty storage corpus.
2 failed, 1 warning in 2.82s. Setup, real production sole-owner authorization, explicit rollback and actual UoW exit completed.
Warning: LangChainPendingDeprecationWarning in langgraph/checkpoint/base/__init__.py:17: default allowed_objects will change in a future version.
