# Release-script type contracts — bounded repair design

2026-09-23. Root adopts this minor internal repair under the user's delegated
small-design authority. No new approval, release, authentication or retention
policy. No Git commit/publication or dependency installation is authorized.

## Intent and evidence

Root's actual script-inclusive mypy terminal417b6d found19 errors; complete
inventory is in search-revocation-accounting-root-acceptance.md. Source-only
report release-script-typing-diagnosis.md4bccbca1 traced every error; root fully
read b5d3cd and checked actual definitions/call sites868cc5/081c08/6df36e.
Eighteen errors are local typing/inference gaps. One is untyped jsonschema and
remains genuine dependency work under the standing no-install/network hold.

## Selected design

Keep public dependency constructors accepting object with the existing exact
callable checks. Add local, narrow protocols and TypeGuard predicates that
express those checks; preserve their exact error messages and all result type,
request class, binding, replay, authorization and closure checks. Concrete
composition builders publish the concrete types they already construct.
The checked internal request chain uses the exact two-member request union,
while public entry still requires exact classes. No runtime protocol membership
substitutes for the existing callable guards.

Alternative: annotate constructor arguments directly with protocols. This is
smaller but changes the expressed public object-admission contract; local
narrowing preserves it. A shared generalized adapter module would add unrelated
abstraction and is unnecessary for four dependency roles. Suppression/casts are
not a valid repair. No new Any escape hatch, type-ignore or mypy disable is
allowed; the existing dict[str, Any] payload parameter shape is retained in
the narrow role protocols rather than widened further.

Explicit dataclass keywords retain every existing exact-int/exact-bool parser;
variadic SignedEvidence tuple annotation retains one/two-review behavior.
Canonical signature payload returns the already-bytes canonicalizer directly.
Remove the two directly related cast(Any, verifier) calls once concrete builder
returns provide their actual contracts; other unrelated casts remain out of scope.

## Boundaries and verification

Five scripts and two named acceptance test modules only. No core, SQL, schema,
keys, installed data, network, device, real signature or ceremony operation.
No async ownership/cleanup/commit order change. Valid production objects keep
the same behavior; invalid dependency/request/result rejection stays in force.
Use existing root observed static RED, then exact current static output after
repair, plus constructor rejection and existing real synthetic release tests.
Do not manufacture behavioral RED for behavior already implemented. A result
with only the held jsonschema error is improvement but not whole-script PASS.
The full goal still requires that dependency and final release qualification.

Self-review: all19 diagnoses are classified; the held dependency is explicit;
protocol names/return types match actual inspected producers; no unresolved
product design or new public API/schema is introduced. Implementation is only
source-authorized until the sole runtime owner explicitly transfers its lane.
