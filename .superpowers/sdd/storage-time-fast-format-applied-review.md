# Storage-time fast formatter — independent applied review

## Applied-source verdict

**SPEC: ACCEPT. QUALITY: ACCEPT. No source findings.** Runtime acceptance remains pending the saved all-34 terminal artifact and final pin manifest.

Reviewed scope is exactly two files:

- `apps/core/src/tuntun_core/services/storage_time.py` SHA-256 `fe62adafd2ac0d75e2a1eaccd2ad49437573266dbaf45ef000a1b584722ce049`.
- `tests/unit/test_storage_time.py` SHA-256 `4dde4c7b60b500be64b7349b73b28927686a01eac84288535d9bd010a7b6ed98`.

Plan: `storage-time-fast-format-plan.md` SHA-256 `9ec95c08f8a5c51db99594074c6fa4130d2c0458796959c3be6f8bb5e1447382`. Accepted design review: `storage-time-fast-format-design-review.md` SHA-256 `b52fe68f8cf018e23be132ad3cef4dd8921ba8b1983452bc555695f560e15e71`.

## Production exactness

The exact before-image `/private/tmp/tuntun-snapshot-isolation.NUh9or/storage-time-before.py` is SHA-256 `9f3e6f26048358281fd56dcbf646acd9d47f83b3174f0479aaadaf69cf1c19cd`. Ordinary full-file diff shows one bounded replacement only:

- retain the exact type/awareness/`utcoffset()` guard and TypeError;
- bind the same `value.astimezone(UTC)` result once;
- use the original `strftime("%Y-%m-%dT%H:%M:%S.%fZ")` only for `year < 1000`; and
- use `isoformat(timespec="microseconds")[:-6] + "Z"` for four-digit years.

Imports, module structure and the complete `parse_utc_storage` implementation are byte-identical to the before-image. UTC conversion still precedes formatting, so original timezone/fold handling and boundary overflow remain unchanged. The low-year branch preserves platform-specific `%Y` bytes and parser-domain behavior; the four-digit branch emits the same 27-byte ASCII representation without libc formatting overhead. The suffix slice is exact because the converted standard datetime has built-in UTC and therefore an exact `+00:00` suffix.

No cache, parser relaxation, alternate timestamp grammar, authentication/crypto change, fixture-count reduction, timeout change or new dependency appears.

## Compatibility-test quality

The finalized test file retains every reviewed compatibility oracle. Changes after the prior `325bd359…` review are typing-only annotations/casts plus formatter-compatible line wrapping; they do not change data, branches or assertions.

The tests freeze the complete legacy formatter and parser, then verify:

- byte parity and parser outcome for every year 1 through 9999;
- four microsecond values across five offsets and both inert fixed-offset fold flags;
- exact leap-day, zero-microsecond and maximum-datetime golden strings;
- exact guard behavior for non-datetime values, a datetime subclass, naive datetime and `utcoffset() is None`;
- exact exception type/arguments for invalid offset and UTC boundary overflow;
- exact sentinel exception identity from a raising source timezone;
- genuine ambiguous `America/New_York` folds mapping to two pinned, distinct UTC strings;
- padded and unpadded platform-sensitive low-year parser inputs;
- exact-string parser rejection for `None`, bytes and a `str` subclass; and
- twelve malformed canonical-grammar cases.

The suite contains no timing assertion, monkeypatch, locale/global-TZ mutation, native fixture or production-only test hook. `typing.cast` affects static typing only and does not coerce runtime inputs.

## Isolation

The snapshot source remains SHA-256 `4321e8255f9972d683a14a68c31e8ac7d816cbd75de068f9fbb459f916524a6b`; the formatter application did not alter it. No third source file is part of this applied change.

Review actions were limited to ordinary source/plan reads, SHA-256 reads, exact before-image diff and this Markdown creation. No Python/import, static command, collection, runtime/native execution, Git operation or production-source edit was performed.

## Saved static and compatibility evidence

The saved static artifact `storage-time-fast-format-static.json` (SHA-256 `00b6d880448bd00043526cc357cb85564c9df9e412101dc5136c99044861fadf`) records:

- preservation chunk `cc4e5f`, exit 0: exact guard, signature, parser and imports preserved, with only the reviewed hybrid formatter changed;
- Ruff/format chunk `6e630e`, exit 0: all checks passed, both files already formatted, and exact production/test/snapshot hashes `fe62adaf…`, `4dde4c7b…`, `4321e825…`; and
- probe chunk `16f1b8`, exit 0: legacy/ISO equality on this host for years 1, 9, 99, 999, 1000, 2026 and 9999, plus the reported format-only timing comparison.

The pre-production compatibility artifact `storage-time-fast-format-baseline101.json` (SHA-256 `cff33bb7e60975a762eb30346795694df2f63688b305d4f6100baaba54f2b7d6`) terminal chunk `2935d9`, session `80267`, exited 0: **101 passed, 1 warning in 13.25s**. This establishes that the frozen compatibility tests accept the exact legacy implementation before the production change.

The post-production unit artifact `storage-time-fast-format-unit738.json` (SHA-256 `a5319cb01bd37dcdd3fbe5de4eccdebb94e95123eabaf2e30cf5daf182deeedc`) terminal chunk `b8f0fb`, session `30145`, exited 0: **738 passed, 1 warning in 10.83s** across the storage-time tests, overview timestamps, approval evidence/history/closures, and both approval-history API modules. The sole warning is the known LangChain deprecation warning.

## Complete native snapshot gate

**Native 34-case runtime: ACCEPT.** Saved artifact `storage-time-fast-format-native34.json` (SHA-256 `43eb599b05ba9f680f07d6710e687f16107fcf3ef1063e8d4a3f459726860727`) contains 24 unique named selectors: all 21 snapshot definitions, which expand to 31 cases, plus the direct-memory composition control and two existing composition regressions.

Terminal chunk `dc1321`, session `3398`, exited 0: **34 passed, 2 warnings in 45.38s**. The warnings are the known LangChain deprecation and `tests.owner_lockout_support` rewrite warnings. Crucially, this selection includes the unchanged cumulative-support and duplicate-enrollment capacity definitions: all three cases that previously hit `owner_lockout_canonical_wait_timeout` now complete under the unchanged per-case ten-second canonical deadline. Counts, SQL oracles, authentication, fixture data and worker policy were not reduced or relaxed.

This artifact is the full intended 34-case snapshot/composition native gate, unlike the earlier selected31 evidence that explicitly excluded those three cases. A broader producer/snapshot/reference selection and final manifest remain pending and will be audited separately; the green native34 result does not pre-claim them.

This evidence audit read only saved JSON and source hashes. It did not rerun compatibility, unit, static or native commands.

## Broader regression and final reference audit

**Broader scoped runtime: ACCEPT.** Saved artifact `storage-time-fast-format-regression84.json` (SHA-256 `bed3870425d291451677b960c6c8b5376e244c10d0690089f4aedb28952e4990`) runs the complete producer module, complete snapshot module, direct-memory composition control and services-only composition regression. Its declared expansion is 51 producer cases + 31 snapshot cases + 1 direct case + 1 services case = 84.

Terminal chunk `4eb81b`, session `10522`, exited 0: **84 passed, 2 warnings in 64.13s**. The warnings are the same known LangChain deprecation and owner-lockout-support rewrite warnings. This gate includes native34 as overlapping coverage rather than an additive case count; no combined “118 cases” claim is made.

The expanded reference artifact `storage-time-fast-format-final98.json` (SHA-256 `816c20d866ef36bd6aa7e13512087e71716ee4c3dd6a1d3bf53645118b3f0371`) contains 98 paths: 88 prior verified pins, nine existing pure-reference pins and the new test recorded as absent before. Independent JavaScript hashing of every current path matched every recorded post-state exactly.

Recomputing before/after differences produced exactly two deltas:

- `apps/core/src/tuntun_core/services/storage_time.py`: `9f3e6f26…` → `fe62adaf…`;
- `tests/unit/test_storage_time.py`: absent → `4dde4c7b…`.

All other 96 paths are unchanged. In particular, `tests/integration/storage/test_owner_approval_snapshots.py` is `4321e825…` in both before and after maps.

## Final scoped verdict

**Applied formatter, compatibility tests, static checks, complete native34 gate, broader regression84 gate and expanded reference pins: ACCEPT. No findings.** The formerly timed-out three capacity cases pass without reducing counts, changing SQL/authentication or increasing the ten-second canonical deadline.

This remains a scoped formatter/snapshot/producer/unit acceptance, not a full repository, installed-runtime, HTTP/home-data, provider-network or hardware claim. Final evidence review used only saved artifact/source reads, SHA-256 reads and JavaScript hashing; no command was rerun.
