# Appendix: existing consumer final-writer races

Status: source-only proposal, 2026-09-24. This appendix was drafted from source
inspection. Its Python examples have not been imported, executed, or added to a
Python file. It adds evidence for existing fences; it proposes no new production
authorization policy.

## Evidence gap and scope

The current owner-lockout transaction tests exercise real consumers after
retirement, but do not carry already-verified work across retirement:

- `tests/integration/storage/test_owner_lockout_transaction.py:1171` verifies a
  login assertion separately, finishes retirement at the current line 1190, then
  starts the actual assertion service call at 1200. That call fails at its first
  challenge read.
- The registration test at 1214 similarly verifies attestation separately,
  finishes at 1233, then starts the registration service call at 1246.
- The local-surfaces test at 147 finishes at 150 before calling PIN verification
  at 155. The real KDF therefore does not run in that post-retirement call.

Add three cases to
`tests/integration/storage/test_owner_producer_epoch_fences.py`, using the
factory-defer pattern already present there. The exact source names below are
the durable references; line numbers describe the inspected source and may move.

| Case | Fixture variant | Real operation observed before deferral | Denial after retirement | Final original outcome |
| --- | --- | --- | --- | --- |
| Login assertion | `canonical_consumers` | `service._verify_assertion` | `webauthn_challenge_consumed` | `rolled_back` |
| Registration | `canonical_consumers` | `service._verifier.verify_registration` | `current_owner_authority_required` | `rolled_back` |
| PIN/KDF | `pending_action` | `service._verify_credential_response` through its real KDF executor | `authentication_challenge_not_open` | `committed` |

## Exact input and call signatures

No new authentication challenge, credential, grant, or session needs to be seeded.
The `canonical_consumers` fixture already supplies genuine usable inputs before
its retirement snapshot is reserved:

- `case.canonical_consumers.login_request` is a real `PasskeyAssertionRequest`
  for `case.old_canonical.open_login`. Its old credential has sign count 1; the
  signed pending assertion proves user verification and sign count 2. The service
  call is `await case.old_canonical.service.verify_passkey_assertion(request)`.
  Omitting the optional context deliberately selects the ordinary login branch.
- `case.canonical_consumers.registration_request` is a real
  `PasskeyRegistrationRequest`. Pass its matching
  `case.canonical_consumers.context` to
  `await service.verify_passkey_registration(request, context)`. The fixture's
  real attestation produces credential bytes `b"old pending owner registration"`,
  sign count 0, and user verification. Its challenge and consumed step-up grant
  already belong to the frozen retirement set.
- `case.old_local.open_pin` is the existing open PIN challenge. Construct only
  its response DTO, using the genuine fixture `PIN`:

  ```python
  AuthenticationResponse(
      challenge_id=case.old_local.open_pin.challenge_id,
      response=PIN,
      occurred_at=case.clock.now(),
  )
  ```

  Call `await case.services.authentication.verify(response)`. The fixture PIN
  credential is `case.pin_id`, uses the current Argon2id scheme, and is preserved
  by retirement. Denial must therefore come from the final challenge reread.

The input construction and genuine positive checks are in
`tests/owner_lockout_support.py:_old_canonical_consumers` (current lines
1145–1218), `_old_local_surfaces` (411–445), and `lockout_case`'s real PIN
provisioning (2055–2071).

## Draft code for the three cases

The following is an unexecuted implementation sketch intended for the existing
producer-fence test module. Its standard-library, pytest, and support imports
overlap the imports already there; merge them rather than duplicating them.

```python
import asyncio
from contextlib import asynccontextmanager

import pytest
from tuntun_contracts.policy import AuthenticationResponse

from tests.fixtures.owner_lockout_custody import (
    owner_custody_for,
    require_owner_observation,
)
from tests.integration.storage.test_owner_recovery_runtime import PIN
from tests.owner_lockout_support import (
    _canonical_await,
    _settle_worker,
    _tracked_worker,
)

# Already present in the target module:
# pytest_plugins = ("tests.owner_lockout_support",)
# pytestmark = pytest.mark.asyncio


def _consumer_race(case, consumer):
    if consumer == "pin":
        service = case.services.authentication
        response = AuthenticationResponse(
            challenge_id=case.old_local.open_pin.challenge_id,
            response=PIN,
            occurred_at=case.clock.now(),
        )

        def require_verified(args, kwargs, result):
            credential, secret = args
            assert kwargs == {}
            assert credential.credential_id == case.pin_id
            assert credential.factor == "pin"
            assert credential.verifier_scheme.startswith("argon2id-v1$")
            assert secret == PIN
            assert result.verified is True
            assert result.replacement is None

        return (
            service,
            "_verify_credential_response",
            lambda: service.verify(response),
            require_verified,
            "authentication_challenge_not_open",
            "committed",
        )

    old = case.canonical_consumers
    assert old is not None
    service = case.old_canonical.service
    if consumer == "login_assertion":

        def require_verified(args, kwargs, result):
            assertion, challenge, credential = args
            assert kwargs == {}
            assert assertion == old.login_request.assertion
            assert challenge == case.old_canonical.open_login.challenge_bytes
            assert credential == old.credential
            assert credential.sign_count == 1
            assert result.user_verified is True
            assert result.new_sign_count == 2
            assert result.credential_id == credential.credential_id_bytes

        return (
            service,
            "_verify_assertion",
            lambda: service.verify_passkey_assertion(old.login_request),
            require_verified,
            "webauthn_challenge_consumed",
            "rolled_back",
        )

    assert consumer == "registration"

    def require_verified(args, kwargs, result):
        assert args == ()
        assert kwargs == {
            "attestation": old.registration_request.attestation,
            "expected_challenge": old.registration_challenge.challenge_bytes,
            "expected_user_handle": old.credential.user_handle,
        }
        assert result.user_verified is True
        assert result.credential_id == b"old pending owner registration"
        assert result.sign_count == 0

    return (
        service._verifier,
        "verify_registration",
        lambda: service.verify_passkey_registration(
            old.registration_request, old.context
        ),
        require_verified,
        "current_owner_authority_required",
        "rolled_back",
    )


@pytest.mark.parametrize(
    ("consumer", "lockout_case"),
    [
        ("login_assertion", "canonical_consumers"),
        ("registration", "canonical_consumers"),
        ("pin", "pending_action"),
    ],
    indirect=["lockout_case"],
)
async def test_retirement_wins_after_real_crypto_before_consumer_final_writer(
    lockout_case, monkeypatch, consumer
):
    case = lockout_case
    target, method, consume, require_verified, denial, outcome = _consumer_race(
        case, consumer
    )
    verified, originals = [], []
    entered, release = asyncio.Event(), asyncio.Event()
    real_crypto = getattr(target, method)
    # Capture the fixture's currently installed allocation observer, not an
    # unobserved factory implementation or a new factory.
    real_make = type(case.factory).__call__
    worker = None

    def observe_crypto(*args, **kwargs):
        result = real_crypto(*args, **kwargs)
        require_verified(args, kwargs, result)
        verified.append(result)
        return result

    @asynccontextmanager
    async def delayed_writer():
        entered.set()
        await asyncio.wait_for(release.wait(), 10)
        # Allocate only after release, on the original consumer task, through
        # the captured custody observer. This is the genuine final SQL original.
        async with real_make(case.factory) as original:
            originals.append(original)
            yield original

    def make_after_crypto(factory):
        if factory is case.factory and asyncio.current_task() is worker and verified:
            return delayed_writer()
        return real_make(factory)

    with monkeypatch.context() as patch:
        patch.setattr(target, method, observe_crypto)
        patch.setattr(type(case.factory), "__call__", make_after_crypto)
        worker = _tracked_worker(case.factory, consume())
        primary = None
        try:
            await asyncio.wait_for(entered.wait(), 10)
            assert len(verified) == 1
            assert originals == []
            # Snapshot reads and KDF admission have completed; the final writer
            # has not even allocated an original/native owner.
            require_owner_observation(owner_custody_for(case.factory))

            replacement = await _canonical_await(
                case.factory, case.committer.finish(case.run_id, case.proof)
            )
            assert replacement.state == "replacement_committed"
            assert replacement.revision == 4
            assert await case.canonical_counts() == (1, 1, 2)
            before = await case.snapshot()

            release.set()
            with pytest.raises(PermissionError, match=f"^{denial}$"):
                await asyncio.wait_for(asyncio.shield(worker), 10)

            assert len(originals) == 1
            original = originals[0]
            assert original.terminal_release_complete
            assert original.transaction_outcome is not None
            assert original.transaction_outcome.exit_complete
            assert original.transaction_outcome.state == outcome
            require_owner_observation(owner_custody_for(case.factory))
            assert await case.snapshot() == before
            assert await case.canonical_counts() == (1, 1, 2)
            assert case.factor_validation_calls == 2
            assert case.replacement_insert_calls == 1
        except BaseException as error:
            primary = error
            raise
        finally:
            await _settle_worker(case.factory, worker, release, primary)
```

## Why these final-writer expectations are exact

Login assertion verifies at
`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:_verify_login_passkey_assertion`
(current line 241), then opens its final UoW at 247. The owner subject and owner
generation are preserved by retirement, so `_require_current_owner_credential`
does not itself deny this case. The next genuine challenge consume at 249 sees
the retirement timestamp and raises `webauthn_challenge_consumed` from
`owner_auth_repositories.py:SqlWebAuthnChallengeRepository.consume_by_challenge_hash_in_uow`
(current line 529). No sign-count, session, or proof writes follow.

Registration verifies at
`owner_passkeys.py:verify_passkey_registration` (current line 871), then opens
its final UoW at 901. Its first session check at 902 sees the retired session;
`SqlAdminSessionRepository.require_principal_in_uow` raises
`current_owner_authority_required` (current line 1612). No credential is inserted.
The existing post-retirement registration test instead fails on its earlier
challenge read, which explains the different expected error.

PIN `LocalAuthenticationService.verify` snapshots at `local.py:416`, awaits the
real bounded KDF at 417, then opens its final UoW at 418.
`_verify_snapshot_in_uow` rereads the open challenge at 860–862 before touching
credential-success counters, replacing a verifier, or inserting a grant. It
raises `authentication_challenge_not_open`. The enclosing `verify` explicitly
commits caught `PermissionError` at 428–429; this case must therefore prove a
committed transaction with no row changes, not demand a rollback.

The WebAuthn services' separately committed request-rate admission occurs before
their real crypto call and before the pause. The snapshot taken after retirement
already includes that legitimate admission. Exact snapshot equality after
resumption needs no rate-table exception and proves that no resumed authority,
audit, or other persistent write was added.

## Custody and execution constraints

- Reuse `lockout_case`, its existing factory, and the fixture's observed real
  originals. Do not create a replacement engine, factory, database, raw native
  connection, or installed-home path.
- The deferral happens before calling `real_make`. At the pause there must be no
  final-writer original and no SQL lock, so the real replacement transaction can
  finish. `require_owner_observation` supplies actual native-release evidence.
- PIN's synchronous observer executes on the existing KDF executor thread.
  It may inspect its inputs, assert the real result, and append that result. It
  must not call `asyncio.current_task`, wait on an asyncio event, open a UoW, or
  perform native authentication. Task filtering stays in the factory wrapper.
- Keep the monkeypatch context active through `_settle_worker`, which releases
  the event, settles/cancels the tracked task, observes its exception, proves its
  actual originals were released, and retains unresolved custody on failure.
  Preserve the primary exception as shown; do not suppress cleanup failures.
- Do not call the consumer successfully before retirement merely to obtain a
  positive control: that would consume the input and change the frozen set. The
  successful genuine crypto result inside the actual in-flight call is the
  control. Do not rewrite challenges, revoke rows by hand, fabricate grants, or
  manually advance the recovery epoch.
- Native integration execution, Python edits/imports, and installed/native-auth
  actions remain outside this source-only appendix. ROOT owns implementation and
  any authorized bounded validation. No runtime pass is claimed here.

These cases do not prove the future recovery factor recorder's frozen-epoch and
exact-binding checks, nor do they expand the new presence producer fence to the
native observation that occurs before `issue()`.
