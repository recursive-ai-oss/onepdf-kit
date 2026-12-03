#!/bin/sh
# Recreates the pattern and exception files of this directory from the hyph-utf8 collection at a pinned commit
# (https://github.com/hyphenation/tex-hyphen). The files are copied unmodified; hyph-no.hyp.txt is the word list of the
# \hyphenation block of hyph-no.tex, one entry per line, and NOTICES.txt the leading comment of each source .tex file.
# nb and nn use the patterns of hyph-nb.pat.txt (identical to those of hyph-no.tex); no and nn have no pattern file of their own.
set -eu
COMMIT=5684c0f51c0b81133db2efbe60a408b4155a3ff5
base=https://raw.githubusercontent.com/hyphenation/tex-hyphen/$COMMIT/hyph-utf8/tex/generic/hyph-utf8/patterns
here=$(pwd)
out=${1:-.}
mkdir -p "$out"
for l in en-us en-gb de-1996 de-1901 de-ch-1901 fr es it nl pt pl da nb nn bg sk sl lt et uk gl la cy ga el-monoton; do
  [ "$l" = nn ] || curl -fsSL -o "$out/hyph-$l.pat.txt" "$base/txt/hyph-$l.pat.txt"
  curl -fsSL -o "$out/hyph-$l.hyp.txt" "$base/txt/hyph-$l.hyp.txt" 2>/dev/null || rm -f "$out/hyph-$l.hyp.txt"
done
# the \hyphenation block of the Norwegian file: the lines between the braces, without comments
curl -fsSL "$base/tex/hyph-no.tex" | awk '/^\\hyphenation\{/ {on=1; next} on && /^\}/ {exit} on && !/^%/ && NF {print}' > "$out/hyph-no.hyp.txt"
cd "$out" && sha256sum -c "$here/SHA256SUMS" >/dev/null && echo "all files match"
