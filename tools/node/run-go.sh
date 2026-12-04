#!/bin/sh
# Builds the onepdf-go adapter on a node and runs the kit against it:
#
#   tools/node/run-go.sh --suite syntax --suite layout
#
# The arguments are those of `bin/kit run`. Run it from the job's workspace root. The library is found, in order, at
# $ONEPDF_GO (a path relative to the workspace is fine), at ../../go/onepdf-go beside this kit (the family checkout layout),
# at ./onepdf-go, and at the sibling workspace ../recursive-ai-oss__onepdf__go__onepdf-go that a node sync of the library's main
# checkout creates (docs/running.md).
# The go.work that joins the adapter, the library and its fonts module is written by the adapter's build.sh inside
# $KIT_OUT; onefont comes from the public module proxy at the version the library's go.mod names. Results: $KIT_OUT
# (default out-node/results/onepdf-go.json and .md). KIT_TOOLS=1 installs the witness tools first (docs/running.md).
. "$(dirname "$0")/common.sh"
if [ -z "${ONEPDF_GO:-}" ]; then
  for d in "$kit/../../go/onepdf-go" "$work/onepdf-go" "$work/../recursive-ai-oss__onepdf__go__onepdf-go"; do
    if [ -f "$d/go.mod" ]; then ONEPDF_GO=$d; break; fi
  done
fi
[ -n "${ONEPDF_GO:-}" ] || { echo "run-go.sh: no onepdf-go checkout found; set ONEPDF_GO" >&2; exit 2; }
export ONEPDF_GO
export PATH="$HOME/go-sdk/bin:/usr/local/go/bin:$PATH"
export GOTOOLCHAIN=local GOCACHE=$cache/gocache GOMODCACHE=$cache/gomod GOBIN=$cache/gobin GOTMPDIR=$cache/tmp GOFLAGS=-p=4
go version
exec "$kit/bin/kit" run --adapter onepdf-go "$@"
