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
# ONEFONT_GO names an onefont-go checkout when the library is built against one instead of the published module.
extra=""
if [ -n "${ONEFONT_GO:-}" ]; then extra=$(printf "\t%s\n" "$(cd "$ONEFONT_GO" && pwd)"); fi
# The fonts module requires onepdf at v0.0.0, which only the workspace can supply: the replace line points it at the checkout.
printf "go 1.24\n\nuse (\n\t%s\n\t%s\n\t%s\n%s\n)\n\nreplace recursiveai.org/go/onepdf v0.0.0 => %s\n" "$dir" "$lib" "$lib/fonts" "$extra" "$lib" > "$out/go.work"
export GOWORK="$out/go.work" GOTOOLCHAIN=${GOTOOLCHAIN:-local}
cd "$dir"
exec go build -o "$out/adapter" .
