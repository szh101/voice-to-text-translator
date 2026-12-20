// Voice Chat Translator.app: starts the Python program (main.py) as a child process.
//
// The window itself is drawn by Python. This launcher exists so macOS has a real app to
// attach permissions to:
//   - microphone: a child process uses the permission of the app that started it
//   - sending keystrokes (the automatic paste): the launcher asks for it when it starts and
//     presses the keys itself when Python asks it to, so the app the user approves in
//     System Settings is this one, by name, and not "Python".
//
// Python talks to the launcher over its standard output and input: a line starting with
// the marker below is a request (JSON), and the launcher answers with one line.

import Cocoa
import ApplicationServices

let requestMark = "\u{1e}VCT "
let settingsPane = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"

final class AppDelegate: NSObject, NSApplicationDelegate {
    private var child: Process?
    private var replies: FileHandle?
    private var log: FileHandle?
    private var pending = Data()

    func applicationDidFinishLaunching(_ notification: Notification) {
        guard let root = Bundle.main.object(forInfoDictionaryKey: "TranslatorRoot") as? String else {
            fail("这个 App 没有记录程序所在的文件夹，请重新运行 install.sh。")
        }
        let python = root + "/.venv/bin/python"
        let script = root + "/main.py"
        guard FileManager.default.isExecutableFile(atPath: python),
              FileManager.default.fileExists(atPath: script) else {
            fail("找不到程序文件：\n\(root)\n\n文件夹被移动或删除了的话，请在新位置重新运行 install.sh。")
        }

        askForKeystrokePermission()

        let process = Process()
        process.executableURL = URL(fileURLWithPath: python)
        process.arguments = [script] + CommandLine.arguments.dropFirst()
        process.currentDirectoryURL = URL(fileURLWithPath: root)

        // Apps opened from Finder get a bare PATH; the claude command usually lives in one of these.
        var environment = ProcessInfo.processInfo.environment
        let home = NSHomeDirectory()
        let extra = ["\(home)/.local/bin", "\(home)/.claude/local", "/opt/homebrew/bin", "/usr/local/bin"]
        environment["PATH"] = (extra + [environment["PATH"] ?? "/usr/bin:/bin"]).joined(separator: ":")
        environment["PYTHONIOENCODING"] = "utf-8"
        environment["VCT_LAUNCHER"] = "1"
        process.environment = environment

        // Anything else Python prints (including a crash) goes to launcher.log next to main.py.
        let logPath = root + "/launcher.log"
        FileManager.default.createFile(atPath: logPath, contents: nil)
        log = FileHandle(forWritingAtPath: logPath)
        if let log = log { process.standardError = log }

        let output = Pipe()
        let input = Pipe()
        process.standardOutput = output
        process.standardInput = input
        replies = input.fileHandleForWriting
        output.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            guard !data.isEmpty else { handle.readabilityHandler = nil; return }
            DispatchQueue.main.async { self?.receive(data) }
        }

        process.terminationHandler = { _ in
            DispatchQueue.main.async { NSApp.terminate(nil) }
        }
        do {
            try process.run()
        } catch {
            fail("启动失败：\(error.localizedDescription)")
        }
        child = process
    }

    // MARK: Permission to send keystrokes

    /// Explain why, then let macOS add this app to its list and open the right settings page.
    /// Declining is fine: the translation is then left on the clipboard.
    private func askForKeystrokePermission() {
        guard !CGPreflightPostEventAccess(),
              !UserDefaults.standard.bool(forKey: "skipKeystrokePrompt") else { return }

        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
        let alert = NSAlert()
        alert.messageText = "允许 Voice Chat Translator 替你按 ⌘V？"
        alert.informativeText = """
            要把译文自动粘贴进聊天框，需要你在系统设置里允许一次。

            点“打开系统设置”，然后在 隐私与安全性 › System & App Protection Override（旧版 macOS 里叫“辅助功能”）\
            的列表里打开 Voice Chat Translator 的开关。列表里没有的话，点“+”添加这个 App。打开后马上生效，不用重启。

            不允许也能用：译文会放在剪贴板里，自己按 ⌘V 粘贴。
            """
        alert.addButton(withTitle: "打开系统设置")
        alert.addButton(withTitle: "以后再说")
        alert.addButton(withTitle: "不再提醒")
        let choice = alert.runModal()
        NSApp.setActivationPolicy(.accessory)

        switch choice {
        case .alertFirstButtonReturn:
            // Asking with the prompt option is what makes macOS list this app (switched off) for the user.
            let options = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary
            _ = AXIsProcessTrustedWithOptions(options)
            _ = CGRequestPostEventAccess()
            if let url = URL(string: settingsPane) { NSWorkspace.shared.open(url) }
        case .alertThirdButtonReturn:
            UserDefaults.standard.set(true, forKey: "skipKeystrokePrompt")
        default:
            break
        }
    }

    // MARK: Requests from Python

    private func receive(_ data: Data) {
        pending.append(data)
        while let newline = pending.firstIndex(of: 0x0A) {
            let lineData = pending.subdata(in: pending.startIndex..<newline)
            pending.removeSubrange(pending.startIndex...newline)
            let line = String(decoding: lineData, as: UTF8.self)
            if line.hasPrefix(requestMark) {
                reply(handle(String(line.dropFirst(requestMark.count))))
            } else {
                log?.write(lineData + Data([0x0A]))
            }
        }
    }

    private func reply(_ text: String) {
        try? replies?.write(contentsOf: Data((text + "\n").utf8))
    }

    private func handle(_ json: String) -> String {
        guard let object = try? JSONSerialization.jsonObject(with: Data(json.utf8)) as? [String: Any],
              let op = object["op"] as? String else { return "bad" }
        switch op {
        case "canpost":
            return CGPreflightPostEventAccess() ? "1" : "0"
        case "key":
            guard CGPreflightPostEventAccess() else { return "denied" }
            guard let code = object["code"] as? Int, let down = object["down"] as? Bool,
                  let event = CGEvent(keyboardEventSource: nil, virtualKey: CGKeyCode(code), keyDown: down)
            else { return "bad" }
            if let text = object["text"] as? String {
                let units = Array(text.utf16)
                event.keyboardSetUnicodeString(stringLength: units.count, unicodeString: units)
            }
            event.flags = CGEventFlags(rawValue: UInt64(object["flags"] as? Int ?? 0))
            event.post(tap: .cghidEventTap)
            return "ok"
        default:
            return "bad"
        }
    }

    // MARK: App lifecycle

    // Opening the app again while it runs brings the existing window forward.
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if let child = child, child.isRunning {
            NSRunningApplication(processIdentifier: child.processIdentifier)?.activate(options: [.activateAllWindows])
        }
        return false
    }

    func applicationWillTerminate(_ notification: Notification) {
        if let child = child, child.isRunning { child.terminate() }
    }

    private func fail(_ message: String) -> Never {
        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
        let alert = NSAlert()
        alert.messageText = "Voice Chat Translator 无法启动"
        alert.informativeText = message
        alert.runModal()
        exit(1)
    }
}

let delegate = AppDelegate()
NSApplication.shared.delegate = delegate
NSApplication.shared.run()
