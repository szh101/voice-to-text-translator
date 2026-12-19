# MicSender（Mac 端）

把这台 Mac 的麦克风声音实时发到局域网里运行 Voice Chat Translator 的 Windows 电脑。
用 Moonlight 从 Mac 串流玩 Windows 上的游戏时，Moonlight 不传麦克风，这个小 App 补上这一段。

Swift 原生实现（AVAudioEngine + AVAudioConverter + Network framework），不依赖 ffmpeg 或第三方库。
做成独立 App 是因为它需要自己申请麦克风和本地网络权限；在终端里跑 ffmpeg 时，终端拿不到麦克风权限，发过去的全是静音。

## 编译安装

需要 macOS 13 以上和 Xcode（或命令行工具里的 `swiftc`）。

```sh
./build.sh
```

它会编译 `MicSender.swift`，组装 `MicSender.app`，签名，并安装到桌面。

- 默认用钥匙串里的 `Apple Development` 证书签名，这样重新编译后麦克风和本地网络授权不会丢。
- 没有证书时用 `SIGN_ID=- ./build.sh` 做 ad-hoc 签名。这种签名每次编译都会变，编译后要重新授权；
  如果 系统设置 › 隐私与安全性 › 本地网络 里的开关已经是开的但仍然连不上，把开关关掉再打开一次。

图标由 `make_icon.swift` 画出来，改了以后运行 `./make_icon.sh` 重新生成 `AppIcon.icns`。

## 使用

1. 在 Windows 端打开 Voice Chat Translator，麦克风选“网络麦克风”，记下窗口里显示的本机 IP 和端口。
2. 在 系统设置 › 声音 › 输入 里选好要用的麦克风。
3. 打开 MicSender，填 IP 和端口（会记住），点“连接”。第一次会弹出麦克风和本地网络的授权。
4. 状态变成“已连接”、说话时音量条在跳，就是在发送了。点“断开”会停止采集，麦克风指示灯熄灭。

连不上或对方断开时，窗口里会显示原因，并每 2 秒自动重连，直到点“断开”。
输入设备中途变化（耳机连上、断开、在系统设置里换设备）时会自动切换到新的默认输入设备。

启动后直接连接：`open -a MicSender --args --autoconnect`。

## 注意

- **蓝牙耳机当麦克风会降低耳机音质。** AirPods 等蓝牙耳机的麦克风一旦被使用，耳机会整体切到通话模式，
  听到的游戏声音会明显变差。这是蓝牙的限制；想保持音质，用另一个麦克风做输入。
- **合盖时内置麦克风没有声音。** MacBook 合上盖子外接显示器使用时，系统会关掉内置麦克风，采到的全是静音。
- 音频在局域网里不加密，只在可信网络里用。
- 运行日志在 `~/Library/Logs/MicSender.log`（每次启动清空），里面有采集设备、连接状态和每 5 秒一条的采集统计。

## 发送的格式

见[仓库首页的协议说明](../README.md#network-microphone-protocol)：16 000 Hz、单声道、`s16le` 裸 PCM，TCP 开 `noDelay`。
采集按硬件 IO 周期（约 10 ms）取数据；网络卡住时丢弃新数据而不是排队，恢复后延迟不会变大。
