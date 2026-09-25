### Spec Compliance

- ✅ Spec compliant for the Task 2 change reviewed. The shared reader uses metadata snapshots, fresh body authorization and final batch authorization; profile export uses metadata fingerprints at its final serialization gate; single export replaces the body-bearing ports with the canonical projector. Evidence: `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py:525`, `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py:621`, `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2598`, `apps/core/src/tuntun_core/services/data_lifecycle/export.py:1055`.
- ✅ The accepted-policy interpretation is preserved: actual owner authority is shared with profile export; child policy also passes the child checks; current K2/N1 membership and captured child generation are used without captured-class equality or a guardian-account-generation snapshot. Evidence: `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:271` and the `authorize_metadata_in_uow` implementation in the new `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py` diff.
- ⚠️ Cannot verify from this task diff: the original proposal/record writer's atomic grant consumption, complete source provenance, rollback behavior and actual WebAuthn ceremony. The tests import the existing writer fixture; those remain Task 1/Task 3 and final-increment gates. Relevant boundary: `tests/integration/memory/test_child_memory_projection.py:1`; reported integrated coverage: `.superpowers/sdd/child-memory-approved-path-task-2-report.md:118`.
- ⚠️ Cannot verify from this task diff: unchanged profile snapshot loading and its original profile/owner generation closure, worker facade implementation, installed guest behavior, and absence of an alternate conversation reader. The changed final profile gate calls the supplied existing closure, and no worker allowlist or provider consumer is added. Controller should retain the corresponding cross-task/source checks. Evidence: `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2598`, `.superpowers/sdd/child-memory-approved-path-task-2-report.md:150`.

### Strengths

- `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py:621`: single export independently authorizes metadata, rechecks before body access, and performs a fresh final check. Its callers do not treat an authorization DTO as a bearer capability.
- `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2598`: profile export rechecks the original profile authority and exact metadata fingerprints in one final UoW, intersects the selected records, counts redactions and builds body mappings before rolling back that UoW.
- `apps/core/src/tuntun_core/services/data_lifecycle/export.py:1055`: the service retains command authorization before projection, rejects mismatched record scope, strictly reconstructs the returned contract and checks expiry before constructing the existing result format.
- `apps/core/src/tuntun_core/bootstrap/action_memory.py:682`: production composition injects the existing consent service and action-parameter commitment authority; the runtime exposes that same consent service for Task 3. The existing local writer-provider registration remains intact.
- `tests/integration/memory/test_child_memory_projection.py:1`: the added tests approve records through the actual writer/coordinator, observe executed SQL, exercise both audiences and all six durable kinds, and commit metadata/body race changes between UoWs. Corrupt final content is distinguished from pre-body authority denial. The new export tests exercise real projector/source serialization, rather than a policy-only mock.
- `apps/core/src/tuntun_core/services/memory/child_authority.py:154`: the one focused outside-diff check resolved the concrete risk that the reader's `household_all` branch might rely on unchecked child-safe evidence. `require_record` strictly reconstructs the authority and verifies its HMAC; the model enforces the exact child-safe grant equality at line 87 and restricts kind/audience at lines 61–62.

### Issues

#### Critical (Must Fix)

- None found in the reviewed Task 2 diff.

#### Important (Should Fix)

- None found in the reviewed Task 2 diff.

#### Minor (Nice to Have)

- `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py:536`: recall materializes all matching IDs and then loads per-record metadata/authority before applying its six-result bound. The output/body limit is correct, but candidate memory use and SQL work grow with the entire matching namespace, including denied rows. The implementer acknowledges the unbenchmarked cost at `.superpowers/sdd/child-memory-approved-path-task-2-report.md:145`. Consider bounded keyset candidate batches that preserve the exact metadata snapshot, ordering and visibility semantics; simply limiting the first SQL query to six would incorrectly let denied rows consume visible slots.
- `.superpowers/sdd/child-memory-approved-path-task-2-report.md:117`: the covering run reports one existing dependency warning, identified at line 148 as the LangGraph `JsonPlusSerializer` future `allowed_objects` default. The production typing run also reports an existing unused override note at line 126. These are nonblocking pre-existing verification noise, but the output is not pristine; track their dependency/configuration resolution separately without suppressing the warning indiscriminately.

### Assessment

**Task quality:** Approved, with the minor items above.

**Reasoning:** The change centralizes authority decisions and removes the old body-first export contracts while preserving exact result scope and the required current-owner/child-authority conjunction. No blocking correctness or maintainability defect was found within this task's scope; cross-task authority issuance and full-project delivery are not inferred from this approval.

**Checks:** Read the supplied incremental diff once against its captured dirty baseline, with Base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git rederivation or changed-source reread. Performed only the focused unchanged child-authority model/verification check named above. No tests were rerun: the supplied frozen-code evidence is 601 passing tests, Ruff/format success and scoped production typing success, with the reported noise recorded above. No source, Git, dependency or external-system changes were made; this review report is the sole written artifact.
