#!/bin/zsh
# 编译 MicSender.swift，组装 .app，签名，安装到桌面。
set -euo pipefail
cd "$(dirname "$0")"

APP="build/MicSender.app"
DEST="$HOME/Desktop/MicSender.app"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS"
cp Info.plist "$APP/Contents/Info.plist"
mkdir -p "$APP/Contents/Resources"
cp AppIcon.icns "$APP/Contents/Resources/AppIcon.icns"

swiftc -O -swift-version 5 -parse-as-library \
    -target "$(uname -m)-apple-macos13.0" \
    MicSender.swift -o "$APP/Contents/MacOS/MicSender"

# 用固定的开发证书签名：重新编译后签名身份不变，麦克风和本地网络授权不会丢。
# 没有证书的机器可以用 SIGN_ID=- ./build.sh 退回 ad-hoc 签名（每次编译后要重新授权）。
codesign --force --sign "${SIGN_ID:-Apple Development}" "$APP"
codesign --verify --verbose=2 "$APP"

# 正在运行就先退出，再替换
pkill -x MicSender 2>/dev/null || true
mkdir -p "$HOME/Desktop"
rm -rf "$DEST"
cp -R "$APP" "$DEST"
echo "已安装：$DEST"
