#!/bin/sh
set -eu

if [ "$#" -ne 2 ] || [ "$1" != "--record-id" ]; then
  printf '%s\n' 'usage: rollback.sh --record-id UUID' >&2
  exit 64
fi

OWNER_NAME=$(/usr/bin/id -un)
OWNER_HOME=$(/usr/bin/dscl . -read "/Users/${OWNER_NAME}" NFSHomeDirectory | /usr/bin/awk '{print $2}')

if [ -z "$OWNER_HOME" ] || [ ! -d "$OWNER_HOME" ]; then
  printf '%s\n' 'owner home unavailable' >&2
  exit 70
fi

TRUSTED_COMMAND="/usr/local/libexec/tuntun/tuntun-trusted-command"

if [ ! -x "$TRUSTED_COMMAND" ]; then
  printf '%s\n' 'installed lifecycle unavailable' >&2
  exit 70
fi

exec "$TRUSTED_COMMAND" --home "$OWNER_HOME" -- tuntunctl update resume-recovery --record-id "$2"
