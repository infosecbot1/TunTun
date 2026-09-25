# Search Status Task 1A — bounded final rereview

Date: 2026-09-22

This is a source-only rereview of the adjudicated I1/M1 corrections from
`.superpowers/sdd/search-status-task1-capture-final-review.md`, whose preserved
SHA-256 is
`78aa6bbfe68a5fe952e52463a81faeac644a5e61615e123aa2bd848e3e3d7951`.
The rereview inspected only the amended helper, codec, integration suite,
capture report and full review diff. It did not run Python, tests, SQL, Node,
capture, or other runtime code and did not modify or regenerate the frozen
oracle.

## Verdicts

- Specification compliance for the adjudicated corrections: **pass**. C=0,
  I=0, M=0.
- Code quality for the adjudicated corrections: **pass**. C=0, I=0, M=0.
- No new Critical or Important issue was found within this bounded rereview.

## Prior I1 — resolved

`tests/fixtures/search_canonical_compatibility.py:575-595` now requires the
entire supplied `OwnerRequestContext` to equal the fixed fixture context, checks
separate current owner active state and owner generation, and checks both idle
and absolute time bounds. Household, subject, admin session,
owner/profile/session versions and access mode are therefore pinned rather than
trusted from caller self-consistency.

`tests/fixtures/search_canonical_compatibility.py:598-636` now expands each
source allowlist entry to the complete receipt, household, subject, actor,
session, turn and origin identity and separately requires every attestation
context field to equal the supplied proposal context.

Focused source assertions at
`tests/fixtures/search_canonical_compatibility.py:899-970`, selected by
`tests/integration/actions/test_search_canonical_compatibility.py:180-183`, deny
all altered fixed principal dimensions, inactive/changed owner authority, and a
consistently altered source attestation plus caller context. Owner authority
state (`owner_active`/`owner_generation`) remains separate from subject
authority state (`profile_active`/`authority_generation`) at helper lines
456-471. Consequently, the revoked-subject test still reaches the real
`LocalAuthenticationService` subject-authority denial rather than being masked
by the synthetic owner-authority fake.

The amended report's boundary description at
`.superpowers/sdd/search-status-task1-capture-report.md:83-103` accurately
matches this source.

## Prior M1 — resolved

`tests/fixtures/search_canonical_compatibility_codec.py:275-278` now requires
`_ENUM_TYPES.get(type(value).__name__) is type(value)`. A same-named unrelated
enum can no longer encode and decode as a registered production enum.

`tests/integration/actions/test_search_canonical_compatibility.py:186-199`
covers both the allowed production enum round trip and rejection of a foreign
enum named `AssuranceLevel`. The implementation now has the same exact
class-identity rule already used for declared models and dataclasses.

## Final identity checks

Source-only hashes matched the amended capture report:

- Helper SHA-256:
  `53d564577b76834db16a9925cf638e5d60a7404b8ea6f76095402922ce857995`.
- Codec SHA-256:
  `61f6330ddcec5f374f4eb31579582863ff99ded3f23bc123c66cca57851996e7`.
- Integration suite SHA-256:
  `b60d386023e9a407f415d5ff602656bffbaa82c531099e1996f1be06bdb30d4a`.
- Capture report SHA-256:
  `6b58e343096070fd4068dddf1601d78083d6ca4fff18fd3396b007d10df3f040`.
- Full five-file review diff SHA-256:
  `f473035a5d83d2243cf5d449e7841081292f3794e00a92d389e3e1a3e05211c7`.
- Frozen oracle remained exactly 95,192 bytes with SHA-256
  `750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e`.

The review diff remains an exact five-file new-file diff. Its blob prefixes
match the inspected helper (`d8d821d`), codec (`70a376c`), unchanged oracle
(`0eaf219`), suite (`a1c1cad`) and corrected report (`0a4991f`).

The report now identifies the intentional two-failure review RED and its
nonzero exit separately from the successful post-fix focused GREEN, final
four-module regression and static gates, and states that all named sessions are
terminal (`search-status-task1-capture-report.md:105-117,161-164`).

## Limits

This pass is limited to the two adjudicated findings and the accuracy/identity
of their amended report and review diff. Reported RED/GREEN/regression/quality
results were inspected but not rerun by this reviewer. This rereview does not
accept the future compatibility serializer, independently grant Task 1B
production-edit authority, establish an installed historical search mapper, or
establish complete Search Status/Phase 1 delivery. Existing dirty worktree
changes outside the named Task 1A artifacts were not reviewed.
