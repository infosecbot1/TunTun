# Commissioning policy authority audit — 2026-09-23

Source-only bounded audit. No Python, tests/statics, native calls, installed state,
credentials, network, databases, device/VPN access, or Git operations. Only this
report was written. This is evidence/design input, not policy adoption or readiness.

Aliases: `S` = `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md`;
`M` = `docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md`;
`R` = `docs/superpowers/plans/2026-08-27-tuntun-phase1-conversation-reachy-execution.md`;
`L` = `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md`;
`C/` = `apps/core/src/tuntun_core/`; `E/` = `apps/edge/src/tuntun_edge/`.

## Finding and authority

No adopted numeric CA/server/client certificate lifetime, backdating allowance,
or native Mac uncertainty/freshness/forward-step threshold was found in focused
specification, plan, ADR, operations and runtime-source searches. The two requested
inputs accurately flag those missing scalars. Neither input is itself an adopted
policy. Do not turn absence of a number into a blanket requirement for user approval.

`M:28` makes the specification normative and requires a spec update plus ADR when
changing a locked decision; it does not say every missing engineering parameter
requires user approval. `M:15,24` makes execution packets normative while retaining
master acceptance. Delegated authority from the active conversation still matters.

| Subject | Existing authority | Consequence |
| --- | --- | --- |
| Control-key overlap | `M:1088,1092`: at most 24 hours | Adopted 86,400-second ceiling; not a certificate lifetime or required grace period. |
| Recommission/revoke | `R:16173`: atomically revoke old tuple before accepting replacement | No old-identity grace to invent for this producer. |
| Mac leaf | `S:231`, `M:1094`: short-lived/short validity and separately rotatable | Qualitative requirement; no maximum day count. |
| CA/client validity | `S:230`, `M:1094`, `R:15611`: create CA, issue server leaf and sign Reachy CSR | No numeric interval, renewal schedule or backdating value. |
| Every identity change | `R:15613`: CA, leaf, server key, client certificate/TLS key changes require physical local recommissioning | Certificate lifetime sets recurring attended maintenance; unattended renewal changes accepted authority. |
| Mac trusted time | `R:14658`: synchronized, no rollback, no excessive forward step | Required behavior; no scalar or concrete native source establishes it yet. |
| Expiry visibility | `S:655`: immediate owner-visible expiry alerts | Does not define advance notice, polling interval, lifetime or grace. |

## Numbers that do not answer the policy question

- `tests/security/test_reachy_tls.py:531,532,569,570`: synthetic CA/leaves use
  `now−1 minute` to `now+1 day`; this is fixture coverage, not adopted validity.
- `tests/security/test_reachy_endpoint_commissioning.py:565,566`: synthetic client
  uses `now−1 minute` to `now+5 minutes`. Secure-time fake windows use ten minutes
  (`tests/security/test_reachy_secure_time.py:105–108`).
- `scripts/run_release_ceremony.py:997–1017`: 30-day self-signed certificate is
  explicitly for an evidence-pending Core, not the commissioned household chain.
- `E/transport/secure_time.py:37`: two seconds is an Edge boot-operation deadline.
  `:81–83,1172–1192`: 31 days, +1 generation and zero rollback constrain successive
  accepted Edge proofs. They do not qualify Mac synchronization or imply leaf life.
- `R:14491,15620`: five seconds drift over 30 days qualifies the Reachy RTC route;
  it is not Mac synchronization error or health freshness.
- `L:6505`: signed-NTP uncertainty at most two seconds qualifies remote release
  evidence receipts. `docs/superpowers/specs/2026-08-27-tuntun-phase2-home-automation-design.md:217`
  separately caps Mac/Green action-path offset at two seconds. Neither adopts a
  native Mac issuance-health predicate; relative offset is not UTC accuracy.
- `R:14620` has an illustrative two-second rollback allowance; current Edge source
  uses zero. Preserve the stricter current consumer rather than copying that block.

## Engineering work versus material choices

Ordinary implementation within current authority includes shared DTO placement,
exact-generation state/sequence binding, journaled Keychain and owner-only leaf-file
publication, and revalidating time authority after an await. `S:231` already fixes
CA Keychain storage and a FileVault-protected 0600 Mac leaf; no storage-policy vote
is needed. `C/adapters/reachy/time_issuer.py:20–26` is only a health Protocol. Its
call sites, including the in-progress repair, do not constitute a native authority.
The repair's adopted design explicitly excludes new thresholds and validity policy
(`docs/superpowers/specs/2026-09-23-core-time-issuer-health-revalidation-design.md:49–50`).

Read-only observation, strict ABI/unit checks, fresh sampling, rejecting unknown
source state, sleep-aware step detection and durable health-generation persistence
can be designed under ordinary implementation authority. SDK availability is not
qualification: `.superpowers/sdd/commissioning-native-clock-design-input.md:27–37,49–53`
records unknown return semantics, historical synchronization age and timed/kernel
correlation. A user selecting a threshold cannot resolve those source-evidence gaps.

Material choices are the certificate cadence and any expansion of accepted trust:
positive backdating, accepting an uncertainty/step/offline interval that was not
previously defined, unattended renewal, or retaining old identity after revocation.
They affect when a credential or signed time may be accepted and when a household
loses service. Exact uncertainty/freshness limits need an explicit justified design;
they should not be presented as already adopted or copied from another subsystem.
Not every scalar needs its own user question: source qualification can establish
measurement precision and engineering sampling limits, while the product owner
decides material trust/availability allowances. Zero backdating is a possible
conservative proposal, not discovered policy; its availability effect still needs
to be stated. No source supports recommending a particular positive allowance.

## Concrete decision paths and recommendation

Two product paths exist if the current conversation has not already settled this:

1. **Keep physical recommissioning for all certificate changes (source-supported
   recommendation).** Obtain the acceptable attended-maintenance cadence, then
   adopt exact server/client and CA validity intervals plus backdating in the
   producer design. A 30-day leaf implies renewal before day 30; a 90-day leaf
   before day 90. These numbers illustrate the choice, not existing policy or a
   claim that either meets an adopted numeric definition of “short-lived”. The
   shorter of the two leaf windows controls operational renewal; earlier rotation
   reduces that interval. CA lifetime must be selected independently and every
   chain must fit the CA window. Neither expiry nor an alert authorizes renewal.
2. **Introduce authenticated unattended leaf renewal.** This could permit short
   leaves without equally frequent physical ceremonies, but explicitly changes
   `R:15613`; it needs a reviewed spec/ADR decision and an exact renewal authority,
   compromise/revocation and crash-recovery design before implementation. It is
   not implicit in the words “rotation” or “short-lived”.

The source does not justify ranking 7/30/90-day leaves, one/multiple-year CAs, or
specific native clock thresholds. Inventing those values as a recommendation
would exceed this evidence. Do not reopen settled local presence, passkeys, storage,
revocation or overlap decisions just because the production issuer is missing.

Unresolved: intended attended-renewal cadence and resulting exact CA/leaf policy;
whether any positive backdating is desired; a qualified native source and precise
uncertainty/freshness/step/restart predicates. The clock design must distinguish
freshly read kernel state from recent synchronization with a trusted reference.
These remain producer prerequisites; the bounded async repair can stand on its
existing adopted authority without resolving them or claiming full commissioning.
