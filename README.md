# voice-to-text-translator

Speak Chinese (mixed with English is fine) and get natural gamer English pasted into your game chat box.
Built for playing on a Windows PC, including when you stream it to another computer with Moonlight/Sunshine
and want to use that computer's microphone.

在游戏聊天框里按一下热键，说中文（可以夹英文），再按一下，英文就自动粘贴进聊天框。
支持从另一台电脑（例如用 Moonlight 串流的 Mac）把麦克风声音通过局域网传过来。

```
microphone ──► speech recognition ──► Claude Code (translation) ──► Ctrl+V into the chat box
 (local, or          (SenseVoice,           (persistent `claude -p`
 over the LAN)        runs on CPU)            process, ~0.5 s)
```

## Parts

| Folder | What it is |
|---|---|
| [`windows/`](windows/) | The translator app that runs on the gaming PC (Python, window UI) |
| [`mac/`](mac/) | MicSender, a small macOS app that sends a Mac's microphone to the PC (Swift) |
| [`windows-sender/`](windows-sender/) | MicSender for Windows, the same thing for when the other computer is a Windows PC (Python) |
| [`mac-translator/`](mac-translator/) | The same translator app for macOS: runs the code in `windows/` with macOS hotkeys, paste and a launcher app |

## Network microphone protocol

The Windows app listens on a TCP port (default `48555`). A sender connects and streams raw audio:

- 16 000 Hz, mono, signed 16-bit little-endian PCM (`s16le`), no header, no framing
- the receiver never sends anything back; closing the connection ends the stream

Any tool that can produce that stream works as a sender, for example:

```
ffmpeg -f avfoundation -i ":default" -ac 1 -ar 16000 -f s16le tcp://<PC-IP>:48555
```

The audio is not encrypted. Use it on a network you trust.

## Requirements

- Windows 10/11, Python 3.10+
- [Claude Code](https://claude.com/claude-code) installed and signed in (`claude auth login`)
