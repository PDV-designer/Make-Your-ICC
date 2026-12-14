#!/usr/bin/env bash
# Download the built upstream bundles from a GitHub release of the fork and unpack
# them into bundles/<tag>/ with the same layout as an ICCPlus checkout:
#   bundles/<tag>/index.html, js/, css/, fonts/   the creator (editor)
#   bundles/<tag>/Viewer/                          the web viewer
#   bundles/<tag>/LocalViewer/                     the local viewer
# bundles/ is gitignored. Usage, from tools/icc-harness:
#   ./fetch_bundles.sh                 # defaults to upstream-v2.11.4
#   ./fetch_bundles.sh <release-tag>
# Needs gh authenticated for PDV-designer. If that is not the active gh account, run
#   GH_TOKEN=$(gh auth token --user PDV-designer) ./fetch_bundles.sh
set -euo pipefail
tag="${1:-upstream-v2.11.4}"
repo="PDV-designer/Make-Your-ICC"
here="$(cd "$(dirname "$0")" && pwd)"
dl="$here/bundles/.download/$tag"
out="$here/bundles/$tag"
rm -rf "$dl" "$out"
mkdir -p "$dl" "$out"
gh release download "$tag" -R "$repo" -D "$dl" \
  -p 'iccplus-creator-web-*.tar.gz' \
  -p 'iccplus-viewer-web-*.tar.gz' \
  -p 'iccplus-viewer-local-*.tar.gz'
for f in "$dl"/*.tar.gz; do
  tar xzf "$f" -C "$out" --no-same-owner
done
echo "unpacked $tag into $out"
