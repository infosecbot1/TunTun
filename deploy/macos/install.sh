#!/bin/sh
set -eu

if [ "$#" -ne 8 ]; then
  printf '%s\n' 'usage: install.sh --candidate PATH --bootstrap-authorization PATH --owner-trust PATH --owner-presence-receipt PATH' >&2
  exit 64
fi

CANDIDATE=
AUTHORIZATION=
OWNER_TRUST=
OWNER_PRESENCE_RECEIPT=

while [ "$#" -gt 0 ]; do
  case "$1" in
    --candidate)
      CANDIDATE=$2
      shift 2
      ;;
    --bootstrap-authorization)
      AUTHORIZATION=$2
      shift 2
      ;;
    --owner-trust)
      OWNER_TRUST=$2
      shift 2
      ;;
    --owner-presence-receipt)
      OWNER_PRESENCE_RECEIPT=$2
      shift 2
      ;;
    *)
      printf '%s\n' 'install.sh: unsupported argument' >&2
      exit 64
      ;;
  esac
done

if [ -z "$CANDIDATE" ] || [ -z "$AUTHORIZATION" ] || [ -z "$OWNER_TRUST" ] || [ -z "$OWNER_PRESENCE_RECEIPT" ]; then
  printf '%s\n' 'install.sh: missing required bootstrap input' >&2
  exit 64
fi

LAUNCHER="/usr/local/libexec/tuntun/tuntun-verified-launcher"
BOOTSTRAP="bin/tuntun-lifecycle-bootstrap"

if [ ! -x "$LAUNCHER" ]; then
  printf '%s\n' 'trusted bootstrap helper unavailable' >&2
  exit 70
fi

exec "$LAUNCHER" \
  --candidate "$CANDIDATE" \
  --program "$BOOTSTRAP" \
  -- \
  clean-install \
  --candidate "$CANDIDATE" \
  --bootstrap-authorization "$AUTHORIZATION" \
  --owner-trust "$OWNER_TRUST" \
  --owner-presence-receipt "$OWNER_PRESENCE_RECEIPT"
