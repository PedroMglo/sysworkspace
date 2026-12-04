#!/bin/sh
# Keep the entrypoint internal and pin bulk data to the optional disk. Override
# the legacy helper's development paths AFTER it sets its environment.
set -eu
if [ "${1:-}" = -- ]; then shift; fi
if [ "$#" -eq 0 ]; then set -- /usr/bin/bash --noprofile --norc; fi
exec "$HOME/.local/bin/storage-governance" external-run -- \
  /mnt/sdisk-ssd-ext/Tesy/bin/tesy-ssd /usr/bin/env \
  "XDG_CACHE_HOME=$HOME/.cache" "XDG_STATE_HOME=$HOME/.local/state" \
  "XDG_CONFIG_HOME=$HOME/.config" "XDG_DATA_HOME=$HOME/.local/share" \
  TMPDIR=/tmp TMP=/tmp TEMP=/tmp \
  "UV_CACHE_DIR=$HOME/.cache/uv" "PIP_CACHE_DIR=$HOME/.cache/pip" \
  "npm_config_cache=$HOME/.npm" "PYTHONPYCACHEPREFIX=$HOME/.cache/python" \
  "$@"
