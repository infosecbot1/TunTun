require 'digest'
require 'open3'
ROOT = File.expand_path('../..', __dir__)
Dir.chdir(ROOT)
BRIEF = File.readlines('.superpowers/sdd/search-owned-route-integration-task-1-brief.md')
def block(line)
  raise "not fence #{line}" unless BRIEF[line - 1].start_with?('```')
  BRIEF[line..].take_while { |s| !s.start_with?('```') }.join
end
def indent(code, spaces = 4)
  code.lines.map { |line| line.strip.empty? ? line : ' ' * spaces + line }.join
end
def method_code(text, name, prefix = '    ')
  text[/^#{prefix}(?:async )?def #{Regexp.escape(name)}\(.*?(?=^#{prefix}(?:@|(?:async )?def |class )|\z)/m] or raise "missing method #{name}"
end
def modify_method(text, name)
  old = method_code(text, name)
  text.sub(old, yield(old))
end
def production
  path = PROD[0]
  text = File.read(path)
  text = replace(text, 'Literal, NoReturn, Protocol', 'Literal, NoReturn, Protocol, cast')
  text = replace(text, '    AsyncUnitOfWorkProtocol,', "    AsyncUnitOfWorkProtocol,\n    AsyncUnitOfWorkReleaseSource,")
  text = replace(text, 'from tuntun_core.services.transactions.protocols import (', "from tuntun_core.services.storage_time import utc_storage, parse_utc_storage\nfrom tuntun_core.services.transactions.protocols import (")
  declarations, fields = block(147).split('# Add to _StatusSlot; the aliases/classes above may appear later in the module.\n')
  declarations, fields = block(147).split("# Add to _StatusSlot; the aliases/classes above may appear later in the module.\n")
  text = replace(text, '    finish_attempted: bool = False', '    finish_attempted: bool = False' + "\n" + indent(fields))
  text = replace(text, 'def _sources(value: _SourceIds) -> None:', declarations + "\n" + block(261) + "\n" + block(506) + "\ndef _sources(value: _SourceIds) -> None:")
  text = replace(text, 'class _SearchStatusBridge:', indent(block(557)) + "\n\nclass _SearchStatusBridge:")
  text += "\n\n" + indent(block(594))
  text = replace(text, 'if self._slot is not None and not self._slot.retired:', "if self._slot is not None and (\n                not self._slot.retired\n                or self._slot.route_removal is not None\n                or (self._slot.attempt is not None and self._slot.attempt.original is not None)\n            ):")
  %w[_committed_start _body_mutation _route_attempt _receipt_attempt _reservation_attempt _retry].each do |name|
    text = modify_method(text, name) { |m| replace(m, '                or slot.attempt is not None', "                or slot.attempt is not None\n                or slot.route_removal is not None") }
  end
  text = replace(text, 'if slot.attempt is not None or slot.finish_attempted:', 'if slot.attempt is not None or slot.route_removal is not None or slot.finish_attempted:')
  %w[_bind _worker _ack _retry].each do |name|
    text = modify_method(text, name) do |m|
      m.sub(/^(    (?:async )?def .*?\) -> [^\n]+:\n)/m, "\\1        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == \"lifecycle\":\n            _reject()\n")
    end
  end
  text = modify_method(text, '_bind') { |m| replace(m, '            self._current(slot)', "            self._current(slot)\n            if slot.route_removal is not None:\n                _reject()") }
  text = modify_method(text, '_worker') { |m| replace(m, 'if slot is None or slot.retired:', 'if slot is None or slot.retired or slot.route_removal is not None:') }
  text = modify_method(text, '_ack') do |m|
    m = replace(m, '            assert attempt is not None', "            assert attempt is not None\n            if slot.route_removal is not None:\n                _reject()")
    m = replace(m, 'if slot.attempt is not attempt or attempt.original is not original:', 'if slot.attempt is not attempt or attempt.original is not original or slot.route_removal is not None:')
    replace(m, '                    if slot.retired:', "                    if slot.retired:\n                        slot.route_removal_ack = None")
  end
  %w[_before_suspend _finish_owner].each { |name| text = modify_method(text, name) { |m| replace(m, "            if (\n", "            if (\n                slot.route_removal is not None\n                or\n") } }
  text = modify_method(text, '_resume') { |m| replace(m, 'if owner is None or slot.body_task is not None or slot.closing:', 'if owner is None or slot.body_task is not None or slot.closing or slot.route_removal is not None:') }
  replacements = indent(block(1143))
  %w[_pending _prepare_finish _released].each { |name| text = replace_def(text, name, method_code(replacements, name), '    ') }
  write(path, text)

  path = PROD[1]
  text = File.read(path)
  text = replace(text, '    _AsyncOutcomeUoW,', "    _AsyncOutcomeUoW,\n    _RouteOriginalUoW,\n    _RouteRemovalToken,\n    _RouteRemovalAck,")
  start = text.index('class _Lifecycle(')
  stop = text.index('class _HandoffStatusUoWFactory(')
  text[start...stop] = block(1204).split('# Add to the existing')[0]
  writers = block(1204).split('# Add to the existing _HandoffStatusWriter, retaining transition_in_uow unchanged.\n')[1]
  writers = block(1204).split("# Add to the existing _HandoffStatusWriter, retaining transition_in_uow unchanged.\n")[1].split('# In _OperationHandoff')[0]
  text = replace(text, 'class _SearchOperationClosed(RuntimeError):', indent(writers) + "\n\nclass _SearchOperationClosed(RuntimeError):")
  text = replace(text, 'routes: _Lifecycle,', 'routes: _RouteLifecycle,')
  text = replace(text, 'citations: _Lifecycle,', 'citations: _CitationLifecycle,')
  text = replace(text, '    def _status_owner(', indent(block(1251)) + "\n\n    def _status_owner(")
  text = modify_method(text, '_status_owner') { |m| m.sub(/^(    def .*? -> None:\n)/m, "\\1" + indent(block(1325), 8)) }
  text = modify_method(text, '_status_wait_attempt') { |m| replace(m, 'signal = self.status._pending(record.status)', 'signal = self.status._pending(record.status, waiting_owner=asyncio.current_task())') }
  text = replace(text, '        ready = self.status._prepare_finish(record.status)', indent(block(1338), 8) + '        ready = self.status._prepare_finish(record.status)')
  text = replace(text, '    def _fault(self) -> None:', indent(block(1345)) + "\n\n    def _fault(self) -> None:")
  text = replace(text, "            finally:\n                cleanup.fallback_driver = None\n                cleanup.settlement.set_result(_Result(cleanup.setup_error))", indent(block(1363).rstrip, 12))
  text = replace_def(text, '_clean', indent(block(1378)), '    ')
  write(path, text)

  path = PROD[2]
  text = File.read(path)
  imports = block(1764)
  imports.scan(/from .*?\n\)/m).each do |imp|
    header = imp.lines[0].strip
    text = text.sub(/#{Regexp.escape(header)}\n.*?\n\)/m, imp)
  end
  text = text.sub(/@dataclass\(frozen=True, slots=True\)\nclass _StatusRow:.*?(?=^def _status_row)/m, block(1803) + "\n\n")
  text = modify_method(text, '_status_row', &nil) if false
  old = text[/^def _status_row.*?(?=^class SqlSearchStatusRepository)/m]
  raise 'status row not found' unless old
  first = old.index('    if current:\n')
  first = old.index("    if current:\n")
  raise 'current not found' unless first
  text = text.sub(old, old[0...first] + block(1828) + "\n\n" + block(1865) + "\n\n")
  text += "\n\n" + [1923,2045,2448].map { |line| block(line) }.join("\n\n")
  write(path, text)

  path = PROD[3]
  text = File.read(path)
  text = text.sub(/^from typing import (.*)$/, 'from typing import TYPE_CHECKING, \\1') unless text.include?('TYPE_CHECKING')
  text = replace(text, 'class SearchDenied(', "if TYPE_CHECKING:\n    from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record, _Cleanup\n    from tuntun_core.workflows.conversation import SearchCloseReason\n\n\nclass SearchDenied(")
  marker = block(2688)
  %w[_search_route_consume_markers _require_exact_search_route_consume_marker].each { |name| text = replace_def(text, name, method_code(marker, name, '')) }
  text = replace_def(text, 'release_and_delete_proven_unsent_search_routes_in_transaction', block(2729) + "\n\n" + block(2836))
  helper, owned = block(3073).split("# Method on SearchRouteTurnLifecycle.\n")
  text = replace(text, 'class SearchRouteTurnLifecycle:', helper + "\n\nclass SearchRouteTurnLifecycle:")
  text = replace(text, 'def _profile(value:', indent(owned) + "\n\ndef _profile(value:")
  write(path, text)

  path = PROD[4]
  text = File.read(path)
  text = text.sub(/from tuntun_core.services.search.status_writes import \(.*?\n\)/m, block(3262).rstrip)
  text = text.sub(/^if TYPE_CHECKING:.*?(?=^class _StatusOriginalUoW)/m, block(3274) + "\n\n")
  text = text.sub(/^class _StatusOriginalUoW.*?(?=^class )/m, block(3285) + "\n\n")
  pos = text.index('class _WorkflowStatusWriter')
  finish = text.index(/^def _status_note/, pos + 1)
  text.insert(finish, block(3304) + "\n\n")
  text = text.sub(/^class SearchRouteTurnLifecyclePort.*?(?=^class |^@)/m, block(3323) + "\n\n")
  text = replace(text, "        if not callable(getattr(route_lifecycle, \"close_turn\", None)):\n            raise TypeError(\"search route turn lifecycle required\")", block(3339).rstrip)
  write(path, text)
end
def write(path, content)
  old = File.exist?(path) ? File.read(path) : nil
  return if old == content
  patch = "*** Begin Patch\n"
  if old
    patch += "*** Update File: #{path}\n@@\n"
    patch += old.lines.map { |s| '-' + s.chomp + "\n" }.join
    patch += content.lines.map { |s| '+' + s.chomp + "\n" }.join
  else
    patch += "*** Add File: #{path}\n"
    patch += content.lines.map { |s| '+' + s.chomp + "\n" }.join
  end
  patch += "*** End Patch\n"
  out, status = Open3.capture2e('apply_patch', stdin_data: patch)
  raise out unless status.success?
  puts out
end
def replace(text, old, new)
  raise "missing #{old[0,100]}" unless text.include?(old)
  text.sub(old, new)
end
def replace_def(text, name, code, indent = '')
  pattern = /^#{indent}(?:async )?def #{Regexp.escape(name)}\(.*?(?=^#{indent}(?:@|(?:async )?def |class )|\z)/m
  raise "missing def #{name}" unless text.match?(pattern)
  text.sub(pattern, code.rstrip + "\n\n\n")
end
PROD = %w[services/search/status_writes.py services/search/operation_handoff.py adapters/sqlcipher/search_status_repository.py services/search/route_authorization.py services/search/workflow.py].map { |p| 'apps/core/src/tuntun_core/' + p }
TESTS = %w[tests/fixtures/search_status_owned.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_status_workflow_shell.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_search_status_bridge_transactions.py tests/unit/search/test_status_writes.py tests/integration/api/test_guest_bootstrap.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py]
if ARGV[0] == 'before'
  manifest = (PROD + TESTS).map do |path|
    if File.exist?(path)
      value = File.read(path)
      write('.superpowers/sdd/search-owned-route-integration-before/' + path, value)
      "#{Digest::SHA256.hexdigest(value)}  #{path}"
    else
      "ABSENT  #{path}"
    end
  end
  write('.superpowers/sdd/search-owned-route-integration-before/manifest.sha256', manifest.join("\n") + "\n")
elsif ARGV[0] == 'production'
  production
elsif ARGV[0] == 'tests'
  path = 'tests/integration/search/test_search_owned_route_entry_faults.py'
  text = File.read(path)
  text = replace(text, 'from uuid import UUID', "from uuid import UUID, uuid4\nfrom typing import Literal\nfrom threading import get_ident\nfrom sqlalchemy import event\nfrom tuntun_contracts.base import Commitment\nfrom tuntun_core.services.privacy.route_receipts import PrivacyRouteReceiptDraft, PrivacyRouteReceiptRepository")
  text = replace(text, "    SqlSearchRouteAuthorizations,", "    SqlSearchRouteAuthorizations,\n    release_and_delete_proven_unsent_search_routes_in_transaction,")
  text = replace_def(text, '_assert_cleanup_error', block(3959))
  text += "\n\n" + [3992,4100,4214,4254,4294,4378,4456,4535].map { |line| block(line) }.join("\n\n")
  write(path, text)
  write('tests/integration/search/test_search_owned_route_capture_authority.py', block(4715))
  write('tests/integration/search/test_search_owned_route_delivery.py', [5353,5519,5621,5725,5789,5922].map { |line| block(line) }.join("\n\n"))
  write('tests/integration/search/test_search_owned_route_empty_released.py', block(6116))
  path = 'tests/integration/search/test_search_operation_handoff.py'
  text = File.read(path)
  text = replace(text, 'from dataclasses import replace', "from dataclasses import replace\nfrom types import SimpleNamespace")
  addition = block(3500).split('@pytest.mark.asyncio')[2..].join('@pytest.mark.asyncio')
  addition = '@pytest.mark.asyncio' + addition
  # Negative construction must not depend on positive-only fixture migration.
  addition = addition.sub('"close_owned_turn": routes.close_owned_turn,', '"close_owned_turn": routes.close_turn,')
  text += "\n\n" + addition
  write(path, text)
end
