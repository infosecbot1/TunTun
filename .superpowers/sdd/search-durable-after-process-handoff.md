# Durable search follow-on after process-first implementation

2026-09-24. SOURCE ONLY. This is not activation authority or full plan acceptance.

The process-first source checkpoint implements the mandatory original/factory/native
database/lease/epoch guard and fixture process roots separately. Its verification
is currently underway. Once accepted, preserve its exact implementation instead of
reapplying the duplicate guard code in durable plan Steps 3 and 4. Step 5 must add
only the missing-subject denial after the already-existing require_start_process
call, not duplicate the call. Preserve the accepted receiving-root None narrowing.

The existing process baseline is no longer a RED test for durable subject storage:
it must remain a compatibility gate. Durable activation needs a genuine existing-
interface regression for missing authenticated durable linkage, with old behavior
observed and original transaction/no-write assertions retained. A module import
failure because the new repository does not exist is not behavioral RED.

Root inventory fb51cf found one production _SearchStatusBridge constructor, already
guarded. Remaining unguarded fixture constructors are bridge-only mechanisms,
legacy read-only projections, preparation-only or intentionally foreign-negative
roots; do not activate fake process bindings on them. Future mandatory subject
admission still requires the explicit genuine capture migration for positive starts.

Capture-helper plan now connects setup failure and real session-finish task/error
custody to the existing shared _Database barrier: hash8dd014420576a83cef84c3a56934a3d419401f5e7b4f70400edcbf0a6db8b206,
ROOT scoped source reads350299/bd409c/d3c522. No code implementation or runtime
qualification follows; do not implement the old disconnected version.

Durable plan lines 849 onward still propose an alternate native factory with direct
aclose in finally. Do not regress the process-first additional-factory custody
contract: its actual owner must retain that alternate before first native use and
prove terminal close before engine disposal/lease release. The process-first
baseline's owned case and shared DB are distinct fixture roots; adapt the exact
actual root or reuse the existing focused process test, not a fictitious registry.

Migration remains reserved search0025 after installation0024; lockout0026 follows.
No schema or live database change has occurred. Full target quiescence/removal,
restart qualification, connected deletion and Phase 1 remain unfinished.
