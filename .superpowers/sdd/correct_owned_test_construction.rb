require_relative 'integrate_owned_route'
path = 'tests/integration/search/test_search_owned_route_entry_faults.py'
text = File.read(path)
helper = method_code(File.read('tests/integration/search/test_search_status_route_writes.py'), '_assert_bound', '')
helper = helper.sub('def _assert_bound(', 'def _assert_second_bound(')
helper = helper.sub('tx.exec_driver_sql("SELECT * FROM search_status_current")', 'tx.exec_driver_sql("SELECT * FROM search_status_current WHERE household_id=?", (route.household_id.bytes,))')
helper = helper.sub('tx.exec_driver_sql("SELECT * FROM search_status_route_index")', 'tx.exec_driver_sql("SELECT * FROM search_status_route_index WHERE route_authorization_id=?", (route.route_authorization_id.bytes,))')
text = replace(text, '    from tests.fixtures.search_status_owned import _owner', "    from tests.fixtures.search_status_owned import _owner")
text = replace(text, '        _assert_bound,', '')
text = replace(text, '            await _assert_bound(database, owner, route, permit)', '            await _assert_second_bound(database, owner, route, permit)')
text = replace(text, 'from tests.fixtures.search_status_owned import _cursor', "from tuntun_contracts.canonical import canonical_bytes\nfrom tuntun_core.services.storage_time import utc_storage\nfrom tuntun_core.services.search.status_writes import _SourceIds\nfrom tests.fixtures.search_status_owned import _cursor")
text += "\n\n" + helper
text = text.sub('(route.route_authorization_id.bytes,),\n                    )\n                )', '(route.route_authorization_id.bytes,),\n                    ).rowcount\n                )') if false
text = modify_method(text, 'dummy') { |m| m } if false
old = method_code(text, 'test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation', '')
changed = old.gsub("                    )\n                )\n                assert result.rowcount == 1", "                    ).rowcount\n                )\n                assert result == 1")
raise 'rowcounts unchanged' if changed == old
text = text.sub(old, changed)
write(path, text)
