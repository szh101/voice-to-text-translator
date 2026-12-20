#!/bin/zsh
# 安装 Voice Chat Translator 的 Mac 版：建虚拟环境、装依赖、下载语音模型、
# 生成带权限声明的 App 并放到桌面。可以重复运行；已完成的步骤会跳过。
# ./install.sh --no-model 先不下载语音模型。
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"

echo "[1/4] 虚拟环境和依赖…"
if [[ ! -x .venv/bin/python ]]; then
    PY=""
    for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
        if command -v $candidate >/dev/null; then PY=$candidate; break; fi
    done
    [[ -n "$PY" ]] || { echo "没有找到 Python 3.10 以上，请先安装（例如 brew install python@3.13）"; exit 1; }
    $PY -m venv .venv
fi
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r requirements.txt

if [[ -f models/sensevoice/model.onnx || -f models/sensevoice/model.int8.onnx ]]; then
    echo "[2/4] 语音模型已存在。"
elif [[ "${1:-}" == "--no-model" ]]; then
    echo "[2/4] 跳过语音模型（--no-model）。之后运行 .venv/bin/python setup_models.py 下载。"
else
    echo "[2/4] 下载语音模型（约 900 MB，只需一次）…"
    .venv/bin/python setup_models.py
fi

echo "[3/4] 生成 App…"
APP="build/Voice Chat Translator.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
sed "s|__ROOT__|$ROOT|" Info.plist > "$APP/Contents/Info.plist"
swiftc -O -swift-version 5 -target "$(uname -m)-apple-macos13.0" \
    Launcher.swift -o "$APP/Contents/MacOS/VoiceChatTranslator"

# 图标：和 Windows 版同一张图
SET="build/AppIcon.iconset"
rm -rf "$SET"
mkdir -p "$SET"
sips -z 1024 1024 ../windows/icon.png --out build/icon_1024.png >/dev/null
for s in 16 32 128 256 512; do
    sips -z $s $s build/icon_1024.png --out "$SET/icon_${s}x${s}.png" >/dev/null
    sips -z $((s * 2)) $((s * 2)) build/icon_1024.png --out "$SET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$SET" -o "$APP/Contents/Resources/AppIcon.icns"

# 用固定证书签名，重新安装后权限不会丢；没有证书时退回 ad-hoc（每次重装要重新授权）。
if [[ -z "${SIGN_ID:-}" ]]; then
    if security find-identity -v -p codesigning 2>/dev/null | grep -q "Apple Development"; then
        SIGN_ID="Apple Development"
    else
        SIGN_ID="-"
    fi
fi
codesign --force --sign "$SIGN_ID" "$APP"

echo "[4/4] 安装到桌面…"
DEST="$HOME/Desktop/Voice Chat Translator.app"
pkill -x VoiceChatTranslator 2>/dev/null || true
rm -rf "$DEST"
cp -R "$APP" "$DEST"
echo "完成。打开桌面上的 Voice Chat Translator。"
