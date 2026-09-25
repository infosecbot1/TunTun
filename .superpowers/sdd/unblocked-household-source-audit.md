# Household prompt/media/timer source actionability audit

2026-09-23. Source-only; no execution or production edits.

## Verdict

No independently connected installed-household source increment was found that
satisfies the requested boundary. A standalone fixed-prompt sink would not make
the real household timer path deliver audio: its transport, receiving playback
owner, and installed composition are all absent. This is a precise connection
gap, not evidence that implementing media requires a new CA/HTTP policy vote.

The accepted Guest/PTT timer isolation is intact and must not be undone. Its
installed caller uses `ProductionContainer.build_guest_ptt` and rejects pending
timers before start (`bootstrap/installed_live_cloud_production.py:651,665`).
Full Phase 1 remains unfinished; this audit supplies no smaller replacement goal.

## Source evidence

Paths below are relative to `apps/core/src/tuntun_core/` unless prefixed Edge.

1. `adapters/local_audio/player.py:136,146,156` provides the real manifest/asset
   verification and receipt binding. `FixedPromptSink.play_fixed_asset` is only a
   protocol: the production Core/Edge source search found no implementation.
2. `services/timers/service.py:458` claims a timer before player invocation, marks
   a thrown playback missed, and marks it announced only with the bound receipt.
   `bootstrap/timers.py:84,101` already validates the prompt and owns recovery.
   No timer service change is needed merely to supply a real sink.
3. `adapters/reachy/playback.py:22,48,88` delegates stream registration to
   `MediaRegistry`, then sends a playback command. The only production-source
   `register_bounded_playback` definitions/calls are that protocol and this
   adapter. There is no concrete registry and no production adapter construction.
4. `adapters/reachy/current_session.py:199` offers the current generation-checked
   signed-control exchange. `adapters/reachy/session.py:540,578` sends signed
   control and accepts inbound binary media through a supplied handler. Neither
   class exposes a bounded outbound media send operation for the missing registry.
5. Edge `apps/edge/src/tuntun_edge/bootstrap/managed.py:62,76` really installs
   `ReachyClient` as the WSS handler. Its `reachy/client.py:284` merely rejects
   empty/non-bytes frames; it does not parse, retain, or dispatch playback media.
   Its playback command reaches `daemon.play_stream` at `reachy/client.py:319`.
6. Edge `bootstrap/managed.py:172` supplies `ReachyDaemonRestMotion`, whose
   `reachy/daemon_rest.py:258` always denies `play_stream`. The existing native
   SDK adapter (`reachy/native_media.py:207,258`) has open/write/close playback,
   but is a PTT transport adapter and is not composed into this managed WSS owner.
7. `bootstrap/container.py:2507,2633,2883` requires a real timer player plus the
   complete WSS input bundle; the container constructs the current-session and
   WSS ownership internally. Its startup already waits for transport before
   starting timers (`:3464,3473`). A new separately constructed session/safety
   stack would not share this authority.
8. The actual installed service factory still returns only health routes and
   ignores layout/settings (`bootstrap/container.py:3828`). Its supervisor
   currently publishes the same app through legacy HTTP listeners
   (`deploy/runtime_control.py:511,515`). A new helper that this factory never
   calls would repeat the unused-composition problem.
9. Edge's actual managed entrypoint calls `build_production_managed_edge()` with
   no arguments (`bootstrap/managed.py:252`), while that builder requires every
   endpoint/TLS/key/state/clock/gate input (`:145,159`). Its commissioning producer
   remains an explicit denial (`bootstrap/commissioning.py:75`). On Core,
   `CoreTimeProofIssuer` still needs real time-health, sequence, signer and endpoint
   authorities (`adapters/reachy/time_issuer.py:68,102`). The recent issuer repair
   does not construct these installed authorities.

## Exact dependency boundary

A connected household increment must include one actual installed caller, the
current commissioned household/device/generation suppliers, a Core bounded media
sender and registry, an Edge media receiver bound to real playback ownership, and
the verified fixed-prompt sink consumed by the existing timer supervisor. It must
also put this media ownership under the same stop/disconnect lifecycle. Removing
only one missing link cannot yield the requested connected result.

These missing implementations can use synthetic records and injected transport/
native boundaries for offline proof; missing code alone is not a reason to ask
the user for approval. However, selecting or fabricating the pending first-owner
authority, certificate renewal policy, or owner HTTP adoption is outside this
audit's permission. The installed source path above does not already furnish a
complete authority bundle that lets a small media-only edit bypass those gaps.

Do not use the functioning SSH Guest/PTT playback as a household timer sink, turn
the denied REST playback into optimistic success, or accept a receipt merely
because bytes were enqueued. No such substitution is recommended.

Scope: read the two requested accepted audits and relevant source/plan excerpts;
wrote only this report. No Python, tests, statics, Git, runtime, installation,
network, database, credential, robot, native-clock, or VPN operation occurred.
