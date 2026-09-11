# Troubleshooting

## Bootstrap

If `make bootstrap` cannot resolve dependencies offline, confirm that the local package caches are present. Do not work around a release test by fetching unreviewed dependencies during release-candidate assembly.

## Simulator

Set `TUNTUN_SIMULATOR=1` for simulator checks. The simulator path should not require a provider API key, Keychain item, Reachy hardware, or household configuration.

## Release Candidate Assembly

Assembly fails closed when:

- an expected role is missing,
- a source path is replaced, grown, or truncated during copy,
- a signed inventory hash or size differs,
- qualification artifacts differ from candidate bytes,
- the contained P1R0 approval is rejected,
- the Reachy archive, checksum, and manifest sidecars do not match.

Delete the failed output directory only after confirming it is a private staging directory or an incomplete local candidate. Do not edit generated evidence to make assembly pass.
