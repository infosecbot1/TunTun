# Shared commissioning DTO extraction — independent bounded review

## Verdicts

- **Spec: ISSUES**
- **Code quality: NEEDS_FIXES**

This review is limited to the single shared commissioning DTO extraction described by
the task brief. It is not a whole-branch, Phase 1, commissioning, deployment, or
home-play readiness assessment.

## Findings

### Important — production import-order lint was disabled outside the prescribed Edge edit

`apps/edge/src/tuntun_edge/transport/commissioning.py:3-4` adds a module-level
`# ruff: noqa: I001`. The brief requires the Edge change to consist only of the listed
import/reexports and exact deletion of the moved definitions, and Step 8 specifically
requires confirmation that only those changes occurred. It also directs any import
sorting failure to be fixed with an exact scoped ordering correction. A file-level
suppression is neither a reexport nor a deletion, and it disables import-order checking
for the entire production module, including unrelated future imports. Remove the
suppression and order the imports so the scoped Ruff check passes without globally
waiving `I001`.

The same pattern appears in the new test at
`tests/contract/reachy/test_commissioning_public_contracts.py:3-5`, where file-level
`B009` and `I001` suppressions replace narrowly compliant code/ordering. That is less
risky because the file is new test code, but it reinforces the test-hygiene concern:
use narrow ignores only where unavoidable, and sort imports rather than disabling the
rule for the full module.

## Compliance assessment

Apart from the finding above, the supplied before-relative package supports the
requested extraction:

- The shared module defines exactly the five named `ContractModel` classes and the
  three named pure helpers.
- The moved annotations, validators, error strings, schema literals, field order, and
  helper bodies match the removed Edge definitions in the supplied diff.
- Edge imports and reexports the same class, alias, constant, and helper objects;
  `KeyId = ArtifactHandle` remains Edge-local.
- The diff leaves private artifact, proof, assurance, state, protocol, issuer,
  generator, lifecycle, legacy, and certificate-digest helpers in Edge.
- No package-root export, dependency, lockfile, registration, builder, local-console
  gate, or existing-test change appears in the supplied three-path package.
- The implementation retains acceptance of RFC1918 network/broadcast-looking values,
  legacy endpoint IDs, and the prior PEM wrapper/token validation scope. It adds no
  digest-to-key correspondence validation.
- The shared module uses syntax compatible with the stated Python 3.11 floor.

## Evidence and test-hygiene assessment

The report's original compatibility selection was genuinely contaminated: `-k
'schema or canonical or rejects or accepted'` also selected three identity cases whose
parameter IDs contained `canonical`, so its three missing-module failures did not
demonstrate a production regression. They nevertheless meant that the originally
prescribed all-green pre-move compatibility step had not been satisfied by that run.
Root subsequently reports a replacement SHA-pinned beforeimage run that binds only the
behavior tests and passes 170 cases with 27 deselected. That replacement is an
appropriate resolution of the evidence gap and does not require frozen source changes;
root should retain its command and raw output in the final evidence.

The disclosed LangChain, `audioop`, and mypy configuration diagnostics are plausibly
inherited and are not connected to any changed hunk in this package. The two omitted
distribution tests remain a real coverage limitation, not a source finding: their
build/install behavior was outside this task's allowed execution boundary and they
must not be represented as passed.

## Cannot verify in this review

Per the review constraints, I did not run Python, tests, static checks, hashes, Git
commands, builds, installations, or network operations. Therefore root must freshly
verify and retain evidence for:

- final runtime identity at the Edge and transport import paths;
- the five frozen schema digests and canonical-wire behavior;
- full new-test, regression, Ruff, formatting, and strict-mypy results, including the
  Python 3.11 static checks;
- the replacement pre-move compatibility run and its SHA-pinned beforeimage setup;
- final source hashes and confirmation that no paths outside the three implementation
  files changed;
- the unexecuted status of the two distribution tests and the inherited nature of the
  reported warnings.

The code-quality verdict remains **NEEDS_FIXES** and the spec verdict remains
**ISSUES** until the broad Ruff suppressions—especially the production `I001` waiver—
are removed or the specification owner explicitly accepts that deviation.

---

## Final source-only re-review addendum

### Final verdicts

- **Spec: COMPLIANT**
- **Code quality: APPROVED**

The final before-relative three-path package in
`.superpowers/sdd/shared-commissioning-task-1-final-review.diff` closes the original
Important finding. The file-level `I001` waiver has been removed from Edge, and the
reexports are now expressed as sorted single-name explicit reexport imports without a
lint suppression. The test module likewise removes its file-level `B009` and `I001`
waivers; the constant-name attribute lookups that triggered `B009` are direct attribute
accesses, while genuinely parametrized lookups remain dynamic.

The corrective changes do not alter the five shared model definitions, three helper
bodies, schemas, accepted values, error strings, normalization, or Edge object identity.
They introduce no package-root export, dependency, lockfile, registration, builder,
local-console gate, existing-test, or private Edge boundary change. The retained
explanatory comments do not suppress tooling or affect runtime behavior. No new
Critical, Important, or Minor source finding remains in this bounded task.

### Final cannot-verify items

This addendum is source-only. I did not run Python, tests, Ruff, formatting, mypy,
hashes, Git commands, AST probes, builds, installations, or network operations. Root
must retain fresh evidence for the combined regression/contract run, scoped static and
Python 3.11 checks, AST/scope verification, final three source hashes, and the continued
non-execution of the two out-of-bound distribution tests. These are verification
boundaries, not remaining source findings.
