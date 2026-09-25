# Independent applied cancellation review

Verdict: **SPEC ACCEPT; QUALITY ACCEPT. No blocking findings.** The applied replacement preserves the accepted revision-2 controller and remains within its two-case scope. This is the applied-source gate; real-native cancellation/control execution remains ROOT's next gate.

Read the complete applied definition, full diff against the frozen before-image, saved model/static results and ROOT's static verifier source. Independently checked source/design/helper SHA-256 pins. The diff contains only the named cancellation definition and its singleton indirect guest decorator; neighboring definitions, imports, plugin setup and module helpers have no diff. The sole formatting change from accepted revision 2 is the `_settle_worker` call wrapping; it has identical arguments and control flow. ROOT's recorded AST comparison additionally reports exact revision-2 equivalence, all original normalized setup/operation/byte-oracle statements, unchanged other twenty-five tests/helpers/imports, and twenty-six definitions/149 source-expanded cases using the lockout fixture.

## SPEC

Both `kind=(decision,closure)` cases remain. Accepted staging and storage helpers preserve the original request/value construction, unrelated committed closure and byte snapshot order. The genuine repository class-method patch still performs the insert before `loop.call_soon_threadsafe(entered.set)` and retains `release.wait(10)`. Controller `wait_for(entered.wait(), 10)` and actual `task.cancel()` before release remain. The operation allocates its original inside its own tracked task, preserves explicit rollback in `finally`, and uses accepted same-task exit/close custody. The target-empty and exact unrelated-byte assertions remain in their original order after settlement, cancellation observation and gather.

The change uses one accepted factory, one canonical controller and one tracked operation. There is one child settlement call and at most one done-only gather. No new native owner, factory, timeout, cleanup retry, production authority or shared lifecycle edit appears. Verified shared-support, custody and production-terminal source hashes match those accepted during design review.

## QUALITY

Both prior P2 corrections are applied intact. Controller failures are retained first; completed non-cancelled task errors are inspected before selecting a saved settlement error; all locally observed errors enter existing diagnostics. Existing settlement errors and unresolved registration remain under shared custody. The expected-cancellation assertion is only attempted after successful settlement with no selected error and requires a done task. Final gather is done-only and guarded, so interruption becomes secondary to an existing primary or the first primary otherwise. The selected object is re-raised by identity after the last cleanup await. Unresolved children are not joined or silently unregistered. The original operation's rollback-error behavior and outer canonical error precedence are not redefined.

ROOT's recorded controller-model run (`ff3d58`, exit 0) reports all sixteen deterministic cases passed. Its saved result also retains the earlier temporary-script fence-extraction SyntaxError; that failed extraction is not described as a passing run. The model remains limited to actual extracted controller decisions against modeled boundaries, not real `_canonical_await` timing, native drain, rollback or release. ROOT's final static/lint/format run (`b1775a`, exit 0) reports all checks passed; the earlier formatting mismatch and correction are preserved separately. I read these records and verifier source but did not execute them.

## Pins and remaining gate

| Artifact | SHA-256 |
| --- | --- |
| Applied event source | `47a2d37cc92a06a3a536d53b9846c594343bb0161d6efab06c0c5113f661d810` |
| Frozen `cancellation-before.py` | `0fe5a111f3e30139f849b58bc7837cb6b9c4ab2cc74961d8f423c08981c74a0f` |
| Accepted revision-2 design | `67ae20b60497096fef67dde345bf03e62a830aed7770edfb5da6e3025dbde947` |
| Saved model result | `bd9deb0f07a1832ca08430835227eab83e5630920b925d9ca096df482dd675ed` |
| Saved static/lint/format result | `d9ebc5149eaa996ea40e3bf7f8dd0ca5d0092ca6f537b5f360809bde6ad9523e` |
| Worker support | `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc` |
| Original custody support | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| Production async unit of work | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |

Proceed to ROOT's separately authorized two real-native cases and three controls on this frozen source. This review does not claim those tests have passed. Only shell source/artifact reads, hashes, a text diff and this Markdown write were performed; no Python/import/static/model/test/native/Git execution or source edit.
