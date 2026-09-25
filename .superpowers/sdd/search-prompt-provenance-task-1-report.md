# Search prompt provenance task 1 report

Status: **DONE**

This is only the independent search-control provenance prerequisite. It does not
claim full Phase 1, add privacy receipts, authenticate saved records, or change
identity, lifecycle, conversation-prompt, file-resource, provider, container, or
workflow policy.

## Delivered scope

- Added a pure shared search reasoning control module used by both the real
  second-pass adapter and the public static manifest.
- Preserved `build_openai_search_reasoning_wire_request(request)` and its exact
  two-tuple output. The synthetic body remains byte-for-byte identical.
- Added separately validated `search_reasoning_prompt_sha256` bundle provenance.
  Existing `prompt_bundle_sha256`, `bundle_sha256`, model/resource commitments,
  and packaged resource mappings keep their prior meanings and values.
- Added public-control sensitivity, private-input exclusion, mutation isolation,
  malformed/stale bundle digest, packaged-resource, and digest-separation tests.
- No Git writes, installs, network, credentials, native capture, listener, external
  service, installed cache path, held-draft collection, skip/xfail, or assertion
  weakening occurred.

Full before-relative five-file patch, including both new files:
`.superpowers/sdd/search-prompt-provenance-task-1.diff`.

Before-images and exact synthetic-wire evidence:
`.superpowers/sdd/search-prompt-provenance-before-task1-20260923/`.

## Before evidence

Existing-file SHA-256 values:

- `search.py`: `9a02c138c70ecf1f3dd7680a3df5c02e4c88e49c689f3b3f5ba7ea5cddc73925`
- `live_cloud_bundle.py`: `1fa4b98676b9cacb1a87d3570aad0dc6aa30da4b4b6b39ec2489955704b3c0dd`
- `test_live_cloud_resource_bundle.py`: `657fff4baf7adafa38a32cbd5a5166a119df872c2ddcedd77d9f53e819301ab3`

Synthetic/request and existing bundle values:

- Wire length: `1371`
- Wire SHA-256: `d58c98fea2a926e51ea229a83fa08a173a5aae6fb8f9032416c56c076257e451`
- File-resource bundle SHA-256: `5ac2c131a9f607ad61f70cf189124b5021486fdc34e42b95420d184436731d0d`
- Conversation prompt bundle SHA-256: `762901c04519ca84f92e08e5bb51dbec02aa1d073618b4b2f8cba18e51bb3829`
- Model manifest SHA-256: `3dfca72a144c5df6ee4d083b595e8e878fc73aa0da8963053caf0acb710ced5b`

The wire body itself is preserved as validated base64 in
`synthetic-wire-body.b64`; decoding it produces exactly 1,371 bytes and the wire
hash above.

## RED/GREEN evidence

Exact RED command:

```text
.venv/bin/pytest -q tests/unit/poc/test_live_cloud_resource_bundle.py::test_bundle_has_separate_search_reasoning_prompt_provenance --tb=short
```

Expected RED result: `1 failed, 1 warning in 0.55s`. The failure was the intended
missing-field assertion:

```text
assert hasattr(bundle, "search_reasoning_prompt_sha256")
E AssertionError: assert False
```

It was not an import error. The warning was the inherited LangChain warning
recorded below.

Initial focused GREEN command selected the new bundle regression and existing
exact-wire schema regression. Result: `2 passed, 1 warning in 0.35s`.

The direct before-byte assertion then reported:

```text
exact_before_wire_match=True length=1371 sha256=d58c98fea2a926e51ea229a83fa08a173a5aae6fb8f9032416c56c076257e451
```

The expanded new provenance/resource suite reported `24 passed, 1 warning in
1.16s`.

## Final fresh verification

Required four-module command:

```text
.venv/bin/pytest -q tests/security/search/test_reasoning_prompt_provenance.py tests/security/search/test_answer_schema_absence.py tests/unit/poc/test_live_cloud_resource_bundle.py tests/unit/providers/test_reasoning_wire.py --tb=short
............................................................             [100%]
60 passed, 1 warning in 1.27s
```

Preserved synthetic execution regression requested by root:

```text
.venv/bin/pytest -q tests/integration/search/test_search_reasoning_execution.py --tb=short
..............                                                           [100%]
14 passed, 1 warning in 0.36s
```

Required Ruff check:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/reasoning_controls.py apps/core/src/tuntun_core/adapters/openai/search.py apps/core/src/tuntun_core/resources/live_cloud_bundle.py tests/security/search/test_reasoning_prompt_provenance.py tests/unit/poc/test_live_cloud_resource_bundle.py
All checks passed!
```

Required Ruff format check:

```text
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/reasoning_controls.py apps/core/src/tuntun_core/adapters/openai/search.py apps/core/src/tuntun_core/resources/live_cloud_bundle.py tests/security/search/test_reasoning_prompt_provenance.py tests/unit/poc/test_live_cloud_resource_bundle.py
5 files already formatted
```

Required mypy command:

```text
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/reasoning_controls.py apps/core/src/tuntun_core/adapters/openai/search.py apps/core/src/tuntun_core/resources/live_cloud_bundle.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 3 source files
```

All processes are terminal; there are no live runtime handles.

## Preserved failures and warnings

- The intentional RED failure is recorded above.
- An intermediate Ruff check found one unused `Callable` test import; it was
  removed with `apply_patch` and the exact check was rerun successfully.
- An intermediate Ruff format check requested formatting in the new security
  test and one assertion wrap in the already-owned resource test. Both were
  applied with `apply_patch`; the latter is formatting-only.
- An intermediate mypy run found tuple literal inference in
  `reasoning_controls.py` (`tuple[SanitizedProviderMessage]` versus a later
  two-item tuple). The local variable now has the correct variadic tuple
  annotation, and the exact mypy command was rerun successfully.
- Every pytest run emitted the inherited warning:
  `LangChainPendingDeprecationWarning: The default value of allowed_objects will
  change in a future version` from
  `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`.
  It was not suppressed.
- Final mypy emitted the existing unused `LocalAuthentication` configuration
  section note shown above.

## Final evidence and hashes

- Search-control manifest length: `1072`
- Search-control manifest SHA-256: `16f4632458a433e366a77073b161ada70740a7e89600b3dcb9d2d4ef42e0dfbe`
- Final synthetic wire still matches before: `True`
- Final wire length/SHA-256: `1371` /
  `d58c98fea2a926e51ea229a83fa08a173a5aae6fb8f9032416c56c076257e451`
- Final file-resource bundle SHA-256 (unchanged):
  `5ac2c131a9f607ad61f70cf189124b5021486fdc34e42b95420d184436731d0d`
- Final conversation prompt SHA-256 (unchanged):
  `762901c04519ca84f92e08e5bb51dbec02aa1d073618b4b2f8cba18e51bb3829`
- Final model manifest SHA-256 (unchanged):
  `3dfca72a144c5df6ee4d083b595e8e878fc73aa0da8963053caf0acb710ced5b`

Final owned source/test SHA-256 values:

- `apps/core/src/tuntun_core/services/search/reasoning_controls.py`:
  `903c9904208a317942b4f373bc8ca38e13903419d96dd50603673eaf0a9e91ee`
- `apps/core/src/tuntun_core/adapters/openai/search.py`:
  `fd03607857f040e37746387de069fbac1a20e75e774fc0e0d2aed074ada3c2da`
- `apps/core/src/tuntun_core/resources/live_cloud_bundle.py`:
  `faeb8632789737480bffa562bdf2a16bc5317e5e9579be63a6fce29404997375`
- `tests/security/search/test_reasoning_prompt_provenance.py`:
  `6b391a095ebee10c16cc6cd50ce2b7ba808028c675bd0f382611698a689070c4`
- `tests/unit/poc/test_live_cloud_resource_bundle.py`:
  `a6ef1fc7c20c284edcb43aed1f524b8bb6c269d5f734875500635e976c85ac8f`

## Self-review

- Actual consumer check: the existing adapter retains exact type validation and
  canonical private `provider_input` construction, then delegates to the shared
  builder. The manifest uses the same builder with no user message.
- Byte check: actual synthetic body equals the captured before bytes and hash.
- Privacy check: manifest construction receives no provider input; tests exclude
  both original and changed question, citation ID/text, session, and turn values.
- Control check: system text, output limit, schema, reasoning effort, and service
  tier variations change the real wire and public manifest/digest as specified.
- Mutation check: modifying returned payloads or parsed manifest copies cannot
  poison later controls or actual requests.
- Bundle check: repository and synthetic packaged loading expose the current
  separate digest; `None`, stale 64-zero, and malformed replacements reject.
- Digest-semantics check: a real control-text patch changes only the new search
  digest; conversation/file/model hashes and commitments remain equal.
- Scope check: only the five assigned production/test files and the new
  before/diff/report evidence artifacts were written. Full privacy receipt and
  remaining Phase 1 obligations are explicitly unchanged.
