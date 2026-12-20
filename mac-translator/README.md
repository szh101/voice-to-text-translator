# Voice Chat Translator（Mac 版）

和 [Windows 版](../windows/)是同一个程序：按热键 → 说中文（可夹英文）→ 再按一次 → 英文自动粘贴到当前的输入框。
在 Mac 上直接玩游戏或聊天时用它；用 Moonlight 串流玩 Windows 上的游戏时，用 [MicSender](../mac/) 配 Windows 版。

它不是另写的一份：识别、翻译、游戏术语和窗口界面直接运行 `../windows` 里的代码，这个文件夹只补上
macOS 才需要的几样东西（[`shims/`](shims/) 里的热键、按键发送和提示音，以及一个启动 App）。
所以 Windows 版更新后，Mac 版同步更新；`windows/` 文件夹不能删。

## 安装

需要 macOS 13 以上、Python 3.10 以上、Xcode 命令行工具（`swiftc`），以及已登录的
[Claude Code](https://claude.com/claude-code)（`claude auth login`）。

```sh
./install.sh
```

它会建虚拟环境、装依赖、下载语音识别模型（约 900 MB，只需一次），并在桌面生成 `Voice Chat Translator.app`。
这个 App 记着本文件夹的位置；移动了文件夹就重新运行一次 `install.sh`。

## 第一次打开要给的权限

| 权限 | 用来做什么 | 不给会怎样 |
|---|---|---|
| 麦克风 | 录你说的话 | 录到的全是静音 |
| 替你按键（可选） | 按 ⌘V 把译文粘贴出去 | 译文留在剪贴板里，自己按 ⌘V |

麦克风权限由系统在第一次录音时询问。

按键权限由 App 自己引导：打开时如果还没有这个权限，它会弹出说明，点“打开系统设置”就会向系统登记自己并跳到对应的设置页，
把 Voice Chat Translator 的开关打开即可（列表里没有时点“+”把桌面上的 App 加进去）。
不想给就点“以后再说”或“不再提醒”，其他功能照常使用。
授权后如果日志仍提示没有权限，点“停止”再点“启动”。

**授权前请看清楚它的范围。** macOS 27.3 起，这个权限叫 System & App Protection Override（之前叫“辅助功能”），
系统会要求你逐项确认：读取和修改所有 App 的数据、以你的身份浏览网站、控制整台 Mac、看到你输入的所有内容。
本程序只用它发送 ⌘V、回车和译文字符，但系统没有更小的授权可选。
权限是给 `Voice Chat Translator.app` 的，而它运行的是本文件夹里的代码，所以只在你信任这份代码时才打开。

在终端里直接运行 `main.py` 用的是终端的权限，不是这个 App 的。

## 使用

和 Windows 版一样：打开 App，选麦克风来源、游戏和翻译模型，点“启动”，在输入框里按热键（默认右 Option）说话，再按一次结束。

和 Windows 版不同的地方：

- 粘贴用 ⌘V。配置里写的 `ctrl`、`alt`、`win` 在 Mac 上分别是 Control、Option、Command。
- `config.json`、`app.log`、`last_recording.wav` 和语音模型都在本文件夹里，和 Windows 版互不影响。配置项见 [Windows 版的说明](../windows/README.md)。
- 命令行版：`.venv/bin/python main.py --cli`（加 `--test` 录 5 秒只打印结果，`--devices` 列出麦克风）。
- 启动失败时看本文件夹里的 `launcher.log` 和 `gui_error.log`。

## 注意

- **蓝牙耳机当麦克风会降低耳机音质。** 默认 `keep_mic_open` 是开的，程序启动后麦克风一直开着；用 AirPods 做输入时，
  耳机会一直停在通话模式，听到的声音明显变差。想保持音质，换一个麦克风做输入，或把 `keep_mic_open` 设为 `false`
  （代价是每次按热键后麦克风要过一会儿才开始录）。
- **合盖时内置麦克风没有声音。** MacBook 合上盖子外接显示器使用时，系统会关掉内置麦克风。
- 启动后换了系统默认输入设备，要点“停止”再“启动”才会用新设备。
