# Phase 1 Provider Boundaries

## Closed endpoint matrix

| Phase | Allowed destination | Purpose | Required request controls | Prohibited behavior |
| --- | --- | --- | --- | --- |
| Startup and ordinary offline operation | None | Boot, local status, timers and offline essentials | No network-created client and zero observed egress | Downloads, telemetry, update checks and capability probes |
| OpenAI provider turn | `api.openai.com:443` (`https://api.openai.com/v1`) | Authorized STT, reasoning, TTS and controlled-web operations | Current consent/privacy/budget route; minimized payload; fixed model; `store=false` where supported; bounded bytes/deadline; TLS; zero SDK retries; redirects and ambient proxy/base URL disabled | Arbitrary host, retry duplication, redirects, ambient `HTTP_PROXY`/`OPENAI_BASE_URL`, SDK debug body logging and unbounded streaming |
| Offline ASR model installation | `alphacephei.com:443` | Explicit owner-requested Vosk model installation | Manifest-pinned URL/hash/license, bounded archive, explicit command | Startup/lazy download, alternate mirror or executable archive content |
| Qwen/Aliyun | None | Disabled in Phase 1 | No credential, route composition, activation authority or egress allowlist | Silent fallback and `workspace.ap-southeast-1.maas.aliyuncs.com` access |

DNS answers are not authority. The provider connection must still terminate at a public,
non-special address permitted by the provider host policy; literal private, loopback,
link-local, multicast and reserved destinations fail closed. Search citation inspection has a
separate bounded public-address and redirect-hop policy and does not convert a cited host into
a model/provider destination.

## Data minimization and receipt chain

Raw family database rows, credentials, internal IDs, action authority and unrestricted memory
never enter a provider payload. The Core builds a sensitivity-bounded context and replaces
resource identities with turn-scoped pseudonymous references. Provider model output is parsed
into a closed schema. Memory/action IDs, commitments, receipts and authorization bindings are
created by Core after validation; model text cannot mint them.

Every permitted external call is linked to current privacy/consent evidence, one budget
reservation, one route authorization, one attempt, bounded usage evidence and a response or
typed failure. Missing or inconsistent usage settles conservatively/fails closed according to
the signed accounting policy. Phase 1 caps each text usage field at 1,000,000 units and STT at
90,000 ms.

## Retention limitation

`store=false` is a request setting, not proof of contractual zero retention. Provider abuse
monitoring, account settings, legal obligations and prompt caching may retain data beyond the
local turn. Production activation therefore requires the current provider-policy evidence and
owner acceptance; otherwise cloud routes stay disabled. Tuntun itself does not persist raw
audio, verbatim prompts or verbatim model output after the turn.

## Verification

The release gate compares observed endpoints with the phase-specific allowlist. Evidence must
explicitly record that `startup`, `provider_turn`, and `model_install` were each measured; an
empty egress list without that phase-coverage statement is invalid rather than proof of zero
startup egress. Unknown phases and destinations block. Duplicate listener endpoints or
duplicate endpoint observations within one phase are invalid, even when assigned different
flow IDs. The gate also requires the exact runtime listener set and every observed network flow
to carry a documented `DF-*` identifier from the data-flow inventory. Synthetic network
observations exercise tooling only and are not production release evidence.
