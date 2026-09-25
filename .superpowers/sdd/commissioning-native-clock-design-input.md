# Native Mac clock source evidence — 2026-09-23

Root source-only investigation; no native call, installed clock/settings query,
cached timed state, credentials, network or external documentation access.
This is feasibility input, NOT adopted clock policy or native qualification.

## Available local SDK evidence

Read all of:
`/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk/usr/include/sys/timex.h`
and `usr/include/mach/mach_time.h`; also the SDK's `usr/share/man/man8/timed.8`.
The same timex header is present in SDK15.2/15.4, but no ABI/runtime qualification
was executed against those targets. No Xcode.app SDK exists at the queried path;
the CommandLineTools SDK is the actual source used.

- `sys/timex.h:145-153` defines read-only `ntp_gettime` observation:
  `struct timespec time` (nanoseconds), `long maxerror` and `esterror`
  (MICROseconds), `long tai`, and `int time_state`. Do not confuse the timestamp
  and error-field units or reuse Linux's differently shaped structures.
- `:136-142` defines TIME_OK=0 and TIME_ERROR=5, alongside leap-second states.
- `:192-193` declares ntp_adjtime and ntp_gettime. The SDK libSystem export stub
  at `usr/lib/libSystem.tbd:2361` contains both symbols. This proves compile/link
  interface availability in this SDK, not current installed synchronization.
- `ntp_adjtime` is a clock-disciplining API with writable mode bits. Prefer the
  distinct ntp_gettime reader for a future adapter; no clock setter/control mode
  is needed or authorized for observation.
- The header does not document the exact syscall return convention, historical
  last-successful synchronization age, or whether every timed mode maintains these
  kernel fields. A conservative adapter can reject nonzero return/non-TIME_OK
  observations, but qualifying actual supported-host behavior is still required.
- `mach/mach_time.h:62-66` documents mach_continuous_time as advancing during
  sleep, unlike mach_absolute_time. Use a sleep-aware comparison source when
  designing drift/step detection. Merely comparing Python wall and monotonic
  samples does not prove synchronization with a reference clock.
- `timed.8` describes Apple's system synchronization daemon and cached-state path;
  its cache format is not documented there. Reading an undocumented private plist
  or a setting saying network time is enabled is not synchronization evidence.

## Candidate implementation boundary, not adopted defaults

An isolated read-only native adapter can return a bounded typed observation of
kernel UTC, error bounds, time state, sleep-aware monotonic interval and ABI/source
version. An authority must validate the complete observation, consistency and
freshness, detect backward/excessive forward changes, and coordinate durable
health generation with exact endpoint-bound sequence storage. Missing API, bad
layout/values/state, uncertain source behavior or expired observations deny.
Do not add an external NTP/NTS endpoint or accept a file-declared healthy flag.

The supported ABI, numeric uncertainty/step/freshness limits, return semantics,
health-epoch persistence/restart rules and correlation of timed/kernel fields
must be resolved and tested before adopting this as production authority. SDK
constants are API facts, not TunTun policy thresholds. Certificate durations and
backdating also remain separate unresolved producer design inputs.

## Independently reproduced consumer defect

Current `apps/core/src/tuntun_core/adapters/reachy/time_issuer.py:102-118` samples
authority health BEFORE awaiting durable sequence reservation, then signs using
the stale result. A real issuer/Ed25519 synthetic test changes health or generation
during that await:2ordinary failures/2controls (96882/3a3bff), repeated alongside
existing issuer tests as2fail/6pass/79deselected (60675/42e9d5).

The separately adopted bounded repair revalidates the existing authority after
reservation and rejects generation change. It does not pretend to implement this
native authority, select health thresholds, or complete signed-time commissioning.
Full producer design must still bind trusted UTC observation and admission to the
real qualified native source, not promote this diagnostic's fake ports.
