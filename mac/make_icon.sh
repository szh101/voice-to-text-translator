#!/bin/zsh
# 用 make_icon.swift 画图标，生成 AppIcon.icns（build.sh 会把它放进 .app）。
set -euo pipefail
cd "$(dirname "$0")"

mkdir -p build
swift make_icon.swift build/icon_1024.png

SET="build/AppIcon.iconset"
rm -rf "$SET"
mkdir -p "$SET"
for s in 16 32 128 256 512; do
    sips -z $s $s build/icon_1024.png --out "$SET/icon_${s}x${s}.png" >/dev/null
    sips -z $((s * 2)) $((s * 2)) build/icon_1024.png --out "$SET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$SET" -o AppIcon.icns
echo "已生成 AppIcon.icns"
