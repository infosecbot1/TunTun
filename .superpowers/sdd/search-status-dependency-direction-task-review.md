# Search status dependency-direction task review

Artifact status: populated and source-only reverified at the exact assigned
worktree path after ROOT reported an empty read.

## Review boundary

Source-only independent review of the saved six-path delta in
`search-status-dependency-direction-task-review.diff` against
`search-status-dependency-direction-task-before/`, plus the immediate imports and
callers of the two relocated names. No tests, interpreters, linters, installed
operations, network operations, or Git writes were run by this reviewer.

## Spec verdict: PASS (source contract)

No actionable spec findings.

- `apps/core/src/tuntun_core/services/search/status_lifecycle.py:25-40` is now the
  sole declaration site for the unchanged ordered eight-value
  `SearchStatusTransitionEvent` and the exact two-field `LegacySearchRouteKey`
  with `frozen=True`, `slots=True`, and no `__post_init__`.
- `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:37-46`
  imports and explicitly re-exports the service-owned objects themselves. Its
  existing annotation at line 84, transition signature at line 766, and legacy
  construction at lines 1689-1693 therefore all use the same class/type-alias
  objects; there is no parallel declaration, wrapper, or subclass.
- The three forbidden service-to-adapter annotation imports are redirected
  without signature changes at
  `apps/core/src/tuntun_core/services/search/two_pass.py:47-49`,
  `apps/core/src/tuntun_core/services/search/workflow.py:72-75`, and
  `apps/core/src/tuntun_core/services/search/status_writes.py:23-25`.
- `tests/unit/search/test_status_lifecycle.py:137-161` locks the requested legacy
  adapter identity, two-field/frozen/slotted/no-post-init metadata, frozen
  behavior, and ordered event values.
- The saved delta contains only the two relocated declarations, the two
  same-object compatibility exports, the three annotation-import redirects, and
  the focused regression. No validation, repository behavior, or control flow is
  changed.

The intentional metadata consequence remains: `LegacySearchRouteKey.__module__`
is now `tuntun_core.services.search.status_lifecycle`, including when reached
through the adapter export. The inspected immediate callers use construction,
annotations, dataclass fields, equality, and exact type/frozen checks; none
depends on the former qualified module name.

## Code-quality verdict: PASS

No actionable code-quality findings.

The explicit same-name aliases make the compatibility surface unambiguous. The
service-side imports remain annotation-only under `TYPE_CHECKING`, so the move
does not introduce a runtime dependency cycle. The regression is narrowly
placed in the existing lifecycle unit module and directly covers the relocation
contract without adding fixtures or behavior.

## Acceptance boundary

This is a passing source review only, not Phase 1 acceptance. The implementation
report records focused, contract, integration, Ruff, mypy, and whitespace gates,
but this reviewer did not rerun them under the source-only authority. ROOT's
pending independent verification remains authoritative.
