#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPOSITORY_ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

ENV_FILE=${CID_UPSTREAM_SYNC_ENV_FILE:-/etc/cid-insights/sync-upstream.env}
LOCK_FILE=${CID_UPSTREAM_SYNC_LOCK_FILE:-"$REPOSITORY_ROOT/.cid-runs/upstream-sync.lock"}
UV_BIN=${CID_UV_BIN:-uv}

if [ ! -r "$ENV_FILE" ]; then
  echo "CID upstream sync environment file is not readable: $ENV_FILE" >&2
  exit 2
fi

set -a
# The deployment owner controls this root-only file.
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

: "${CID_API_BASE_URL:?CID_API_BASE_URL is required in $ENV_FILE}"
: "${CID_API_WRITE_TOKEN:?CID_API_WRITE_TOKEN is required in $ENV_FILE}"

mkdir -p "$(dirname -- "$LOCK_FILE")"
exec 9>"$LOCK_FILE"

if ! flock -n 9; then
  echo "CID upstream sync skipped because another run holds $LOCK_FILE"
  exit 0
fi

cd "$REPOSITORY_ROOT"
exec "$UV_BIN" run cid-insights-upload capture-source
