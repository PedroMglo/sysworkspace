#!/bin/sh
# Keep the entrypoint internal and pin the optional disk before running TESY.
exec "$HOME/.local/bin/storage-governance" external-run -- /mnt/sdisk-ssd-ext/Tesy/bin/tesy-ssd "$@"
