# Home-PTT terminal hold: signal-policy addendum

Status: **design-only candidate; major approval and independent exact review
remain pending**. Preserve original protocol `360889a6…` unchanged. This
addendum addresses its repeated-SIGINT/no-unwind P1 from author self-review
`166f1e58…`; it does not resolve A1/A2 or make the protocol implementation-ready.
No source change or execution is authorized. D/G/W topology, one selected case,
six-file ceiling, existing deadlines and genuine production cleanup remain.

## Decision and alternatives

Use a **pre-armed, phase-local signal dispatcher with terminal-only behavior**,
plus a separate hold descriptor and a reserved emergency process exit. During
ordinary work the dispatcher calls the exact previously installed Python signal
handler with the same arguments; it does not replace Runner's cancellation
policy. After the terminal latch it never delegates to a Python-raising handler.

A late `try/except KeyboardInterrupt` or late signal-mask installation inside an
unprotected hold is rejected: another SIGINT can interrupt the error handler or
the attempted protection itself. An immediate emergency exit for every failure
would avoid a long hold but discard the intended externally supervised hold
path; reserve it for failure of that terminal mechanism. No Runner/Task patch,
global cancellation suppression, native extension or additional supervisor is
proposed.

The protected contract begins at the terminal latch, not at process startup.
Signals before that boundary retain normal behavior. A1 must still prove every
selected failed-release path reaches the latch before its owner can finish;
this addendum must not be cited as proof of pre-latch owner-entry/exit coverage.
In particular, retaining real repeated-SIGINT behavior in normal mode is not a
claim that every pre-latch forced interrupt preserves every pending owner. That
coverage question must remain visible in A1; do not silently extend the terminal
latch backwards into ordinary work to make a broader claim.

## Arm protection before the selected ownership interval

All selected terminal gates must run on W's original main/event-loop thread.
Prove that in A1; native executor observers only record identities, and their
owning asyncio task runs the terminal gate. An unsupported owner-thread path is
not qualified by this proposal.

For an async phase, arm the signal dispatcher **inside the actual root coroutine
after real Runner has installed its handler, before selected native allocation**.
Do not install it before `asyncio.run`: CPython Runner only installs its SIGINT
handler when the current handler is `signal.default_int_handler`; an earlier
replacement would change normal cancellation. For a synchronous owned interval,
arm before its allocation and restore after its genuine release, before entering
a later Runner. Nested synchronous readbacks share their enclosing phase's
dispatcher rather than replacing it. Phase-local installation/restoration belongs
beside the already-proposed task/ownership observations, not a new common layer.

Pre-arm preparation must:

- Retain the exact main thread, current phase/owner references, trusted builtin
  emergency-exit callable, and validated descriptor identities before effect.
- Snapshot supported signal dispositions using the real signal API. Wrap each
  currently Python-callable handler, including the actual Runner SIGINT handler,
  in a dispatcher for that phase. Leave kernel `SIG_DFL`/`SIG_IGN` dispositions
  alone. Reject an unsupported/unknown disposition or incomplete installation
  before that phase opens native resources; do not guess a replacement policy.
- In normal mode, delegate synchronously to the exact saved callable using the
  original `(signum, frame)`. Preserve real first-SIGINT task cancellation,
  subsequent Runner behavior, exceptions and handler identity on restoration.
  Do not synthesize `Task.cancel`, swallow normal exceptions or buffer/replay
  signals. Native/default fatal signals remain abnormal process termination.
- Establish that the selected pinned graph does not replace these dispositions
  while owning resources. This is a required compatibility qualification, not
  an assertion that an arbitrary plugin or hostile code can be controlled.

If pre-arm installation fails with **no existing enclosing custody**, abort that
phase before allocation and produce a nonpassing bootstrap/setup result. A
nested interval uses an already-armed enclosing dispatcher; it cannot treat
pre-arm failure as permission to unwind that enclosing retained owner. There is
no supported “allocate first, establish signal protection later” route.

After successful release of the entire enclosing phase, restore the exact saved
handlers before returning from its actual coroutine. In particular restore the
saved Runner SIGINT callable, not `default_int_handler`; Runner then performs
its own unchanged restoration on exit. Restoration failure after authenticated
release is nonpassing but is not fabricated retained ownership. Handler drift
while ownership is live fails qualification; merely detecting it later is not
proof the interval was protected.

## Terminal latch, report and wait

The same-owner terminal entry first sets one internal terminal-mode latch. The
exact references/primary already captured by the phase remain rooted. This is
never the timer tests' expected intermediate-retention marker: only their failed
**final** permitted recovery may enter here. Terminal mode is never cleared and
no later phase/test executes in that W.

From that latch onward every installed dispatcher simply returns; it performs
no original-handler delegation, formatting, reporting, cancellation or cleanup.
Thus a pending/repeated SIGINT cannot call Runner's second-interrupt
`KeyboardInterrupt` branch. On the same thread, terminal entry then changes its
owned dispatcher dispositions to kernel `SIG_IGN`, preventing subsequent Python
callback delivery for those signals. The already-installed dispatchers protect
this transition, including a callback already pending when terminal mode was
latched. Do not depend solely on blocking a thread's signal mask: a Python
handler may already be pending, and W also contains other threads.

All terminal reporting/wait operations are inside a terminal-local exception
boundary; errors do not propagate to the caller/owner coroutine. No user
callbacks, logging handlers, exception stringification, pytest failure helper,
context-manager exit, native close or signal restoration runs in this boundary.
Use prebound trusted builtin operations and the existing fixed report fields.

1. Attempt the existing one bounded, nonblocking `terminal_unresolved` frame.
   If serialization/write fails, short-writes or would block, retain what was
   already captured and proceed to hold with no retry and no further native
   work. Missing/partial report remains nonpassing; G's independent deadline
   still supplies containment. Do not allocate unbounded diagnostic output.
2. Block the main thread reading the dedicated hold pipe described below. No
   asyncio wait, sleep task, cancellation or event-loop scheduling is involved.
   On the intended path this read never returns before G kills W.
3. EOF, unexpected data or **any** wait exception is terminal-mechanism failure,
   not permission to return/raise/retry owner cleanup. Invoke the reserved
   emergency exit described below. In particular do not run an exception-driven
   busy retry loop or reuse the watchdog's control descriptor.

## Failure to finish protection: emergency exit, not cleanup

If terminal `SIG_IGN` installation fails, its pre-armed dispatchers still see
terminal mode and no longer delegate. Do not attempt to restore normal handlers
or raise the protection error. Invoke a retained trusted builtin `os._exit(86)`
directly on that path. The same reserved emergency exit handles a failed hold
descriptor/wait. It does not run Python `finally`, `atexit`, Runner cleanup,
observer restoration or foreign original cleanup. Do not flush diagnostic
streams or start an additional shutdown task before it.

This is an explicit **failed-worker termination** exception to normal W exit;
the existing prohibition on `os._exit` for a successful rehearsal is unchanged.
It proves no release. G must use its actual `waitpid` result: exit 86 is
`FAIL_ABNORMAL_REAPED`, not `FAIL_UNRESOLVED_KILLED_REAPED`, even if G received a
terminal report or attempted a racing SIGKILL. If SIGKILL actually wins, record
that actual signal status instead. With no terminal report, do not invent the
reason or phase; record abnormal exit and retained/incomplete evidence.

The emergency callable must be captured and qualified before allocation; this
is not a recoverability claim if trusted builtin process termination, the
interpreter or kernel itself is compromised. Existing external deadlines and
`FAIL_CONTAINMENT_UNCONFIRMED` operational limits remain. A lost/replaced signal
dispatcher after allocation is likewise an unqualified coverage violation, not
something a late emergency-call recommendation retroactively proves safe.

## Exclusive descriptor ownership

G creates **one additional anonymous hold pipe before fork**, within the existing
G/W relationship. G retains only its write end; W's main thread owns only its
read end. D owns neither end. Close inherited unused ends immediately.

G never writes payload or normal-stop instructions to the hold pipe and keeps
its write end open until W is actually reaped. Its purpose is solely a blocking
terminal wait: G's death produces EOF, causing W's non-cleanup emergency exit
if W can run; G's ordinary terminal action remains immediate SIGKILL then reap.
W's main thread performs the sole read, and only in terminal mode. On genuine
normal completion W closes its own hold descriptor with its other protocol
descriptors after its normal watchdog-stop/join protocol.

The existing G→W arm/liveness pipe stays exclusively read by the watchdog.
That thread never reads/writes/closes the hold pipe. The normal-stop signal is
still separate. Only W's main thread writes worker evidence; signal dispatchers
and watchdog do not race sequence numbers or emit a second terminal frame.
No network socket, additional file, heartbeat or process is introduced.

## Exact qualification additions; no execution yet

Within the already proposed protocol/custody test files, require externally
observed results for:

- Real Runner first/repeated SIGINT in normal mode, exact handler restoration
  between separate real `asyncio.run` phases, and pre-arm failure before any
  selected native-open sentinel. No altered normal Task-cancellation behavior.
- Genuinely retained original, terminal latch, then first/repeated SIGINT before,
  during and after disposition conversion and during the hold. No owner-task
  completion, Runner teardown, observer restoration or later native opening
  before process death. Exercise pending-signal delivery at the latch boundary;
  separate pre-latch normal behavior from the terminal guarantee honestly.
- Terminal disposition failure under the pre-armed dispatcher, failed/partial/
  blocked report, hold EOF/data/invalid descriptor and interrupted/failed read.
  Confirm which paths hold for G's deadline versus emergency exit 86, using
  actual wait status; no inferred SIGKILL or reap from intention/stdout.
- G death while W holds and the race between W emergency exit and guardian
  kill; preserved watchdog sole-reader ownership and no descriptor aliasing.
  Sentinels must prove emergency exit did not run Python/production finalizers.
- All six retained-timer cases still perform the existing same-task fault
  removal/recovery before any terminal latch; no new retry, permanent
  intermediate-failure latch, blanket task cancellation or fake release.

No tests have run. The proposal still requires A1's complete selected
owner/entry/raw-native/partial-construction map, proof of gate placement and
handler compatibility, and A2's exact phase acceptance/deadline-origin/evidence
rules. No current host signal-race qualification is inferred from source.
Those outstanding gates, major approval and distinct independent review prevent
an implementation-ready or home-play-ready claim.

## Source basis and design scope

The checked CPython 3.12 `asyncio/runners.py:100–128,150–157` installs/delegates/
restores the real SIGINT handler and raises on a repeated SIGINT. Its
`__exit__/close:62–81` explains why owner-stack escape is forbidden. Signal API
availability is visible in the adjacent `signal.py`; no signal/process action
was performed to inspect it. `os._exit(86)` and the dispatcher sequence remain
proposed mechanisms requiring real isolated-process qualification, not proven
atomicity or general-purpose sandbox guarantees.

```text
360889a658b7d2ff1b3295284d8937e622efbd5217282712d6a62755d60d8d00  .superpowers/sdd/home-ptt-isolated-worker-terminal-protocol-design.md
166f1e58d02fdac406f08eb45874a02750813085b006ccea857d0dcd224513ea  .superpowers/sdd/home-ptt-isolated-worker-terminal-protocol-self-review.md
739e0ecbb335cfec821a39f9e225583b5911bb6e3894ef93782005f852c54263  CPython 3.12 asyncio/runners.py
0363c964c90ac0b3e515de5749205e6e6454051a1211058375d84d91eab6071a  CPython 3.12 signal.py
```

The CPython directory is
`/Users/smishra9/.local/share/uv/python/cpython-3.12-macos-aarch64-none/lib/python3.12/`.
Brainstorming discipline kept this as a bounded alternatives/design addendum;
the task's explicit Markdown-only/no-Git constraints override default spec
commit/implementation transitions. Only shell source reads and this Markdown
patch were performed. No source edit, Python/import/static/native/test/Git/
network/installed action, and no change to the original protocol artifact.
