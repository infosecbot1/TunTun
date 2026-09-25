# Independent review: home-PTT terminal signal policy

**Accept as a bounded design candidate addressing the self-review's post-terminal-latch P1 mechanism. Not implementation-ready or approval to implement.** No new blocking contradiction found in the addendum's stated post-latch contract. A1/A2, host qualification, exact implementation review and pending user approval remain substantive gates, not paperwork inferred complete by this verdict.

Read the complete signal addendum, original protocol and author self-review. This review is independent of their author and used only the supplied design/source artifacts; their pinned CPython behavior was not independently inspected through an installed interpreter or exercised here.

## Why the proposed correction addresses the identified escape

- Protection is armed before the selected native interval, inside the real root coroutine **after** Runner installs its SIGINT handler. Ordinary dispatch forwards the original arguments to the exact saved callable. Restoring that saved Runner callable before returning allows Runner's existing restoration logic to remain responsible for its own handler. Installing before Runner or restoring `default_int_handler` directly would change that contract; both are explicitly excluded.
- The same-thread terminal latch precedes disposition conversion, reporting and waiting. Once latched, preinstalled dispatchers do not invoke Python-raising handlers, including Runner's repeated-SIGINT branch. They protect the conversion interval and a pending dispatcher invocation; subsequent kernel `SIG_IGN` then avoids further delivery for those owned dispositions. This directly addresses why a bare synchronous read or an outer KeyboardInterrupt handler was insufficient.
- SIGTERM is not universally swallowed: an existing Python-callable SIGTERM handler is delegated normally and silenced only after the latch; `SIG_DFL` remains kernel termination without Python cleanup, and `SIG_IGN` remains ignored. The same disposition-based distinction must remain explicit in implementation/tests. Neither default fatal termination nor SIGKILL is release evidence.
- One failed/partial/nonblocking report does not unwind the owner: proceed to the dedicated hold, with missing evidence remaining failure. Failed disposition installation or EOF/data/read failure instead uses the prebound `os._exit(86)` as failed-worker termination, not another cleanup attempt. This avoids both Runner teardown and an exception-driven retry loop. Success-path `_exit` remains forbidden.
- The additional anonymous hold pipe has one designated reader, separate from the watchdog's sole-reader control/liveness pipe. G retains its write end through actual W reap; normal-stop instructions cannot accidentally wake the terminal hold. Guardian death/EOF and watchdog self-kill may race, but outcome classification is correctly grounded in actual `waitpid`, not the intended kill or received terminal frame. Exit 86 is abnormal-reaped, never unresolved-killed-reaped unless SIGKILL actually determines the wait status.

This is a meaningful new failure-path mechanism within the already proposed major protocol, not an observation-only change or an existing accepted shared primitive. Its explicit six-file/topology/deadline limits do not establish that implementation will fit or work.

## Boundaries that must not be promoted into guarantees

1. **Pre-latch behavior remains ordinary.** A second SIGINT may still raise before the latch, including during recovery or the call leading into the terminal gate. The addendum does not establish that every interrupted failed-release path reaches its final gate before the owner/Runner can unwind. A1 must resolve the exact selected ownership/gate coverage and state any remaining exclusions; this candidate cannot be cited as general signal-safe preservation of retained owners from allocation onward.
2. **Main-thread and handler compatibility are prerequisites.** Every selected terminal gate must run on W's original main/event-loop thread; native observers only capture identities. Exact handler set/dispositions, arming/restoration ordering across real `asyncio.run` phases, nested synchronous ownership and absence of live handler replacement need source mapping and isolated-process evidence. Detecting handler drift after the fact does not restore prior protection. Pre-arm failure is safe-to-abort only without enclosing custody.
3. **Terminal non-return requires exact implementation review.** Every conversion/report/wait failure path must reach hold or the trusted emergency callable without formatting exceptions, executing arbitrary callbacks/finalizers or returning into the owner. The text provides a plausible contract, not proven bytecode atomicity, immunity to hostile signal replacement, or resilience to compromised interpreter/kernel/builtins. Bounded frame construction, partial writes and prebound descriptors/callables need adversarial checks, not just the happy path.
4. **A1 remains broader than signals.** Raw startup reads, partial construction, entered original owner versus executor-submission helper, exclusive publisher ownership, child-task registration and pre-start cancellation still need the exact owner-to-gate map. The six timer recovery cases must reach their permitted same-task final recovery before any latch; their intermediate retention must not become terminal failure.
5. **A2 remains necessary.** Required nonempty phase graph/observation checkpoints, exactly-once release and absolute deadline origins are not supplied by this addendum. Report failure/overflow and reserved exit 86 must be integrated into the exact accepting state machine and evidence budget without making an incomplete trace passing. Process-group/reap authority and simultaneous-supervisor/GIL/kill limitations remain unchanged.

## Qualification and next decision

The proposed qualification matrix is appropriately aimed at the P1: real Runner normal first/repeated SIGINT and restoration; retained-owner terminal entry followed by signals before/during/after conversion and hold; pending-signal boundary delivery; report failure; disposition failure; hold EOF/data/bad descriptor/read failure; guardian-loss/emergency-versus-SIGKILL races. External post-reap sentinels must establish no owner completion, Runner cleanup, observer restoration or later native opening. Synthetic signal-dispatch calls or an exception caught in a model cannot replace this isolated-process evidence.

Before presenting this as implementation-ready, finish A1/A2 and independently review their exact combined specification. The safe current description is: **a proposed post-latch correction to the signal-unwind flaw, with pre-latch/ownership/evidence coverage still open and major user approval still pending**. No home-play, installed-state, physical/provider or broader runtime authority follows.

## Read-only pins

```text
46fbb8f563090baa8e2c8d0f364d9309c364a6e9c7c7e463dc27628321bb0fb4  .superpowers/sdd/home-ptt-terminal-signal-policy-addendum.md
360889a658b7d2ff1b3295284d8937e622efbd5217282712d6a62755d60d8d00  .superpowers/sdd/home-ptt-isolated-worker-terminal-protocol-design.md
166f1e58d02fdac406f08eb45874a02750813085b006ccea857d0dcd224513ea  .superpowers/sdd/home-ptt-isolated-worker-terminal-protocol-self-review.md
```

Only shell/design reads, hashes and this Markdown review. No source edit, Python/import/static/native/test/Git/network/installed action or process/signal execution.
