# Initial event-state boundary — independent preflight

**Spec: Approved. Quality: Approved as a design boundary.** No concrete blocker
or missing constraint found. This is not implementation/runtime acceptance.

Read the complete initial-state adjudication and narrowly checked actual
repository, migration0022 and both staging retry callers. No imports, tests, SQL
or source/test edits were performed. Repository scaffolds are in progress and
were not reviewed as final implementation.

## Source-grounded conclusions

- `adapters/sqlcipher/approval_evidence.py:230–255` authenticates parent/request
  only. Its existing generic request methods do not inspect event slots; therefore
  substituting a separate initial-event read in the semantic service closes a
  real preflight omission without changing staging retry behavior.
- `services/actions/proposals.py:428–447` and
  `adapters/sqlcipher/local_memory.py:239–247` use generic request reads to verify
  original staged evidence on idempotent retries. Preserving these methods is
  necessary: a legitimate staged retry can already have a decision/closure.
- `migrations/versions/0022_owner_approval_evidence.py:58–70` permits independent
  decision/closure slots and enforces their composite request FK with CASCADE.
  Closure-only is reachable; retained events without their request are not a
  valid fixture under those constraints. No constraint bypass is needed.
- Existing `_check_parent` admits executed action parents and `_match` compares
  immutable request facts, not status. The adjudication correctly avoids a new
  pending-only requirement that would reject recording after mark_executed.
- Repository `_check_event_request` and `_event_slots` enforce exact namespace/
  version, owning commitment, request/decision/closure chronology, enrollment
  restrictions and opposite-slot validity. Shared snapshot reconstruction must
  preserve these checks, rather than add an alternate weaker event parser.

The exact asynchronous initial method, one primitive snapshot worker followed by
caller-side authentication, canonical legacy-only None, and rejection of either
existing slot form a coherent contract. Both preflight and record must call it;
the second call is required because preflight is not transferable authority.
Replay continues to require the authenticated original pair. Read rejection must
not repair state or change existing low-level idempotent put semantics.

## Acceptance limits

Require real callable RED and clean initial/legacy positives plus reachable
prior/malformed/cross-bound evidence negatives with actual rollback oracles, as
specified. Tests should keep the distinction between initial EVENT state and
parent status explicit. The later coordinator gate must independently prove
zero consumption/provider calls on initial-state failure; this design review and
scripted semantic port tests cannot establish that ordering. No public policy,
retention, schema, authority or transaction ownership expansion is adopted here.
