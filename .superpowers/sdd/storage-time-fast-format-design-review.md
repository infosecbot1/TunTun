# Storage-time fast formatter — independent design/spec review

## Verdict

**CHANGES REQUIRED for the unconditional `isoformat()` replacement.** It is equivalent for ordinary four-digit years after successful UTC conversion, but it is not byte/error equivalent to the current implementation over the full accepted `datetime` domain and supported-platform behavior.

The optimization target is well supported by the supplied profile: `utc_storage` accounts for 16,400 calls / 6.567 seconds, with `datetime.strftime` accounting for 6.539 seconds of an 8.247-second selection, while canonicalization and HMAC work are much smaller. This review does not propose weakening authentication, reducing fixture counts, changing deadlines, or caching any authorization/time result.

Reviewed source pins:

- `apps/core/src/tuntun_core/services/storage_time.py`: `9f3e6f26048358281fd56dcbf646acd9d47f83b3174f0479aaadaf69cf1c19cd`.
- Existing low-year contract test `tests/unit/actions/test_approval_closures.py`: `3eeff183da462c5eee8b795b187a7e85a2548a8b78388eea44af6361833412c2`.
- Existing canonical timestamp tests `tests/unit/test_owner_overview_timestamps.py`: `e1721ed4321e932c6e8cbb97dfc4587f9ef212d2fff7015e59db31bf749b0df1`.

## Equivalence analysis

The current guard is stronger than a type annotation: `type(value) is datetime` rejects subclasses before any formatting. Keeping that expression unchanged preserves non-datetime/subclass rejection, naive rejection, `utcoffset() is None` rejection, short-circuit order, exact TypeError text, and any exception raised by a custom `tzinfo.utcoffset()` implementation.

Keeping `value.astimezone(UTC)` unchanged also preserves the semantically important work:

- positive, negative and sub-minute offsets normalize to the same UTC instant;
- `fold=0` / `fold=1` ambiguity is resolved by the same timezone implementation before formatting;
- custom source-`tzinfo.utcoffset` behavior and exceptions, plus the built-in UTC target conversion, occur at the same conversion boundary; and
- minimum/maximum datetime offset underflow or overflow occurs before either formatter and therefore retains its exception behavior.

After that conversion the value is an exact standard `datetime` with built-in `UTC`. For years 1000 through 9999, these expressions produce the same intended ASCII fields:

- `strftime("%Y-%m-%dT%H:%M:%S.%fZ")`; and
- `isoformat(timespec="microseconds")[:-6] + "Z"`.

`isoformat(timespec="microseconds")` always includes six fractional digits. Because the receiver has already been converted to built-in UTC, its suffix is exactly `+00:00`; removing the final six characters and appending `Z` is structurally safe. Locale, original offset, and original fold no longer affect those fields.

### Blocking low-year difference

`datetime.isoformat()` always zero-pads years 1 through 999 to four digits. `%Y` is delegated to platform `strftime` behavior and is not guaranteed to do so consistently across supported operating systems/libc implementations. The repository already acknowledges this in `test_year_1_follows_canonical_storage_time_domain_before_evidence_read`, which branches on whether `len(utc_storage(datetime(1, ...))) == 27`.

That difference affects more than presentation. `parse_utc_storage` parses with `%Y`, then requires `utc_storage(parsed) == value`. An unconditional `isoformat()` change can therefore turn a low-year value from rejected to accepted, change emitted byte length, and change downstream evidence-validation behavior. That is a contract change, even if fixed-width output is arguably cleaner.

The same caveat applies to a fixed-field f-string such as `f"{converted.year:04d}-..."`: it is explicit and locale-independent, but it also always pads low years. It is therefore **not more faithful** to current behavior. It additionally performs several Python-level field formatting operations and should not be preferred over the C-level `isoformat` fast path without measurement.

Locale is not an ordinary-field concern after UTC conversion—this format uses numeric directives and literal separators—but strict equivalence to libc formatting cannot be claimed universally across every platform/locale combination. The known, repository-observable incompatibility is `%Y` below 1000. If the compatibility requirement truly covers arbitrary libc behavior rather than the supported runtime matrix, the only defensible verdict is to retain `strftime` entirely.

## Recommended bounded design

Use `isoformat` only for the four-digit-year hot path and retain the old formatter for the platform-sensitive low-year domain:

```python
converted = value.astimezone(UTC)
if converted.year < 1000:
    return converted.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
return converted.isoformat(timespec="microseconds")[:-6] + "Z"
```

The existing exact type/awareness guard must remain byte-for-byte unchanged, and `parse_utc_storage` must remain unchanged. This design preserves the current platform's low-year bytes and parser acceptance while moving normal production timestamps—including the profiled workload—to `isoformat`. It also keeps UTC conversion, custom-timezone behavior, fold handling and boundary overflow exactly where they are now.

Do not replace `[:-6]` with a broad `.replace("+00:00", "Z")`; conversion to built-in UTC already establishes the exact suffix, and suffix slicing cannot alter an earlier matching substring. Do not introduce memoization, a second timestamp representation, parser relaxation, authentication caching, count reduction or timeout changes.

## Required compatibility tests before application

Add a focused storage-time test module with a frozen reference implementation of the current guard, UTC conversion and `strftime` call. Compare the candidate against that reference rather than merely comparing candidate output with itself.

1. **Four-digit exact bytes:** years 1000 and 9999; leap day; midnight and 23:59:59; microseconds 0, 1 and 999999. Assert exact 27-byte ASCII strings and exact reference equality.
2. **Low-year compatibility:** years 1, 9, 99 and 999. Assert candidate output equals the frozen reference on the executing platform, including length. Round-trip each reference output through unchanged `parse_utc_storage` and assert the candidate preserves the same accept/reject result and exception type/message.
3. **Offset/date rollover:** fixed positive and negative offsets that cross a UTC day/year boundary, including a non-whole-hour offset. Compare exact bytes to the reference.
4. **Fold behavior:** two exact `datetime` values for the two folds of one real ambiguous `zoneinfo.ZoneInfo` wall time. Assert each candidate result equals its reference and that the two UTC instants remain distinct.
5. **Boundary errors:** minimum datetime with an offset that underflows UTC and maximum datetime with an offset that overflows UTC. Compare exception type and text with the reference; do not catch and normalize the error in production.
6. **Guard/error identity:** non-datetime values, a `datetime` subclass, naive exact datetime, and an exact datetime whose custom `tzinfo.utcoffset()` returns `None`. Assert the unchanged TypeError text. Add a custom tzinfo that raises from `utcoffset()` and assert its original exception propagates unchanged.
7. **Parser invariants:** retain all existing canonical/noncanonical parser cases and add explicit padded and unpadded low-year candidates. Expected acceptance must be derived from the frozen current reference on that supported platform, not assumed to be universally padded.
8. **Supported-platform check:** run the focused compatibility test on every supported OS/Python combination. If production supports configured non-C locales, compare reference and candidate in isolated subprocesses for those locales; do not mutate process-global locale inside parallel tests.

After correctness passes, repeat the same representative compatibility selection/profile used for the supplied baseline. Treat performance as measured evidence, not a unit-test wall-clock threshold. The intended success criterion is a material reduction in `utc_storage`/formatter cumulative time with identical selector results; no other optimization should be bundled into this change.

## Scope

This verdict concerns only the formatter substitution in `utc_storage`. It does not recommend changes to canonicalization, HMAC work, storage parsing, authentication, SQL selection, fixture sizes, worker deadlines, or any other profile entry.

Review actions were limited to ordinary source reads, SHA-256 reads and Markdown creation. No Python/import, static command, collection, runtime/native execution, Git operation or source edit was performed.

## Review of the added compatibility tests

Reviewed `tests/unit/test_storage_time.py` SHA-256 `586b9de15938d2dfc2ce8a8999a4124e49ddd7de397b0d59d41fa190ce0c0a6a` while production `storage_time.py` remained at `9f3e6f26…`.

The all-years reference comparison is strong and directly supports the hybrid boundary: it freezes legacy output for every supported year 1 through 9999, rather than assuming only year 1 is special. The four microsecond values, five offsets, three golden outputs, exact-type/naive cases, invalid-offset case, both UTC-conversion overflows and twelve malformed parser strings cover the ordinary byte path well. The supplied Darwin probe—legacy and ISO identical for years 1/9/99/999/1000/2026/9999, with a large formatter-time reduction—does not eliminate the fallback need; the branch exists to preserve other supported C-library behavior and costs only the rare low-year domain.

**Hybrid minimality verdict: ACCEPT.** `converted.year < 1000` is the smallest field-domain fallback that addresses the known `%Y` padding variance while keeping every normal four-digit production year on the measured fast path. Retaining `strftime` for all years would discard the demonstrated opportunity; using a fixed-field f-string or unconditional ISO would discard legacy low-year behavior.

The test source still needs three corrections before it is a complete byte/**error** compatibility gate:

1. The current `fold` matrix uses fixed-offset `datetime.timezone` objects. Their `fold` flag does not select an ambiguous wall-time offset, so the 40 cases do not test fold semantics. Add one real `ZoneInfo` fall-back wall time with `fold=0` and `fold=1`; compare each to the legacy formatter and assert the resulting UTC strings differ.
2. Low-year parser behavior is inferred from `len(expected) == 27`. Freeze the old parser algorithm in a `_legacy_parse` helper and compare return value or exact exception type/arguments for padded and unpadded years. This avoids encoding an assumption about how another platform's `strptime("%Y")` treats an unpadded year—the exact behavior the compatibility test is meant to preserve.
3. Exact error equivalence should compare `(type(exception), exception.args)` between a frozen full legacy `utc_storage` helper and the candidate for invalid offsets, UTC underflow/overflow, and a custom tzinfo that raises its own sentinel exception. The present regex/type assertions establish rejection but not exact error identity. Also add direct `parse_utc_storage` non-string cases (`None`, bytes, and a `str` subclass) asserting the unchanged exact TypeError text `stored timestamp must be an exact UTC string`.

The frozen storage reference used for error comparison should include the current exact guard, not only `_legacy_format`, so short-circuit behavior for non-datetime values, subclasses, naive values and `utcoffset() is None` remains observable. These are focused compatibility additions, not a request for another optimization or broader test expansion.

## Final compatibility-source re-review

Re-reviewed updated `tests/unit/test_storage_time.py` SHA-256 `325bd359b3b5484cd284c8d5f45d45385f7a8f11832b33417f58b55bb188ef6d` while production `storage_time.py` remained unchanged at `9f3e6f26…`.

**SPEC: ACCEPT. QUALITY: ACCEPT for the proposed hybrid implementation and compatibility-test semantics.** All three prior test findings are resolved:

- `_legacy_format` now freezes the complete exact guard, UTC conversion and old formatter. `_legacy_parse` freezes the complete exact-string guard, parser, UTC attachment and legacy-format round-trip check.
- Every year 1 through 9999 compares candidate bytes with the frozen formatter and compares parser return or exact exception type/arguments with the frozen parser. Separate padded/unpadded cases cover years 1, 9, 99 and 999 without assuming platform behavior.
- A genuine `America/New_York` ambiguous wall time exercises `fold=0` and `fold=1`, pins the two distinct UTC values, and compares both through `utc_storage`.
- Guard, invalid-offset and overflow cases compare exception type and arguments with the frozen implementation. A custom source tzinfo verifies the exact sentinel exception object propagates. Direct parser tests cover `None`, bytes and a `str` subclass with the exact TypeError text.

The fixed-offset fold matrix remains useful for the cross-product of offsets and microseconds; the added `ZoneInfo` test now supplies the previously missing fold semantics. The invalid grammar, golden output, extreme-offset rollover and complete-year tests remain appropriately bounded to storage formatting/parsing.

The proposed production change remains exactly the accepted hybrid:

```python
converted = value.astimezone(UTC)
if converted.year < 1000:
    return converted.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
return converted.isoformat(timespec="microseconds")[:-6] + "Z"
```

The preexisting guard and `parse_utc_storage` must remain unchanged. No f-string alternative, cache, parser relaxation, authentication change, count reduction or timeout change is approved. The known 101-character test line requires only a mechanical formatter-compatible wrap; it is not a semantic defect. Production application plus rerunning the focused compatibility tests and the representative profiled selection remain execution gates—this source review does not claim them.
