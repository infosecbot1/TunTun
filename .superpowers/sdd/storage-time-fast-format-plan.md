# Storage timestamp formatting performance implementation plan

Goal: remove measured formatter overhead without changing signed/stored timestamp bytes, accepted input/error behavior, parser, authority, transaction or timeout rules.

Architecture: change only the final formatting implementation in apps/core/src/tuntun_core/services/storage_time.py, retaining exact-datetime/aware guard and astimezone(UTC). Use ISO microseconds formatting plus exact UTC suffix conversion for ordinary four-digit years; preserve any platform-specific early-year strftime semantics if review requires a fallback. No cache, crypto bypass, timestamp grammar expansion or parser change. Existing Python3.12 and standard library; no dependency changes.

ROOT acts under user's permission for small internal design changes. Larger runtime/custody changes still require approval. Existing linked worktree and dirty state preserved; no Git writes. ROOT alone source/Python/static/native; source-only agents independently review.

Alternatives: raising timeout changes execution policy and masks cost (not chosen); phase splitting leaves full-read feasibility unknown (not chosen); formatter optimization targets measured cost with unchanged observable bytes (chosen subject to parity review).

Evidence: genuine cumulativeFalse RED eb68ca/profile session13169: selection8.247s with profiler, utc_storage16400calls6.567s and strftime6.539s. Profile only code metadata, no payload/keys. Probe16f1b8 shows years1/9/99/999/1000/2026/9999 byte-identical on this host and10000formats legacy3.8696s vs candidate0.01007s; not an end-to-end benchmark. Snapshot restoredexact4321e825 afterdiagnostic.

- [x] Existing three capacity tests fail under unchanged10s; root cause isolated with real profile.
- [x] Source map read and alternatives evaluated; no visual or clarification needed.
- [x] Independent small-design review of byte/error/platform equivalence; low-year fallback retained.
- [x] Add pure tests first: legacy byte parity across all9999 years and microsecond/timezone/calendar/fold boundaries; naive/nonexact/invalidtz rejection; unchanged parser canonical/malformed behavior; overflow equivalence.
- [x] Run new compatibility tests on unchanged production (101 passed), then minimal reviewed formatter change.
- [x] Run all seven explicit pure modules:738 passed. No implicit native fixtures.
- [x] Run entire34case snapshot/composition regression including all three original failed capacity cases:34 passed; expanded producer/snapshot/reference84 passed.
- [x] Independent source/execution review cbbe0eaf ACCEPT; fresh98 reference pins (two intended deltas,96 unchanged) and four checkpoints updated. No fullproject/homecompletion claim.

TDD red is the existing preserved real capacity timeout, observed before implementation. Added pure tests are compatibility oracles; they intentionally pass before the performance change. No flaky new wallclock assertion or test-only production method.

Source beforepin storage_time9f3e6f26048358281fd56dcbf646acd9d47f83b3174f0479aaadaf69cf1c19cd; snapshot4321e825. Test additions must not mutate sharedkeys/clock/locale/globalTZ/native state. Native runs keep180s supervisor/512MiB floor, unique private tmp, no bytecode/cache and no overlapping groups. User's VPN/installeddata/credentials/robot/OSlisteners untouched.
