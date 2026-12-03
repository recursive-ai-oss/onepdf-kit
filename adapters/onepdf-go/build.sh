#!/bin/sh
# Builds the adapter against the onepdf-go checkout that ONEPDF_GO names. The checkout is
# joined to the adapter's module through a go.work written next to the binary, so neither
# go.mod is touched. KIT_OUT says where the output goes (default: out/ in the kit).
set -eu
: "${ONEPDF_GO:?set ONEPDF_GO to an onepdf-go checkout}"
dir=$(cd "$(dirname "$0")" && pwd)
out=${KIT_OUT:-$dir/../../out}/adapters/onepdf-go
mkdir -p "$out"
lib=$(cd "$ONEPDF_GO" && pwd)
printf "go 1.24\n\nuse (\n\t%s\n\t%s\n\t%s\n)\n" "$dir" "$lib" "$lib/fonts" > "$out/go.work"
export GOWORK="$out/go.work" GOTOOLCHAIN=${GOTOOLCHAIN:-local}
cd "$dir"
exec go build -o "$out/adapter" .
