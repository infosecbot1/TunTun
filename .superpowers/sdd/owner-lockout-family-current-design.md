# Current recovery qualification lookup — design boundary

2026-09-24. Continuation toward the full approved TunTun goal, not a replacement
goal. Previous goal turn made verified state progress: real first-DPoP qualification
is implemented and its finite tests/report/source pins are recorded. No live ROOT
runtime was inherited.

## Adopted intent

Both actual family mutation writers must independently verify recovery qualification
inside their own original, in addition to existing current-owner, fresh action-bound
passkey, guardian, consent, privacy and prepared-action ownership checks.
The first required internal component is a current-scope recovery qualification
reader. It accepts an exact already-authenticated scope, discovers the unique
current run from authoritative SQL owner/recovery generation, and authenticates its
complete run, retirement/replacement, login evidence, qualification and audit.
It never accepts a caller-selected run UUID, writes evidence, increments an epoch,
opens another transaction or requires the historical winning session to stay live.

## Source-discovered prerequisites, not weakened requirements

The existing scope model fixes original_setup_request_id to None and supports only
installed_intact/offline_fixture. It is not an attended onboarding receipt.
The ownership closure's operation identifier is not interchangeable with a genuine
setup request/receipt. The onboarding branch still needs the adopted authenticated
original setup/attended provenance source; none was found. This does not block the
trusted already-owned non-onboarding branch: persistence-design.md:191 explicitly
permits null original setup there, and :521 limits the extra setup requirement to
onboarding. The authenticated installed_intact authority can support that branch
now; unsupported onboarding and offline_fixture must not become production allows.

SqlIdentityMutationScope is also not the sole writer entry: prepared identity
actions borrow AtomicMutationScope from the action coordinator. A later family
guard must retain installation ownership before opening either original and
through positive close. Acquiring that lock only inside the writer would reverse
the lock order. No public or installed composition is changed by this component.

## Chosen internal approach

Add require_current_qualification_in_uow(scope, *, now) to the existing repository
port and concrete SQL repository. Use bounded current-epoch projections, authenticate
the selected run and receipt through the existing readers, require exact scope/time
and current generation, and reread the relevant projections/current authority after
awaited authentication. Missing, pending, stale, conflicting or corrupted evidence
denies. Existing MAX_GENERATION is valid for a read; use no reservation-capacity
check that rejects a generation merely because another recovery cannot advance it.

Alternative bare receipt lookup omits authenticated history/current epoch and is
insufficient. Using an ordinary session's run locator would incorrectly tie family
eligibility to one historical session. The current-scope reader is the minimal
shared primitive for both adopted writer fences.

## Verification and full remaining scope

Start with genuine producer tests before implementation: pending ordinary login
denies, committed actual DPoP qualifies read-only even after session expiry, and
advancing the actual current epoch invalidates the old receipt. Inspect complete
SQL images and the exact caller-original custody; no fabricated qualification.
ROOT alone applies/runs Python. Parallel agents provide source proposals/reviews.
Use existing venv,180-second process-group bound,512MiB disk floor,max2 groups,
unique /private/tmp test/type scratch,no bytecode/pytest cache.

This reader is not the finished family guard, onboarding producer or production
composition. Both call sites, shared identity/prepared custody, genuine action
grant integration, original setup provenance, public recovery UI/API/CLI/client,
truthful retired approvals, installed owner HTTP/Edge decision and home
commissioning remain part of the full goal. No Git writes, dependencies, installed
credentials/database, native authentication, listeners, VPN or robot changes.
