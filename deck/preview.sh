#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p preview
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
libreoffice -env:UserInstallation="file://$tmp/profile" --headless --convert-to pdf --outdir "$tmp" AU-Voice-Assist.pptx
pdftoppm -png -scale-to 1600 "$tmp/AU-Voice-Assist.pdf" preview/slide
