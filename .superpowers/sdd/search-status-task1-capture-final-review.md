# Search Status Task 1A — final source-only review

Date: 2026-09-22

Review basis: base HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`, the
Task 1A capture brief, canonical compatibility design and independent review,
the three capture/codec/test sources, the frozen oracle, capture report, root
capture record, and full review diff. This review did not run Python, tests,
SQL, Node, capture, or other runtime code. It did not modify or regenerate the
frozen oracle.

## Verdicts

- Specification compliance: **changes required**. C=0, I=1, M=0.
- Code quality: **changes required**. C=0, I=0, M=1.
- Combined findings: C=0, I=1, M=1.

The immutable old-byte, real crypto/provenance reopen, real proposal reload and
restage, prepared redisplay, durable receipt replay, real grant/approval/receipt
authentication, null-claim lookup, stray-claim denial, persistent-write
invariance, and rollback-visible provider-dispatch paths are otherwise present
in source. The findings below do not authorize changing, regenerating, or
resealing the frozen oracle.

## I1 — synthetic authority/source fakes do not enforce the exact fixture context

The design requires source and authority fakes to enforce the supplied exact
synthetic context/preimage instead of accepting every internally consistent
mismatch. The implemented owner-authority fake does not meet that boundary:
`tests/fixtures/search_canonical_compatibility.py:573-585` stores `_state` but
never reads it, checks only that the supplied principal is within its timestamp
window, and then returns any such `OwnerRequestContext` unchanged. It does not
pin the fixed household, subject, admin session, owner/profile/session epochs,
access mode, or active authority represented by the fixture.

The source-evidence fake has the same gap at
`tests/fixtures/search_canonical_compatibility.py:588-606`. Its allowlist key is
only `(source_receipt_id, session_id, turn_id)`. Its household, subject, and
actor checks compare the attestation with the caller-supplied `ProposalContext`,
so a consistently altered household/subject context passes this fake boundary.

Other composition checks and the frozen digest constrain the captured happy
path, so this is not a finding that the frozen ciphertext or provenance was
altered. It is an Important proof-boundary omission: the source does not support
the report's bounded current-authority/source claim, and no negative test proves
that those fakes reject an altered exact fixture context.

Required correction: pin the fixed household, subject, admin session and
relevant authority epochs/active state in `_OwnerAuthority`; include the exact
household/subject/actor context in the source-evidence allowlist or compare it
explicitly; and add a focused mismatch-denial test. The existing frozen oracle
can remain byte-for-byte unchanged.

## M1 — enum encoding is allowlisted by name rather than exact type

`tests/fixtures/search_canonical_compatibility_codec.py:275-278` accepts an
`Enum` whenever its class name is a key in `_ENUM_TYPES`. This differs from the
exact identity checks used for models and dataclasses at lines 280-295. An
unrelated enum class named `AssuranceLevel` or `PolicyEffect` with a matching
member name can therefore be encoded and then decoded as the registered
production enum, changing the value's type and violating the codec's declared
closed/lossless behavior.

Required correction: resolve the name once and require
`_ENUM_TYPES.get(name) is type(value)` before encoding. Add a codec test that a
same-named foreign enum is rejected. No `$enum` tag occurs in the current frozen
oracle, so this correction does not require changing that artifact.

## Evidence identity checks

The following source-only identity checks matched their frozen records:

- Base HEAD: `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- Pre-extension `packages/contracts/src/tuntun_contracts/actions.py` SHA-256:
  `192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f`.
- Frozen oracle: 95,192 bytes including final newline; SHA-256
  `750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e`.
- Capture report SHA-256:
  `0ae53a0c7188bac651fc7f09e26304ef6d355a448896e3468fd310709c61abe9`.
- Root capture record SHA-256:
  `6392adfdbf36b996955eca55a223cdd3fa68cd9ebf31d25cdc0bbcbeb51675bf`.
- Full review diff SHA-256:
  `1df668463bca6f5294eb8afbbe58ac7ce1dbee1abb113ee9ba4beb4393a7d703`.
- Final helper SHA-256:
  `d97fb2e86d1b04273447ad085d58982438ba3531b9a2b8f01a295346f3488077`.
- Final codec SHA-256:
  `4ebf1290fab30f234fc1bc75089a6af3bfb077eba705589ba7bcf5fa2240646d`.
- Final integration suite SHA-256:
  `8d490fbb9f73c0958e4ede39a0c4c8e66f2aa538b430c93de9cbbb89df28cca9`.

The review diff lists exactly the helper, codec, oracle, integration suite, and
capture report as new files. Its recorded Git blob prefixes match the inspected
artifacts: `7394dbb`, `caf992f`, `0eaf219`, `5ae530e`, and `bfcdbb` respectively.

## Limits

This is a static review of the Task 1A capture package. Reported test/capture
results were inspected as evidence but not rerun by this reviewer. This review
does not accept the future compatibility serializer, grant Task 1B production
edit authority, establish an installed historical search mapper, or establish
complete Search Status/Phase 1 delivery. Existing dirty worktree changes outside
the named Task 1A artifacts were not reviewed.
