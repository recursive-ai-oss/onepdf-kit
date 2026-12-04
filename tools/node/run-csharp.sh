#!/bin/sh
# Builds the onepdf-csharp adapter on a node and runs the kit against it:
#
#   tools/node/run-csharp.sh --suite syntax --suite layout
#
# The arguments are those of `bin/kit run`. Run it from the job's workspace root. The adapter restores the pinned
# RecursiveAI.OnePdf* packages (adapters/onepdf-csharp/Versions.props) from nuget.org into $PWD/.cache/nuget with the
# .NET 10 SDK at ~/dotnet10; the restore is locked to packages.lock.json. Results: $KIT_OUT (default out-node/results).
. "$(dirname "$0")/common.sh"
export DOTNET_ROOT=${DOTNET_ROOT_NODE:-$HOME/dotnet10}
export PATH="$DOTNET_ROOT:$PATH"
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 MSBUILDDISABLENODEREUSE=1 DOTNET_CLI_HOME=$cache/dotnet-home
export NUGET_PACKAGES=$cache/nuget KIT_DOTNET_ARTIFACTS=$cache/artifacts
dotnet --version
exec "$kit/bin/kit" run --adapter onepdf-csharp "$@"
