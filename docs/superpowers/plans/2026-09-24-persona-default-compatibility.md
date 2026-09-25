# Canonical persona default compatibility repair

ROOT bounded dependency fix, 2026-09-24. The user preapproved small design
corrections. No additional approval or Git action is required or authorized.

Observed regression237963 reaches the real adult ProfileService projection, then
ContextBuilder raises `unsafe persona projection`: identity defaults are
general/neutral/standard/none while PersonaBuilder permits general/neutral/brief
only. The identity plan and existing test explicitly prescribe standard depth.

Chosen repair: add exactly owner/adult general/neutral/standard/none to the closed
consumer matrix. Preserve brief compatibility and every existing role/default,
all child/guest restrictions, consent rules, context bounds and prompt files/hash.
Changing defaults to brief would contradict the current producer contract;
relaxing the entire matrix is unnecessary. This is no new identity authority.

Exact production target: services/persona_builder.py, two matrix entries only.
Before hash6476e3687658d3619c56b20cfef295bd809e4cee860e3487ec16c13decca1d11.
New test: tests/unit/persona/test_profile_default_context.py, two cases consuming
the real ProfileService with existing in-memory test repositories and then the
real ContextBuilder/PersonaBuilder. No fake projection, network or installed I/O.

1. Add test and observe both owner/adult `unsafe persona projection` failures.
2. Add the two exact tuples, leaving other source untouched.
3. Run new module plus existing persona builder tests and neutral-default profile
   test. Exact-file Ruff/format and strict production mypy follow.
4. Independent exact-delta source review before acceptance. Preserve raw evidence.
5. Resume original identity-race baseline; previous setup failures are NOT its RED.

ROOT owns runtime and exact new test/production slice. Other workers remain
SOURCE ONLY. Existing private offline `.venv` plus 180-second process-group bound;
no dependency/Git/installed/credential/provider/robot/VPN operations. Do not claim
shared binding, deletion completion or Phase 1 readiness from this small fix.
