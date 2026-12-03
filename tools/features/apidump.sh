#!/usr/bin/env bash
# Regenerates docs/api/ from the pinned RecursiveAI.OnePdf* packages (restored from nuget.org).
# KIT_UPDATE_LOCK=1 rewrites the lock file; otherwise the restore must match it.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$here/../.." && pwd)"
export DOTNET_ROOT="${DOTNET_ROOT:-$HOME/.dotnet}"
export PATH="$DOTNET_ROOT:$PATH"
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 MSBUILDDISABLENODEREUSE=1
out="${KIT_OUT:-$root/out}/apidump"
dotnet build "$here/apidump/ApiDump.csproj" -c Release -m:1 --artifacts-path "$out/artifacts" -v q -nologo
dll=$(find "$out/artifacts/bin" -name ApiDump.dll | head -1)
dotnet "$dll" "$root/docs/api"
ls "$root/docs/api"
