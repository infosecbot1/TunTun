# Exact narrow authentication migration: 44 callsites

2026-09-25. SOURCE-ONLY proposal. This agent changed Markdown only. No Python
files, Python/imports, runtime, native calls, Git writes, network, or credentials.
ROOT applies and verifies. Native custody permissions remain unchanged.

## Scope and correction

The 44 expressions below take only `.identity_services.authentication` from a
full identity container. Construct the same real `LocalAuthenticationService`
directly, using the same raw factory, clock, binding verifier, parameter verifier,
and key material as production. No identity/profile/enrollment services, family
guard, installation authority, worker, or added facade is created by this helper.

The KDF peer test uses **two distinct factory objects over the same engine**.
Preserve `uow_factory` and `uow_factory_peer` separately. My earlier migration note
incorrectly described them as the same raw factory; that note has been corrected.

Do not change `test_subject_revocation_closes_local_auth_authorities` in
`test_local_authentication.py`. It needs the real full container and remains an
explicit accepted-fixture migration outside this patch. Its builder import stays.

## 1. Complete shared helper patch

`tests/identity_support.py` already imports `cast`, `AsyncUnitOfWorkFactory`, both
binding verifier types, `Task1IdentityKeyBundle`, and `IdentityUnitOfWorkFactory`.
Add only the local-auth imports and complete helper below.

```diff
*** Begin Patch
*** Update File: tests/identity_support.py
@@
-from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutQualificationV1
+from tuntun_core.services.auth.local import ClockPort as LocalAuthenticationClockPort
+from tuntun_core.services.auth.local import LocalAuthenticationService
+from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutQualificationV1
@@
-def build_test_task1_accounting_factory(
+def build_test_local_authentication(
+    factory: AsyncUnitOfWorkFactory,
+    clock: LocalAuthenticationClockPort,
+    keys: Task1IdentityKeyBundle,
+) -> LocalAuthenticationService:
+    """Compose real local auth without identity writers or factory allocation."""
+    authentication = LocalAuthenticationService(
+        cast(IdentityUnitOfWorkFactory, factory),
+        clock,
+        ActionBindingVerifier(),
+        ActionParameterBindingVerifier(
+            keys.action_parameters.root_key,
+            key_id=keys.action_parameters.key_id,
+        ),
+        secret_root=keys.receipt.root_key,
+        secret_key_id=keys.receipt.key_id,
+        binding_root=keys.action_parameters.root_key,
+        binding_key_id=keys.action_parameters.key_id,
+    )
+    authentication.require_uow_factory(factory)
+    return authentication
+
+
+def build_test_task1_accounting_factory(
*** End Patch
```

Keep `build_test_task1_accounting_factory` and its existing accounting-facade
setup unchanged. This task narrows service composition, not the repository
facades available to each existing test. Rename now-unused unpacked guard locals
as specified below; do not remove accounting facades as an incidental cleanup.

## 2. Local authentication file: 40 expression replacements

File: `tests/integration/identity/test_local_authentication.py`.

Import patch:

```diff
*** Begin Patch
*** Update File: tests/integration/identity/test_local_authentication.py
@@
 from tests.identity_support import (
+    build_test_local_authentication,
     build_test_task1_accounting_factory,
     task1_test_identity_keys,
 )
*** End Patch
```

### Exact repeated substitution A: 37 occurrences

Replace this exact six-line block, including its eight-space indentation:

```python
        auth = build_task1_identity_container(
            uow_factory,
            clock,
            keys,
            budget_guard=uow_factory_budget_guard,
        ).identity_services.authentication
```

with this single line:

```python
        auth = build_test_local_authentication(uow_factory, clock, keys)
```

The 37 old start-line anchors are:

```text
142, 289, 591, 677, 759, 850, 924, 1002, 1076, 1139,
1220, 1298, 1367, 1448, 1520, 1569, 1655, 1743, 1835,
1925, 2017, 2085, 2167, 2252, 2341, 2467, 2585, 2734,
2883, 2935, 3073, 3219, 3397, 3471, 3548, 3619, 3718
```

These anchors are an application audit, not a line-offset patch: match the exact
text and expected count. The full revocation-container expression at old line
3810 does not match this block and must remain unchanged.

### Exact substitution B: the peer instance, one occurrence

Old (~2943):

```python
        auth_peer = build_task1_identity_container(
            uow_factory_peer,
            clock,
            keys,
            budget_guard=uow_factory_peer_budget_guard,
        ).identity_services.authentication
```

New:

```python
        auth_peer = build_test_local_authentication(uow_factory_peer, clock, keys)
```

### Exact substitution C: confirmed timer helper, one occurrence

Old (~4035; four-space indentation):

```python
    auth = build_task1_identity_container(
        uow_factory,
        clock,
        keys,
        budget_guard=uow_factory_budget_guard,
    ).identity_services.authentication
```

New:

```python
    auth = build_test_local_authentication(uow_factory, clock, keys)
```

### Exact substitution D: existing native grant helper, one occurrence

Old (~4304):

```python
        auth = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
        ).identity_services.authentication
```

New:

```python
        auth = build_test_local_authentication(factory, clock, keys)
```

This does not authorize running `_lockout_local_grant_runtime`; it remains a
custom native database lifecycle outside the accepted issued-install route.

### Exact unused-local substitutions for A/C (38 occurrences), B (one), D (one)

For the 38 containing functions of substitutions A and C, change only the
factory unpacking statement:

```python
    uow_factory, uow_factory_budget_guard = build_test_task1_accounting_factory(
```

to:

```python
    uow_factory, _uow_factory_budget_guard = build_test_task1_accounting_factory(
```

The 38 old declaration-line anchors are:

```text
136, 283, 585, 671, 753, 844, 918, 996, 1070, 1133,
1214, 1292, 1361, 1442, 1514, 1563, 1649, 1737, 1829,
1919, 2011, 2079, 2161, 2246, 2335, 2459, 2577, 2726,
2877, 2924, 3067, 3213, 3356, 3465, 3542, 3613, 3712, 4030
```

There are 39 identical unindented-four-space declaration patterns in the source;
**exclude the declaration at old line 3804 inside
`test_subject_revocation_closes_local_auth_authorities`**. Do not globally rename
that variable or modify its full-builder keyword. Scope the replacement to the
38 selected function bodies or explicitly preserve the complete revocation test.

For B, replace the exact one-line declaration at old line 2929:

```python
    uow_factory_peer, uow_factory_peer_budget_guard = build_test_task1_accounting_factory(
```

with:

```python
    uow_factory_peer, _uow_factory_peer_budget_guard = build_test_task1_accounting_factory(
```

For D, replace the exact one-line declaration at old line 4302:

```python
        factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
```

with:

```python
        factory, _budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
```

Keep all factory cleanup, credential provisioning, SQL data, assertions,
monkeypatches, deadlines, KDF observations, and admission checks unchanged.

## 3. Security recovery file: two replacements

File: `tests/security/test_recovery.py`. Its old full-builder import becomes
unused; its base factory import remains needed by the independent recovery
constructor.

```diff
*** Begin Patch
*** Update File: tests/security/test_recovery.py
@@
 from tuntun_core.bootstrap.container import (
-    build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
@@
 from tests.identity_support import (
+    build_test_local_authentication,
     build_test_task1_accounting_factory,
     task1_test_identity_keys,
 )
*** End Patch
```

Replace exactly two occurrences of:

```python
    authentication = build_task1_identity_container(
        uow_factory,
        clock,
        keys,
        budget_guard=budget_guard,
    ).identity_services.authentication
```

with:

```python
    authentication = build_test_local_authentication(uow_factory, clock, keys)
```

The containing functions are `_services` (old call line 201) and
`test_owner_passkey_step_up_reader_rejects_recovery_grant_before_binding_parse`
(old call line 1006). Replace exactly their two declarations:

```python
    uow_factory, budget_guard = build_test_task1_accounting_factory(
```

with:

```python
    uow_factory, _budget_guard = build_test_task1_accounting_factory(
```

Keep `_presence_service`, `_recovery_service`, existing keys, and authentication
instance assertions unchanged. Their separate factory architecture is not changed
or asserted acceptable native execution by this bounded patch.

## 4. Action repository file: two replacements

File: `tests/integration/actions/test_action_repository.py`.

```diff
*** Begin Patch
*** Update File: tests/integration/actions/test_action_repository.py
@@
-from tuntun_core.bootstrap.container import (
-    build_task1_identity_container,
-)
@@
 from tests.identity_support import (
+    build_test_local_authentication,
     build_test_task1_accounting_factory,
     task1_test_identity_keys,
 )
*** End Patch
```

In `_claim_factory_with_authority` (~621), replace exactly:

```python
    authentication = build_task1_identity_container(
        factory,
        clock,
        keys,
        budget_guard=factory_budget_guard,
    ).identity_services.authentication
```

with:

```python
    authentication = build_test_local_authentication(factory, clock, keys)
```

In `test_action_execution_claim_rejects_recovery_assurance_for_pending_non_recovery_proposal`
(~1036), replace exactly:

```python
    real_authentication = build_task1_identity_container(
        factory,
        clock,
        keys,
        budget_guard=factory_budget_guard,
    ).identity_services.authentication
```

with:

```python
    real_authentication = build_test_local_authentication(factory, clock, keys)
```

Replace exactly the two unpacking statements in these same functions:

```python
    factory, factory_budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
```

with:

```python
    factory, _factory_budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
```

Keep existing action/receipt/claim facade registration and all authority binding
and rejection assertions intact. No family facade is needed to test the actual
local authentication dependency of those claim authorities.

## 5. Optional non-native constructor regression test

Suggested complete file: `tests/unit/auth/test_local_authentication_composition.py`.
This deliberately uses an unopened factory sentinel only to prove the helper
does not allocate an original or touch the clock and preserves exact factory
identity. It does not exercise or claim SQL/native behavior, family qualification,
authorization success, credential verification, or native cleanup.

```python
from __future__ import annotations

from datetime import datetime
from typing import cast

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.auth.local import LocalAuthenticationService

from tests.identity_support import (
    build_test_local_authentication,
    task1_test_identity_keys,
)


class _UnopenedFactory:
    def __call__(self):
        raise AssertionError("authentication construction allocated an original")


class _UnreadClock:
    def now(self) -> datetime:
        raise AssertionError("authentication construction read the clock")


def test_narrow_auth_composition_preserves_factory_without_allocation():
    first_factory = cast(AsyncUnitOfWorkFactory, _UnopenedFactory())
    second_factory = cast(AsyncUnitOfWorkFactory, _UnopenedFactory())
    clock = _UnreadClock()
    keys = task1_test_identity_keys()

    first = build_test_local_authentication(first_factory, clock, keys)
    second = build_test_local_authentication(second_factory, clock, keys)

    assert type(first) is type(second) is LocalAuthenticationService
    first.require_uow_factory(first_factory)
    second.require_uow_factory(second_factory)
    with pytest.raises(TypeError, match="owner_lockout_authentication_factory_mismatch"):
        first.require_uow_factory(second_factory)
    with pytest.raises(TypeError, match="owner_lockout_authentication_factory_mismatch"):
        second.require_uow_factory(first_factory)
```

The production authentication constructor accepts an identity-UoW protocol and
does not enforce a concrete factory type, so the sentinel cast is an explicit
unit test seam. The test never claims that sentinel is a production factory or
that it can authenticate anyone. Native tests remain restricted to the existing
genuine issued-install/custody route.

## Application checks (ROOT only; none executed here)

- Exact selected substitutions: 37 + 1 + 1 + 1 + 2 + 2 = 44.
- Local-auth file retains exactly one `build_task1_identity_container(` call,
  solely inside `test_subject_revocation_closes_local_auth_authorities` and with
  its original accounting guard variable and full builder behavior.
- Security recovery and action repository files retain zero full-builder calls
  and zero full-builder imports; their existing native helpers are otherwise
  unchanged and not newly approved for execution.
- The narrow helper is referenced 40/2/2 times respectively. The new optional
  unit test adds two separate references, not additional migrated callsites.
- Shared helper introduces no fallback/default/optional guard or installation
  authority and never calls `factory()` or registers a facade.
- Formatting/type/unit-constructor checks can support this source migration.
  They do not establish 44 native tests passing, native custody acceptance, or
  complete required-authority migration elsewhere in the suite.
