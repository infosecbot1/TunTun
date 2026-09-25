# Retain validated PTT cleanup proof

Accepted 2026-09-21, SOURCE/OFFLINE only, uncommitted. Root final-v4: 914 passed;
independent reviews, statics, exact reviewed hashes and preservation verified.
Full Phase 1, global privacy coverage and real home/robot qualification remain open.

## Scope and authority

Small internal correction covered by the user's standing approval. No new public
authority, deadline, protocol message, dependency or cancellation controller.
Source/offline work only; no Git writes, installs, live network, robot, VPN,
credentials, real recording or installed-database actions. Existing isolated
`feat/live-cloud-production-composition` worktree is preserved.

## Observed defect

An event-clock probe holds live factory setup until the real offline Edge has
timed out and emitted ERROR and a complete SAFETY_RECEIPT. Actual bridge receive
consumes both, then sees EOF. Cleanup ignores the retained receipt and waits for
another. Supervisor teardown cancels that wait, leaving CLEANUP_INCOMPLETE,
SAFETY_BLOCKED and the same cleanup-note shape as the earlier installed failure.
The original combined-run initiating cause remains unproven.

The offline byte-pipe also consumes EOF only once. Repeated reads should continue
returning EOF after buffered bytes drain, as a real stream does. That fixture
defect changes timing but is distinct from the bridge's discarded proof.

## Options and selected design

1. Reuse the exact guard-accepted receipt already owned by this bridge, validate
   the ACK through the existing duplex guard, and commit success only after the
   actual write. Selected: consistent with the wake-playback bridge precedent.
2. Change startup ordering/introduce a preparatory handshake. This affects session
   admission and safety-binding ownership and is not needed for this correction.
3. Increase deadlines or accept EOF without proof. Rejected: neither repairs the
   ownership defect and the latter weakens the safety contract.

Retained proof is not a success override: missing/incomplete proof, poisoned
protocol state, ACK failure/cancellation and process-close failure remain
unsuccessful. Wrong-turn, duplicate, invalid-sequence or malformed subsequent
input cannot be laundered into success by a previously valid receipt. Repeated
close must not emit a second ACK. Both cleanup-acquired and receive-acquired
receipts use the same validated ACK path. Existing cancellation propagation and
committed-send semantics remain unchanged.

Correct the offline pipe's EOF fidelity independently. Promote the delayed
factory probe to an installed integration regression using the real SQL owners,
factory, supervisor, bridge and Edge, with only external boundaries and the Edge
clock synthetic. Assert no provider requests, real owner release, complete proof,
one positive ACK and no owned tasks before loop teardown. Edge timeout remains a
non-completed turn. Core's existing transport-unusable cleanup branch reports
CLEANUP_INCOMPLETE when that peer is already closed; preserve that conservative
conversation result while proving physical receipt acceptance and owner release.
The test must not relabel it as successful conversation or alter the supervisor.

## Acceptance

- [x] Bridge regression fails before repair and passes afterward; negative
  controls preserve fail-closed behavior and no duplicate ACK.
- [x] Offline pipe repeats EOF after draining buffered data without blocking.
- [x] Delayed installed startup terminates without the proof-loss cleanup error,
  keeps its non-completed outcome, and releases all actual owners.
- [x] Focused and covering tests, statics, independent reviews and preservation
  audit pass. No original-v1-causation or home-readiness claim follows.

Self-review: scope is limited to retained proof and deterministic regression
fidelity. No new approval or unresolved public-policy decision is introduced.
