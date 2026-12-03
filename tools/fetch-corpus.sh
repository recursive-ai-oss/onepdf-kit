#!/bin/sh
# Fetches PDFs from the two public corpora into the cache, for sweeps with a gate run. Nothing fetched here is committed:
# both corpora are web-crawled or government files under their owners' rights and stay local.
#   tools/fetch-corpus.sh govdocs 000 001      GovDocs1 archives (1,000 files each; the file is `<n>.zip`)
#   tools/fetch-corpus.sh safedocs 0000 0001   SafeDocs CC-MAIN-2021-31-PDF-UNTRUNCATED archives (up to 1,000 PDFs each)
#   KIT_CACHE   where the files go (default: <kit>/out/cache); each archive is extracted to corpus/<set>/<n>/ and its
#               *.pdf files are kept (everything else in the archive is dropped).
# Sources: https://digitalcorpora.org/corpora/file-corpora/files/ and
#          https://digitalcorpora.org/corpora/file-corpora/cc-main-2021-31-pdf-untruncated/
# Some files in these corpora are malicious by design (JavaScript exploits, malformed structures): open them only with
# a library that never runs code, and never in a viewer.
set -eu
[ $# -ge 2 ] || { sed -n 2,13p "$0"; exit 2; }
set_name=$1; shift
dir=$(cd "$(dirname "$0")/.." && pwd)
cache=${KIT_CACHE:-$dir/out/cache}
for n in "$@"; do
  case "$set_name" in
    govdocs)  url="https://downloads.digitalcorpora.org/corpora/files/govdocs1/zipfiles/$n.zip" ;;
    safedocs) group=$(printf '%s' "$n" | cut -c1)000-$(printf '%s' "$n" | cut -c1)999
              url="https://downloads.digitalcorpora.org/corpora/files/CC-MAIN-2021-31-PDF-UNTRUNCATED/zipfiles/$group/$n.zip" ;;
    *) echo "unknown set $set_name (govdocs or safedocs)" >&2; exit 2 ;;
  esac
  zip="$cache/downloads/$set_name-$n.zip"
  out="$cache/corpus/$set_name/$n"
  mkdir -p "$cache/downloads" "$out"
  [ -f "$zip" ] || curl -fsSL -o "$zip" "$url"
  python3 - "$zip" "$out" <<'PY'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
kept = 0
for info in z.infolist():
    if info.filename.lower().endswith(".pdf") and not info.is_dir():
        name = info.filename.rsplit("/", 1)[-1]
        with z.open(info) as src, open(f"{sys.argv[2]}/{name}", "wb") as dst:
            dst.write(src.read())
        kept += 1
print(f"{sys.argv[1]}: {kept} PDFs")
PY
done
