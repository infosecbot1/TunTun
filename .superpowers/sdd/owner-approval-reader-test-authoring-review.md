# Owner approval reader — Task 6 authored-test review

### Spec Compliance

- ❌ Issues found. The two drafts establish the intended connected HTTP shape and several real producer/resolver paths, but two drafted corruption cases are not callable on the migrated schema, the HTTP producer/verifier fixture does not share the installed key-bundle object, pagination does not prove logical identity/order, async cleanup does not preserve cleanup failures as required, and substantial mandatory matrix coverage is absent.
- ⚠️ Cannot verify from this authoring-only packet: import/collection compatibility, the current `503` behavioral RED, any future `200` GREEN, SQL behavior, production reader/wiring, or interaction with the nine existing Task 6 paths. The reported Ruff handles `aaff1e` and `972bb4` are static evidence only and were not rerun.

### Strengths

- The first HTTP case is connected through a real `ProductionContainer`, real P-256 login, nonce-bound DPoP request, and the existing production owner builder; it does not directly construct the future reader or pass a future-only keyword (`test_owner_approval_http.py:154-248`, `test_owner_approval_http.py:420-430`).
- The storage draft defers only the absent production-reader import while using the real owner-memory runtime, staging services, evidence helpers, decision mutation path, closure writer, and resolver (`test_owner_approval_views.py:49-64`, `test_owner_approval_views.py:89-128`, `test_owner_approval_views.py:131-184`, `test_owner_approval_views.py:279-333`).
- The body-free positive case records reader SQL only, checks that private proposal content columns were not selected, then separately proves the real resolver still accepts the issued handle (`test_owner_approval_views.py:131-184`). The full-projected-set empty-filter deadline case also targets the important off-page publication boundary (`test_owner_approval_views.py:453-495`).
- The primary HTTP fixture owns its process lease and factory in `finally` and attaches cleanup failures to an active primary exception (`test_owner_approval_http.py:154-248`). The lock contender test delegates the real `AsyncUnitOfWork.__aexit__` and proves lock release precedes public return (`test_owner_approval_views.py:717-779`).

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- `test_owner_approval_http.py:168-185` — `_build_container` installs its own default `StaticTask1IdentityKeyProvider`, then this fixture creates a separate `task1_test_identity_keys()` bundle and gives that copy to `build_owner_profile_mutation_runtime`. The roots happen to be byte-equal, but the brief expressly requires the reader/history material to be tied by object identity to the actually installed bundle. It also lets HTTP producer evidence from the container be verified with a copied material object, masking precisely the forbidden equal-bytes substitution. Construct the container with the same explicit bundle (locally or through an approved shared-fixture change) and pass that identical object through owner composition. Focused unchanged-dependency check: `test_runtime_observation_composition.py:114-142` confirms `_build_container` currently creates `StaticTask1IdentityKeyProvider()` internally.
- `test_owner_approval_views.py:546-562` and `test_owner_approval_http.py:589-611` — Both tampering cases execute `UPDATE ..._approval_request_evidence SET mac=...`. The migrated schema installs `action_approval_request_evidence_no_update` and `memory_approval_request_evidence_no_update`, so these cases fail at fixture corruption rather than reaching the reader/HTTP unavailable assertion. Use a legal delete/reinsert corruption that preserves relational constraints and changes the signed bytes; do not disable the immutability trigger. Focused unchanged-schema check: `test_migrations.py:50-59` requires both no-update triggers at head.
- `test_owner_approval_views.py:195-217` and `test_owner_approval_http.py:445-477` — Pagination uniqueness is asserted using opaque `approval_id` strings. `OwnerApprovalTokenCipher.seal_request` uses a fresh random nonce for every seal, so one duplicated logical request can receive distinct ciphertexts and satisfy these assertions. The drafts also only sort by `created_at`, leaving the required equal-time namespace/UUID/version cursor boundary unproved. Decode every returned handle and assert uniqueness and exact canonical ordering of `(created_at, namespace, request_id.bytes, version)`, including deliberately equal-time rows. Focused unchanged-code check: `owner_approval_tokens.py:196-211` calls `os.urandom(12)` on every request seal.
- `test_owner_approval_views.py:187-239`, `test_owner_approval_views.py:279-451`, `test_owner_approval_views.py:546-714`, and `test_owner_approval_views.py:781-813` — The mandatory storage matrix is materially incomplete. Missing witnesses include nullable review on supported expired/closed history; a time-distinguishable issued-versus-consumed-versus-retry/revocation oracle; every direct-target-count band and signed sensitivity/storage-impact mapping; elevated non-guardian assurance; exact state and known-risk exclusion filters; cursor session substitution; guardian/authority-generation/proposal-version stale-handle denial; 4,097 cumulative-support overflow and stage-2 dangling/tampered support; consent-boundary equality; separate absolute-session expiry; worker failure; and SQL tracing that distinguishes route auth commits from the reader rollback and excludes locator/evidence/source/audit writes. The existing `{"expired", "closed"}` subset assertion at `test_owner_approval_views.py:366-374` does not prove both states or their nullable review fields, and the candidate overflow case does not observe that support loading was skipped. These are brief-mandated cases, not optional breadth.
- `test_owner_approval_http.py:445-477`, `test_owner_approval_http.py:507-587`, and `test_owner_approval_http.py:614-660` — The required HTTP matrix is likewise incomplete or non-discriminating. It lacks state/risk filter coverage and a complete cursor traversal; its consumed-time assertion never makes retry/revocation times differ from the original consumption time; and the only tampered-history HTTP case is the non-callable immutable `UPDATE` above. Add temporally distinct retry/revocation evidence, exact filter/cursor behavior, and a legal corrupt-row witness while retaining the real producer and signed transport path.
- `test_owner_approval_views.py:453-544` and `test_owner_approval_views.py:717-779` — The gate tests cancel/gather remaining tasks with `return_exceptions=True` but discard cleanup failures. On timeout or a primary assertion failure, a task/exit cleanup exception is silently lost rather than attached to the primary failure as the brief requires. Capture `sys.exception()`, join every owned task, and attach secondary failures (or raise them when there is no primary), matching the robust HTTP fixture pattern.

#### Minor (Nice to Have)

- None.

### Assessment

**Spec verdict:** Needs fixes.

**Quality verdict:** Needs fixes.

**Reasoning:** The drafts have a credible real-runtime foundation and a genuine current-builder `503 -> 200` target, but the two non-callable corruption setups, copied-key fixture, randomized-token pagination oracle, cleanup suppression, and omitted mandatory matrix cases prevent trusting the future RED/GREEN packet. This was a read-only review of packet SHA-256 `38c86492b69498a108894ec1d7fb4182a12f792ec1c4344e49951ed63354aa15`; no import, collection, pytest, SQL, mypy, Git, network, source edit, or test edit was performed.
