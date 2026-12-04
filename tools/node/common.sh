# Shared setup of the node scripts (sourced, never run). Everything is relative to the job's workspace: caches under
# .cache, results under out-node, so a run leaves nothing elsewhere and the workspace can be evicted freely.
set -eu
kit=$(cd "$(dirname "$0")/../.." && pwd)
work=$PWD
cache=$work/.cache
mkdir -p "$cache/tmp"
export TMPDIR=$cache/tmp
export KIT_OUT=${KIT_OUT:-$work/out-node}
export KIT_CACHE=${KIT_CACHE:-$cache/kit}
mkdir -p "$KIT_OUT" "$KIT_CACHE"
# Witness tools (qpdf, veraPDF, pypdfium2) are downloaded only when asked: KIT_TOOLS=1.
if [ "${KIT_TOOLS:-0}" = 1 ]; then "$kit/tools/fetch-tools.sh"; fi
