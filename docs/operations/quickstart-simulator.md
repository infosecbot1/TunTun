# Simulator Quickstart

Use this path for a clean-account evidence run. It exercises the public simulator surface without provider credentials, Keychain material, Reachy hardware, or household data.

```bash
clean_home="$(mktemp -d)"
env -i \
  HOME="$clean_home" \
  PATH="$PATH" \
  TUNTUN_SIMULATOR=1 \
  make bootstrap
env -i \
  HOME="$clean_home" \
  PATH="$PATH" \
  TUNTUN_SIMULATOR=1 \
  make check
```

Expected result: the simulator and offline checks run from a temporary account-like home. No provider API key is needed, no Keychain item is needed, no Reachy hardware is needed, and network access is not required for the release-candidate assembly tests when dependencies are already present.

Clean-account evidence should record the commit, command, temporary home path prefix, and exit status. Do not record environment secrets, shell history, household paths, or private evidence bodies.

This quickstart does not publish artifacts.
