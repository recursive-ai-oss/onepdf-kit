#!/bin/sh
# Starts the built adapter in this process.
dir=$(cd "$(dirname "$0")" && pwd)
exec "${KIT_OUT:-$dir/../../out}/adapters/onepdf-go/adapter"
