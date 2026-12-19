# Voice Chat Translator（Windows 端）

游戏聊天框里按热键 → 说中文（可夹英文）→ 再按一次 → 英文自动粘贴进聊天框。

## 安装

1. 安装 Python 3.10 以上，以及 [Claude Code](https://claude.com/claude-code)，并运行一次 `claude auth login` 登录。
2. 双击 `install.bat`。它会创建虚拟环境、安装依赖、下载语音识别模型（约 900 MB，只需一次），
   并在桌面创建 "Voice Chat Translator" 快捷方式。

## 使用

1. 打开桌面的 "Voice Chat Translator"，选好麦克风来源和游戏，点"启动"。
2. 游戏里打开聊天框，按热键（默认右 Alt）开始说话，再按一次结束。
3. 英文出现在聊天框里，检查后按回车发送。

窗口里可以设置：

| 项 | 说明 |
|---|---|
| 本机 IP / 端口 | 网络麦克风的发送端要连接的地址，端口默认 48555 |
| 麦克风 | "网络麦克风"接收另一台电脑传来的声音；"本机麦克风"用这台电脑的默认输入设备 |
| 游戏 | 通用 / 魔兽世界 / 最终幻想14 / 英雄联盟，决定翻译用哪套术语（见 `games.py`，可自行添加） |
| 热键 | 点一下按钮，然后直接按想用的键或组合键；也支持鼠标侧键 |
| 翻译模型 | 快速（haiku）/ 均衡（sonnet，默认）/ 最强（opus）。越强对冷门专有名词越准，也越慢、越耗 Claude 用量 |

命令行版：`run.bat`（`run.bat --test` 录 5 秒只打印结果，`run.bat --devices` 列出麦克风）。

## 更多配置：config.json（首次运行自动生成）

| 项 | 说明 |
|---|---|
| `output_mode` | `paste` 自动 Ctrl+V；`clipboard` 只放剪贴板，自己按 Ctrl+V；`type` 模拟逐字输入 |
| `auto_enter` | `true` 则粘贴后自动回车发送 |
| `cancel_hotkey` | 可选，丢弃当前录音 |
| `min_peak` | 低于这个音量的录音视为没说话，直接忽略 |
| `stt_backend` | `sensevoice` 本地 CPU 模型（不占显卡）；`api` 云端识别；`whisper` 本地 Whisper（需另装 `faster-whisper`） |
| `api_base` / `api_model` / `api_key` | 云端识别用，任何 OpenAI 兼容的 `/audio/transcriptions` 接口；key 也可以放在环境变量 `STT_API_KEY` |
| `extra_prompt` | 给翻译的额外背景，如 `I main healer.` |
| `keep_mic_open` | 本机麦克风常开（不录音时不保存数据），避免吞掉第一个字 |

## 注意

- 游戏以管理员身份运行时热键可能收不到，需要以管理员身份运行本程序。
- 带内核反作弊的游戏对模拟按键的态度无法保证；想零风险就把 `output_mode` 设为 `clipboard`。
- 网络麦克风的音频在局域网内不加密，只在可信网络里用。
- 运行日志在 `app.log`，最近一次录音在 `last_recording.wav`，排查问题时有用。
