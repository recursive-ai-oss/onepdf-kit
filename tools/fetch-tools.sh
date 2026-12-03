#!/bin/sh
# Installs the pinned witness tools user-locally. Safe to rerun.
#   KIT_CACHE   where tools and the Python venv go (default: <kit>/out/cache)
# qpdf is the structure witness (--json, --show-object, --raw-stream-data, --check);
# veraPDF (needs a Java runtime) judges the clauses of the PDF/A and PDF/UA profiles the font cases name;
# pypdfium2 is the second witness where qpdf and a generator disagree;
# ZXing-C++ (Apache-2.0, through its Python wheel) reads the barcodes the layout cases draw, from a pdfium render.
set -eu
QPDF_VERSION=12.4.2
PYPDFIUM2_VERSION=5.9.0
PILLOW_VERSION=11.3.0
ZXING_CPP_VERSION=3.2.1
# the linux x86-64 wheel; other platforms install the same version without the hash check
ZXING_CPP_WHEEL_SHA256=5ce08166ac0ef921e2815ebe0b72bb6ecfb29c7ee1d8f8d31add9e05ec347027

UHARFBUZZ_VERSION=0.57.0   # HarfBuzz 15.0.0: the shaping witness of the layout suite (tools/record/layout_shape.py)
VERAPDF_VERSION=1.28.2
VERAPDF_SHA256=d1693a5f0bf0997180f6d97e8a5568b0cf39e27eee338d439c8adb58435c1e89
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
if [ ! -x "$cache/tools/verapdf/verapdf" ]; then
  # the installer's console mode with an answer file: the runtime and the shell scripts, installed under tools/verapdf
  zip="$cache/downloads/verapdf-greenfield-$VERAPDF_VERSION-installer.zip"
  [ -f "$zip" ] || curl -fsSL -o "$zip" \
    "https://software.verapdf.org/releases/${VERAPDF_VERSION%.*}/verapdf-greenfield-$VERAPDF_VERSION-installer.zip"
  echo "$VERAPDF_SHA256  $zip" | sha256sum -c - >/dev/null
  rm -rf "$cache/tools/verapdf-installer"; mkdir -p "$cache/tools/verapdf-installer"
  python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$zip" "$cache/tools/verapdf-installer"
  inner=$(ls -d "$cache"/tools/verapdf-installer/*/ | head -1)
  cat > "$inner/auto.xml" <<XML
<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<AutomatedInstallation langpack="eng">
<com.izforge.izpack.panels.htmlhello.HTMLHelloPanel id="welcome"/>
<com.izforge.izpack.panels.target.TargetPanel id="install_dir"><installpath>$cache/tools/verapdf</installpath></com.izforge.izpack.panels.target.TargetPanel>
<com.izforge.izpack.panels.packs.PacksPanel id="sdk_pack_select">
<pack index="0" name="veraPDF Runtime" selected="true"/>
<pack index="1" name="veraPDF Mac and *nix Scripts" selected="true"/>
<pack index="2" name="veraPDF Validation model" selected="false"/>
<pack index="3" name="veraPDF Documentation" selected="false"/>
<pack index="4" name="veraPDF Sample Plugins" selected="false"/>
</com.izforge.izpack.panels.packs.PacksPanel>
<com.izforge.izpack.panels.install.InstallPanel id="install"/>
<com.izforge.izpack.panels.finish.FinishPanel id="finish"/>
</AutomatedInstallation>
XML
  java -jar "$inner"/verapdf-izpack-installer-$VERAPDF_VERSION.jar "$inner/auto.xml" >/dev/null
  rm -rf "$cache/tools/verapdf-installer"
fi
if [ ! -x "$cache/venv/bin/python" ]; then
  uv venv --python 3.13 "$cache/venv"
fi
"$cache/venv/bin/python" -c "import pypdfium2" 2>/dev/null || \
  uv pip install --python "$cache/venv/bin/python" "pypdfium2==$PYPDFIUM2_VERSION"
"$cache/tools/qpdf/qpdf" --version | head -1
"$cache/venv/bin/python" -c "import PIL" 2>/dev/null || \
  uv pip install --python "$cache/venv/bin/python" "pillow==$PILLOW_VERSION"
"$cache/venv/bin/python" -c "import zxingcpp" 2>/dev/null || {
  if [ "$(uname -s)-$(uname -m)" = "Linux-x86_64" ]; then
    echo "zxing-cpp==$ZXING_CPP_VERSION --hash=sha256:$ZXING_CPP_WHEEL_SHA256" > "$cache/downloads/zxing-requirements.txt"
    uv pip install --python "$cache/venv/bin/python" --require-hashes --only-binary :all: -r "$cache/downloads/zxing-requirements.txt"
  else
    uv pip install --python "$cache/venv/bin/python" "zxing-cpp==$ZXING_CPP_VERSION"
  fi
}
"$cache/venv/bin/python" -c "import fontTools" 2>/dev/null || \
  uv pip install --python "$cache/venv/bin/python" "fonttools==4.55.3"
"$cache/venv/bin/python" -c "import uharfbuzz" 2>/dev/null || \
  uv pip install --python "$cache/venv/bin/python" "uharfbuzz==$UHARFBUZZ_VERSION"
"$cache/venv/bin/python" -c "import pypdfium2; print('pypdfium2', pypdfium2.version.PYPDFIUM_INFO)"
"$cache/tools/verapdf/verapdf" --version | head -1
"$cache/venv/bin/python" -c "import importlib.metadata as m; print('zxing-cpp', m.version('zxing-cpp'))"
