#!/bin/sh
# Installs the pinned witness tools user-locally. Safe to rerun.
#   KIT_CACHE   where tools and the Python venv go (default: <kit>/out/cache)
# qpdf is the structure witness (--json, --show-object, --raw-stream-data, --check);
# pypdfium2 is the second witness where qpdf and a generator disagree.
set -eu
QPDF_VERSION=12.4.2
PYPDFIUM2_VERSION=5.9.0
PILLOW_VERSION=11.3.0
UHARFBUZZ_VERSION=0.57.0   # HarfBuzz 15.0.0: the shaping witness of the layout suite (tools/record/layout_shape.py)
QPDF_SHA256=db367d897829f22c4198ce1094143c9d467bd6ee7dfabc44ba6f02056b24f8b1
dir=$(cd "$(dirname "$0")/.." && pwd)
cache=${KIT_CACHE:-$dir/out/cache}
mkdir -p "$cache/tools" "$cache/downloads"
if [ ! -x "$cache/tools/qpdf/qpdf" ]; then
  zip="$cache/downloads/qpdf-$QPDF_VERSION-bin-linux-x86_64.zip"
  [ -f "$zip" ] || curl -fsSL -o "$zip" \
    "https://github.com/qpdf/qpdf/releases/download/v$QPDF_VERSION/qpdf-$QPDF_VERSION-bin-linux-x86_64.zip"
  echo "$QPDF_SHA256  $zip" | sha256sum -c - >/dev/null
  rm -rf "$cache/tools/qpdf.tmp"; mkdir -p "$cache/tools/qpdf.tmp"
  python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$zip" "$cache/tools/qpdf.tmp"
  inner=$(ls -d "$cache"/tools/qpdf.tmp/*/ | head -1)
  mv "$inner" "$cache/tools/qpdf"; rm -rf "$cache/tools/qpdf.tmp"
  chmod +x "$cache"/tools/qpdf/* 2>/dev/null || true
fi
if [ ! -x "$cache/venv/bin/python" ]; then
  uv venv --python 3.13 "$cache/venv"
fi
"$cache/venv/bin/python" -c "import pypdfium2" 2>/dev/null || \
  uv pip install --python "$cache/venv/bin/python" "pypdfium2==$PYPDFIUM2_VERSION"
"$cache/tools/qpdf/qpdf" --version | head -1
"$cache/venv/bin/python" -c "import PIL" 2>/dev/null || \
  uv pip install --python "$cache/venv/bin/python" "pillow==$PILLOW_VERSION"
"$cache/venv/bin/python" -c "import fontTools" 2>/dev/null || \
  uv pip install --python "$cache/venv/bin/python" "fonttools==4.55.3"
"$cache/venv/bin/python" -c "import uharfbuzz" 2>/dev/null || \
  uv pip install --python "$cache/venv/bin/python" "uharfbuzz==$UHARFBUZZ_VERSION"
"$cache/venv/bin/python" -c "import pypdfium2; print('pypdfium2', pypdfium2.version.PYPDFIUM_INFO)"
