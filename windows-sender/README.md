# MicSender（Windows 端）

把这台 Windows 电脑的麦克风声音实时发到局域网里运行 Voice Chat Translator 的那台电脑。
用 Moonlight 从这台电脑串流玩另一台电脑上的游戏时，Moonlight 不传麦克风，这个小程序补上这一段。
功能和 [Mac 端的 MicSender](../mac/) 相同。

## 安装

需要 Windows 10/11 和 Python 3.10 以上。只需要这个文件夹，不需要仓库里的其他部分。

双击 `install.bat`：它会创建虚拟环境、安装依赖（sounddevice、numpy、pywebview），并在桌面生成 “MicSender” 快捷方式。

## 使用

1. 在接收端打开 Voice Chat Translator，麦克风选“网络”，记下那一行显示的地址和端口。
2. 打开 MicSender，填接收端的 IP 和端口（会记住），选麦克风，点上方的圆形按钮连接。
3. 状态变成“已连接”、说话时按钮周围的光晕和下面的音量条在动，就是在发送了。再点一次断开，麦克风随即释放。

连不上或对方断开时，窗口里会显示原因，并每 2 秒自动重连，直到手动断开。

启动后直接连接：给快捷方式的参数加上 `--autoconnect`（`pythonw.exe sender.py --autoconnect`）。

## 注意

- **麦克风列表在启动时读取一次。** 中途插上新的麦克风，需要重开 MicSender 才会出现在列表里；
  选“系统默认”时用的是连接那一刻的默认输入设备。
- **蓝牙耳机当麦克风会降低耳机音质。** 蓝牙耳机的麦克风一旦被使用，耳机会切到通话模式，听到的游戏声音会变差。
- **第一次连接可能被防火墙拦住。** 接收端那台电脑需要允许 Voice Chat Translator（Python）接收入站连接。
- 音频在局域网里不加密，只在可信网络里用。
- 设置保存在本文件夹的 `config.json`，运行日志在 `sender.log`（每次启动清空）。

## 发送的格式

见[仓库首页的协议说明](../README.md#network-microphone-protocol)：16 000 Hz、单声道、`s16le` 裸 PCM，TCP 开 `TCP_NODELAY`。
每 10 ms 采一块；网络卡住时最多缓存 0.5 秒，之后丢弃新数据而不是排队，恢复后延迟不会变大。
