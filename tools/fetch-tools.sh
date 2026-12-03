#!/bin/sh
# Installs the pinned witness tools user-locally. Safe to rerun.
#   KIT_CACHE   where tools and the Python venv go (default: <kit>/out/cache)
# qpdf is the structure witness (--json, --show-object, --raw-stream-data, --check);
# pypdfium2 is the second witness where qpdf and a generator disagree.
# veraPDF (needs a Java runtime on the PATH) judges PDF/A and PDF/UA output; it is skipped with a note when Java is missing.
set -eu
QPDF_VERSION=12.4.2
VERAPDF_VERSION=1.28.2
VERAPDF_SHA256=d1693a5f0bf0997180f6d97e8a5568b0cf39e27eee338d439c8adb58435c1e89
PYPDFIUM2_VERSION=5.9.0
PILLOW_VERSION=11.3.0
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
"$cache/venv/bin/python" -c "import pypdfium2; print('pypdfium2', pypdfium2.version.PYPDFIUM_INFO)"

if [ ! -x "$cache/tools/verapdf/verapdf" ]; then
  if command -v java >/dev/null 2>&1; then
    zip="$cache/downloads/verapdf-greenfield-$VERAPDF_VERSION-installer.zip"
    [ -f "$zip" ] || curl -fsSL -o "$zip" \
      "https://software.verapdf.org/rel/${VERAPDF_VERSION%.*}/verapdf-greenfield-$VERAPDF_VERSION-installer.zip"
    echo "$VERAPDF_SHA256  $zip" | sha256sum -c - >/dev/null
    work="$cache/downloads/verapdf-installer"
    rm -rf "$work"; mkdir -p "$work"
    python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$zip" "$work"
    jar=$(ls "$work"/*/verapdf-izpack-installer-*.jar | head -1)
    cat > "$work/auto.xml" <<XML
<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<AutomatedInstallation langpack="eng">
<com.izforge.izpack.panels.htmlhello.HTMLHelloPanel id="welcome"/>
<com.izforge.izpack.panels.target.TargetPanel id="install_dir">
<installpath>$cache/tools/verapdf</installpath>
</com.izforge.izpack.panels.target.TargetPanel>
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
    java -DINSTALL_PATH="$cache/tools/verapdf" -jar "$jar" "$work/auto.xml" >/dev/null
    rm -rf "$work"
  else
    echo "veraPDF: NOT INSTALLED (needs a Java runtime on the PATH); the pdfa and convert suites fail without it"
  fi
fi
[ ! -x "$cache/tools/verapdf/verapdf" ] || "$cache/tools/verapdf/verapdf" --version | head -1
