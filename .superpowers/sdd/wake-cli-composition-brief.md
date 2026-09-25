# Wake CLI composition brief

## Goal

Expose the accepted production wake runtime through the already-gated `tuntunctl talk`
workflow without changing the existing supervised PTT default.

## Interface

- Add `--activation ptt|wake`, default `ptt` for backward compatibility.
- `wake` is valid only with `--transport ssh`, an active `reachy_local` deployment,
  and the existing physical hardware opt-in.
- `wake --mode live-cloud` additionally requires the current installed live-cloud
  gate, exact cloud opt-in, and interactive owner disclosure before provider creation.
- Fake and live wake turns use `ReachyA05WakeRuntime`; PTT continues to use
  `ReachyA05TalkRuntime` unchanged.
- Preserve existing content-free outcome/error output and bounded 1..50 sequential
  turn behavior.

## Tests

- Default commands still select PTT and retain all existing output/gate ordering.
- Wake rejects simulated transport and non-`reachy_local` deployments before effects.
- Hardware opt-in precedes wake runtime construction.
- Fake wake invokes only `run_fake_turn`; live wake enters the existing managed
  live-cloud composition using `run_live_cloud_turn`.
- Cloud gate/owner approval precede dependency/provider work.
- Invalid activation fails with exit 65 and no effects.

## Non-goals

- No hardware, LAN, provider, Keychain, or model access in tests.
- No physical POC completion claim.
