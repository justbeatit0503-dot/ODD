#!/usr/bin/env bash
# Fetch deck fonts from npm into <build>/fonts (works when only package registries are reachable).
# usage: bash setup_fonts.sh <build_dir>
set -e
B="$1"; mkdir -p "$B/fonts"; T=$(mktemp -d); cd "$T"
npm pack pretendard @fontsource/instrument-serif @fontsource/noto-serif-kr --silent >/dev/null
for t in *.tgz; do mkdir -p "${t%.tgz}"; tar xzf "$t" -C "${t%.tgz}"; done
cp pretendard-*/package/dist/web/variable/woff2/PretendardVariable.woff2 "$B/fonts/"
cp fontsource-instrument-serif-*/package/files/instrument-serif-latin-400-{normal,italic}.woff2 "$B/fonts/"
cp fontsource-noto-serif-kr-*/package/files/noto-serif-kr-{korean,latin}-{400,600}-normal.woff2 "$B/fonts/"
ls "$B/fonts"
