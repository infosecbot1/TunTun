require_relative 'integrate_owned_route'
def replace_class(text, name, code, spaces = '')
  pattern = /^#{spaces}class #{Regexp.escape(name)}(?:\(|:).*?(?=^#{spaces}(?:class |def |async def |@)|\z)/m
  raise "missing class #{name}" unless text.match?(pattern)
  text.sub(pattern, code.rstrip + "\n\n\n")
end
def add_imports(text, token = false)
  extra = "from tuntun_core.services.search.operation_handoff import _Cleanup, _OperationHandoff, _Record\nfrom tuntun_core.workflows.conversation import SearchCloseReason\n"
  extra += "from tuntun_core.services.search.status_writes import _RouteRemovalToken\nfrom tuntun_core.services.transactions.protocols import UnitOfWorkProtocol\n" if token
  replace(text, "from __future__ import annotations\n", "from __future__ import annotations\n\n" + extra)
end
{
  'tests/fixtures/search_status_owned.py' => ['_NoResources', 3360],
  'tests/integration/search/test_search_status_workflow_shell.py' => ['_UnavailableResources',3389],
  'tests/integration/search/test_search_status_mutations.py' => ['_UnusedResources',3416],
  'tests/integration/search/test_controlled_search_workflow_composition.py' => ['_RouteLifecycle',3447],
  'tests/integration/search/test_search_status_bridge_transactions.py' => ['_Resources',3673],
  'tests/unit/search/test_status_writes.py' => ['_ResourceLifecycle',3804],
}.each do |path, (name, line)|
  text = add_imports(File.read(path), path.include?('bridge_transactions') || path.include?('test_status_writes'))
  text = replace_class(text, name, block(line))
  if path.include?('workflow_composition')
    old = method_code(text, 'test_controlled_workflow_close_owns_citation_turn_lifecycle', '')
    text = text.sub(old, old.rstrip + "\n" + block(3483) + "\n\n")
  elsif path.include?('bridge_transactions') || path.include?('test_status_writes')
    addition = block(path.include?('bridge_transactions') ? 3695 : 3824)
    pattern = /^class _ForbiddenReceiptWriter.*?(?=^(?:class |def |async def |@)|\z)/m
    text = text.sub(pattern) { |matched| matched.rstrip + "\n\n" + addition + "\n\n" }
  end
  if path.include?('bridge_transactions')
    old = method_code(text, 'test_actual_clean_drains_original_ack_before_entering_resource_transaction', '')
    part = old[/    class ActualResourceTransaction:.*?(?=^    \S)/m]
    raise 'missing class' unless part
    text = text.sub(part, block(3710) + "\n")
    text = text.gsub('await handoff._direct(admission.turn_id, reason)', 'await handoff._direct_owned(record, cleanup, reason)')
    part = text[/    class Routes:.*?(?=^    class Citations:)/m]
    raise 'missing routes' unless part
    text = text.sub(part, block(3765) + "\n\n")
  elsif path.include?('test_status_writes')
    text = text.sub('test_worker_facet_exposes_only_the_three_repository_operations', 'test_worker_facet_exposes_only_ordinary_and_route_repository_operations')
    text = replace(text, '{"claim", "require_claim", "_record_candidate"}', block(1044).strip)
  end
  write(path, text)
end
path = 'tests/integration/search/test_search_operation_handoff.py'
text = add_imports(File.read(path))
construct = block(3500).split('@pytest.mark.asyncio')[1].strip
text = replace_def(text, 'test_constructor_keeps_exact_tracking_dependencies', construct, '')
text = replace(text, '"close_owned_turn": routes.close_turn,', '"close_owned_turn": routes.close_owned_turn,')
{
 'test_close_fences_running_producer_and_joins_quiescence' => [3545,'    original_close =','    dependencies["route_lifecycle"].close_turn = close'],
 'test_shared_owner_published_before_start_and_repeated_cancel' => [3562,'    original =','    dependencies["route_lifecycle"].close_turn = held'],
 'test_cleanup_failures_are_terminal_and_failed_proof' => [3587,'    async def routes(', '    async def citations('],
 'test_fallback_self_join_settles_and_preserves_setup_error' => [3617,'    async def routes(', '    dependencies["route_lifecycle"].close_turn = routes'],
 'test_failure_hands_off_before_method_exit_and_external_close_coalesces' => [3633,'    original =','    dependencies["route_lifecycle"].close_turn = held'],
}.each do |name,(line,start_marker,end_marker)|
  old = method_code(text,name,'')
  start = old.index(start_marker)
  stop = old.index(end_marker,start)
  raise "missing markers #{name}" unless start && stop
  stop += end_marker.size unless end_marker.include?('async def citations')
  changed = old.dup
  changed[start...stop] = block(line).rstrip + "\n\n"
  changed = changed.sub('dependencies["route_lifecycle"].close_turn = routes','dependencies["route_lifecycle"].close_owned_turn = routes')
  text = text.sub(old,changed)
end
write(path,text)
path = 'tests/integration/search/test_search_route_persistence.py'
text = File.read(path)
anchor = text.index('        if sql.startswith("SELECT id,idempotency_key,state,expires_at')
unless anchor
  anchor = text.index("        if sql.startswith(\n            \"SELECT id,idempotency_key,state,expires_at")
end
raise 'marker reader anchor' unless anchor
text.insert(anchor, block(2886))
anchor = text.index('        if sql.startswith("DELETE FROM idempotency_receipts")')
raise 'marker writer anchor' unless anchor
text.insert(anchor, block(2915))
write(path,text)
path = 'tests/integration/api/test_guest_bootstrap.py'
text = File.read(path)
anchor = text.index('    assert workflow._status_repository is')
raise 'composition anchor' unless anchor
finish = text.index("\n", anchor)
text.insert(finish+1, block(3855))
write(path,text)
