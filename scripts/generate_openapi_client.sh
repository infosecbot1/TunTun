#!/bin/sh
set -eu

if [ "$#" -ne 0 ]; then
    exit 2
fi

pnpm --filter @tuntun/admin generate:openapi
git diff --exit-code -- \
    packages/contracts/openapi/admin-v1.yaml \
    apps/admin/src/api/generated/admin-v1.ts
