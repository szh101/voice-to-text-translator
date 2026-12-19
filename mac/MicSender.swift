// MicSender — 把本机默认麦克风以 16 kHz / 单声道 / s16le 裸 PCM 通过 TCP 实时发到局域网里的接收端。
// 单文件，用 build.sh 编译并组装成 .app。

import SwiftUI
import AVFoundation
import Network
import CoreAudio

// MARK: - 日志（~/Library/Logs/MicSender.log，每次启动清空）

enum Log {
    private static let queue = DispatchQueue(label: "micsender.log")
    private static var handle: FileHandle?
    private static let stamp: DateFormatter = {
        let f = DateFormatter()
        f.dateFormat = "HH:mm:ss.SSS"
        return f
    }()

    static func start() {
        let url = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Logs/MicSender.log")
        FileManager.default.createFile(atPath: url.path, contents: nil)
        handle = try? FileHandle(forWritingTo: url)
    }

    static func write(_ text: String) {
        let now = Date()
        queue.async {
            let line = "\(stamp.string(from: now)) \(text)\n"
            handle?.write(line.data(using: .utf8)!)
        }
    }
}

// MARK: - 输出格式（接收端协议，固定）

let wireSampleRate: Double = 16_000
let wireFormat = AVAudioFormat(commonFormat: .pcmFormatInt16,
                               sampleRate: wireSampleRate,
                               channels: 1,
                               interleaved: true)!

// MARK: - 系统默认输入设备

enum InputDevice {
    static var defaultAddress = AudioObjectPropertyAddress(
        mSelector: kAudioHardwarePropertyDefaultInputDevice,
        mScope: kAudioObjectPropertyScopeGlobal,
        mElement: kAudioObjectPropertyElementMain)

    static func defaultID() -> AudioDeviceID? {
        var device = AudioDeviceID(0)
        var size = UInt32(MemoryLayout<AudioDeviceID>.size)
        var address = defaultAddress
        guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject),
                                         &address, 0, nil, &size, &device) == noErr,
              device != 0 else { return nil }
        return device
    }

    /// 按名字（包含匹配）找一个有输入通道的设备。只给 --input-device 测试参数用。
    static func find(named fragment: String) -> AudioDeviceID? {
        var address = AudioObjectPropertyAddress(
            mSelector: kAudioHardwarePropertyDevices,
            mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain)
        var size: UInt32 = 0
        let system = AudioObjectID(kAudioObjectSystemObject)
        guard AudioObjectGetPropertyDataSize(system, &address, 0, nil, &size) == noErr else { return nil }
        var devices = [AudioDeviceID](repeating: 0, count: Int(size) / MemoryLayout<AudioDeviceID>.size)
        guard AudioObjectGetPropertyData(system, &address, 0, nil, &size, &devices) == noErr else { return nil }
        return devices.first { device in
            var streams = AudioObjectPropertyAddress(
                mSelector: kAudioDevicePropertyStreams,
                mScope: kAudioObjectPropertyScopeInput,
                mElement: kAudioObjectPropertyElementMain)
            var streamSize: UInt32 = 0
            guard AudioObjectGetPropertyDataSize(device, &streams, 0, nil, &streamSize) == noErr,
                  streamSize > 0 else { return false }
            return name(of: device)?.localizedCaseInsensitiveContains(fragment) ?? false
        }
    }

    static func name(of device: AudioDeviceID) -> String? {
        var nameAddress = AudioObjectPropertyAddress(
            mSelector: kAudioObjectPropertyName,
            mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain)
        var name: Unmanaged<CFString>?
        var nameSize = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
        guard AudioObjectGetPropertyData(device, &nameAddress, 0, nil, &nameSize, &name) == noErr,
              let value = name?.takeRetainedValue() else { return nil }
        return value as String
    }
}

// MARK: - 采集 + 转换

struct CaptureError: LocalizedError {
    let message: String
    var errorDescription: String? { message }
}

/// 采集默认输入设备，转换成 wireFormat 后通过回调吐出。回调在 processQueue 上。
final class MicCapture {
    var onPCM: ((Data) -> Void)?
    var onLevel: ((Float) -> Void)?          // 0...1
    var onDeviceChange: (() -> Void)?        // 主线程

    private var engine: AVAudioEngine?
    private var configObserver: NSObjectProtocol?
    private var defaultDeviceListener: AudioObjectPropertyListenerBlock?
    private var loggedFirstBuffer = false
    private var statStart: CFAbsoluteTime = 0
    private var statFrames = 0
    private var deviceInUse: AudioDeviceID?
    private var formatInUse: AVAudioFormat?

    /// 测试用：`--input-device <名字片段>` 指定采集设备，不跟随系统默认输入。
    private let deviceOverride: String? = {
        let args = CommandLine.arguments
        guard let i = args.firstIndex(of: "--input-device"), i + 1 < args.count else { return nil }
        return args[i + 1]
    }()
    private let processQueue = DispatchQueue(label: "micsender.audio", qos: .userInteractive)

    // 引擎的启动/停止可能阻塞几秒（AirPods 切换通话模式时），所以都放在 engineQueue 上，不卡界面。
    private let engineQueue = DispatchQueue(label: "micsender.engine")

    /// 开始采集（先停掉旧的）。结果在主线程回调，成功时带设备描述。
    func start(completion: @escaping (Result<String, Error>) -> Void) {
        engineQueue.async {
            let result = Result { try self.startOnQueue() }
            DispatchQueue.main.async { completion(result) }
        }
    }

    func stop() {
        engineQueue.async { self.stopOnQueue() }
    }

    private func startOnQueue() throws -> String {
        stopOnQueue()

        let engine = AVAudioEngine()
        let input = engine.inputNode
        var device = InputDevice.defaultID()
        if let fragment = deviceOverride {
            guard var forced = InputDevice.find(named: fragment), let unit = input.audioUnit,
                  AudioUnitSetProperty(unit, kAudioOutputUnitProperty_CurrentDevice, kAudioUnitScope_Global, 0,
                                       &forced, UInt32(MemoryLayout<AudioDeviceID>.size)) == noErr else {
                throw CaptureError(message: "找不到输入设备“\(fragment)”")
            }
            device = forced
        }
        let inputFormat = input.outputFormat(forBus: 0)
        guard inputFormat.sampleRate > 0, inputFormat.channelCount > 0 else {
            throw CaptureError(message: "没有可用的输入设备")
        }
        guard let monoFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32,
                                             sampleRate: inputFormat.sampleRate,
                                             channels: 1,
                                             interleaved: false),
              let converter = AVAudioConverter(from: monoFormat, to: wireFormat) else {
            throw CaptureError(message: "无法为 \(Int(inputFormat.sampleRate)) Hz 建立转换器")
        }

        loggedFirstBuffer = false
        processQueue.async { self.statStart = 0 }
        // 不用 installTap：macOS 上 tap 固定每 100 ms 才给一次数据。
        // AVAudioSinkNode 按硬件 IO 周期（约 10 ms）回调，延迟低得多。
        // 回调在实时线程上，只拷贝一份数据，转换和发送放到 processQueue。
        let queue = processQueue
        let sink = AVAudioSinkNode { [weak self] _, frameCount, bufferList -> OSStatus in
            guard let copy = AVAudioPCMBuffer(pcmFormat: inputFormat, frameCapacity: frameCount) else { return noErr }
            copy.frameLength = frameCount
            let source = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: bufferList))
            let target = UnsafeMutableAudioBufferListPointer(copy.mutableAudioBufferList)
            for i in 0..<min(source.count, target.count) {
                guard let from = source[i].mData, let to = target[i].mData else { continue }
                memcpy(to, from, Int(min(source[i].mDataByteSize, target[i].mDataByteSize)))
            }
            queue.async { self?.process(copy, monoFormat: monoFormat, converter: converter) }
            return noErr
        }
        engine.attach(sink)
        engine.connect(input, to: sink, format: inputFormat)
        engine.prepare()
        do {
            try engine.start()
        } catch {
            throw CaptureError(message: "启动采集失败：\(error.localizedDescription)")
        }
        self.engine = engine
        deviceInUse = device
        formatInUse = inputFormat

        // 设备格式变化或设备消失（例如 AirPods 切到通话模式、断开）。
        // 这个通知也会因为无关的变化（比如输出设备）而来；只有采集真的停了或格式变了才重启，
        // 否则会反复重启引擎，把蓝牙耳机来回切换模式。
        configObserver = NotificationCenter.default.addObserver(
            forName: .AVAudioEngineConfigurationChange, object: engine, queue: nil
        ) { [weak self] _ in
            self?.engineQueue.async {
                guard let self = self, let engine = self.engine else { return }
                let format = engine.inputNode.outputFormat(forBus: 0)
                if engine.isRunning, format == self.formatInUse {
                    Log.write("audio: configuration change ignored (still running, same format)")
                    return
                }
                Log.write("audio: configuration changed (running=\(engine.isRunning), \(Int(format.sampleRate)) Hz)")
                DispatchQueue.main.async { self.onDeviceChange?() }
            }
        }
        // 用户在系统设置里换了默认输入设备
        let listener: AudioObjectPropertyListenerBlock = { [weak self] _, _ in
            guard let self = self, self.deviceOverride == nil else { return }
            let current = InputDevice.defaultID()
            self.engineQueue.async {
                guard self.engine != nil, current != self.deviceInUse else { return }
                Log.write("audio: default input device changed")
                DispatchQueue.main.async { self.onDeviceChange?() }
            }
        }
        AudioObjectAddPropertyListenerBlock(AudioObjectID(kAudioObjectSystemObject),
                                            &InputDevice.defaultAddress, .main, listener)
        defaultDeviceListener = listener

        let name = device.flatMap(InputDevice.name(of:)) ?? "默认输入设备"
        let description = "\(name) · \(Int(inputFormat.sampleRate)) Hz · \(inputFormat.channelCount) 声道"
        Log.write("audio: started — \(description)")
        return description
    }

    private func stopOnQueue() {
        if let observer = configObserver {
            NotificationCenter.default.removeObserver(observer)
            configObserver = nil
        }
        if let listener = defaultDeviceListener {
            AudioObjectRemovePropertyListenerBlock(AudioObjectID(kAudioObjectSystemObject),
                                                   &InputDevice.defaultAddress, .main, listener)
            defaultDeviceListener = nil
        }
        if let engine = engine {
            engine.stop()
            self.engine = nil
            Log.write("audio: stopped")
        }
    }

    private func process(_ buffer: AVAudioPCMBuffer, monoFormat: AVAudioFormat, converter: AVAudioConverter) {
        let frames = Int(buffer.frameLength)
        guard frames > 0, let source = buffer.floatChannelData,
              let mono = AVAudioPCMBuffer(pcmFormat: monoFormat, frameCapacity: buffer.frameLength),
              let monoData = mono.floatChannelData?[0] else { return }

        if !loggedFirstBuffer {
            loggedFirstBuffer = true
            let ms = Double(frames) / buffer.format.sampleRate * 1000
            Log.write(String(format: "audio: capture buffer = %d frames (%.1f ms)", frames, ms))
        }

        // 每 5 秒记一次实际收到的音频量，用来确认采集没有丢数据。
        statFrames += frames
        let now = CFAbsoluteTimeGetCurrent()
        if statStart == 0 { statStart = now; statFrames = 0 }
        if now - statStart >= 5 {
            let expected = (now - statStart) * buffer.format.sampleRate
            Log.write(String(format: "audio: received %.0f%% of expected frames in last %.1f s",
                             Double(statFrames) / expected * 100, now - statStart))
            statStart = now
            statFrames = 0
        }

        // 混成单声道：1 声道直接拷贝，2 声道取平均，更多声道（声卡）只取第 1 路。
        mono.frameLength = buffer.frameLength
        if buffer.format.channelCount == 2 {
            let left = source[0], right = source[1]
            for i in 0..<frames { monoData[i] = (left[i] + right[i]) * 0.5 }
        } else {
            monoData.update(from: source[0], count: frames)
        }

        let ratio = wireSampleRate / monoFormat.sampleRate
        let capacity = AVAudioFrameCount(Double(frames) * ratio) + 64
        guard let output = AVAudioPCMBuffer(pcmFormat: wireFormat, frameCapacity: capacity) else { return }

        var fed = false
        var error: NSError?
        let status = converter.convert(to: output, error: &error) { _, inputStatus in
            if fed {
                inputStatus.pointee = .noDataNow
                return nil
            }
            fed = true
            inputStatus.pointee = .haveData
            return mono
        }
        let count = Int(output.frameLength)
        guard status != .error, count > 0, let samples = output.int16ChannelData?[0] else { return }

        var peak: Int32 = 0
        for i in 0..<count { peak = max(peak, abs(Int32(samples[i]))) }
        // -60 dBFS...0 dBFS 映射到 0...1
        let db = 20 * log10(max(Float(peak) / 32768, 0.000_001))
        onLevel?(min(max((db + 60) / 60, 0), 1))

        // Apple Silicon / Intel 都是小端，内存里的 Int16 就是 s16le。
        onPCM?(Data(bytes: samples, count: count * MemoryLayout<Int16>.size))
    }
}

// MARK: - TCP 发送

/// 线程安全的发送端。网络卡住时丢弃新数据而不是越攒越多，保证恢复后延迟不变大。
final class PCMSender {
    private let lock = NSLock()
    private var connection: NWConnection?
    private var generation = 0
    private var pendingBytes = 0
    private var droppedChunks = 0
    private let maxPendingBytes = 16_000     // 0.5 秒音频

    func attach(_ connection: NWConnection?) {
        lock.lock()
        self.connection = connection
        generation += 1
        pendingBytes = 0
        droppedChunks = 0
        lock.unlock()
    }

    func send(_ data: Data) {
        lock.lock()
        guard let connection = connection else { lock.unlock(); return }
        if pendingBytes + data.count > maxPendingBytes {
            droppedChunks += 1
            if droppedChunks == 1 || droppedChunks % 100 == 0 {
                Log.write("net: send queue full, dropped \(droppedChunks) chunks")
            }
            lock.unlock()
            return
        }
        pendingBytes += data.count
        let sentGeneration = generation
        lock.unlock()

        connection.send(content: data, completion: .contentProcessed { [weak self] _ in
            guard let self = self else { return }
            self.lock.lock()
            if self.generation == sentGeneration { self.pendingBytes -= data.count }
            self.lock.unlock()
        })
    }
}

// MARK: - 控制器

final class Controller: ObservableObject {
    enum Phase { case idle, connecting, connected }

    @Published var phase: Phase = .idle
    @Published var active = false            // 用户按下了“连接”
    @Published var status = "未连接"
    @Published var micInfo = ""
    @Published var level: Float = 0

    private let capture = MicCapture()
    private let sender = PCMSender()
    private let netQueue = DispatchQueue(label: "micsender.net")
    private var connection: NWConnection?
    private var host = ""
    private var port: UInt16 = 0
    private var retryWork: DispatchWorkItem?
    private var captureRestartWork: DispatchWorkItem?
    private let retryDelay: TimeInterval = 2

    init() {
        capture.onPCM = { [sender] data in sender.send(data) }
        capture.onLevel = { [weak self] value in
            DispatchQueue.main.async {
                guard let self = self, self.active else { return }
                // 快起慢落，条子看起来更稳
                self.level = max(value, self.level * 0.85)
            }
        }
        capture.onDeviceChange = { [weak self] in self?.restartCapture(after: 0.5) }
    }

    // MARK: 用户操作

    func connect(host rawHost: String, port rawPort: String) {
        let host = rawHost.trimmingCharacters(in: .whitespaces)
        guard !host.isEmpty else { status = "请填写 IP 地址"; return }
        guard let port = UInt16(rawPort.trimmingCharacters(in: .whitespaces)), port > 0 else {
            status = "端口必须是 1–65535 的数字"
            return
        }
        self.host = host
        self.port = port
        active = true
        phase = .connecting
        status = "正在请求麦克风权限…"

        AVCaptureDevice.requestAccess(for: .audio) { [weak self] granted in
            DispatchQueue.main.async {
                guard let self = self, self.active else { return }
                Log.write("mic permission granted = \(granted)")
                guard granted else {
                    self.disconnect(message: "没有麦克风权限：请在 系统设置 › 隐私与安全性 › 麦克风 里打开 MicSender")
                    return
                }
                self.startConnection()
                self.startCapture()
            }
        }
    }

    func disconnect(message: String = "未连接") {
        Log.write("disconnect: \(message)")
        active = false
        retryWork?.cancel()
        captureRestartWork?.cancel()
        sender.attach(nil)
        connection?.cancel()
        connection = nil
        capture.stop()
        phase = .idle
        level = 0
        micInfo = ""
        status = message
    }

    // MARK: 采集

    private func startCapture() {
        capture.start { [weak self] result in
            guard let self = self else { return }
            guard self.active else { self.capture.stop(); return }   // 启动期间用户已点了断开
            switch result {
            case .success(let description):
                self.micInfo = "麦克风：" + description
            case .failure(let error):
                self.micInfo = "麦克风：\(error.localizedDescription)，正在重试…"
                Log.write("audio: start failed — \(error.localizedDescription)")
                self.restartCapture(after: 1)
            }
        }
    }

    /// 设备变化时会连着来好几个通知，合并成一次重启。
    private func restartCapture(after delay: TimeInterval) {
        captureRestartWork?.cancel()
        guard active else { return }
        let work = DispatchWorkItem { [weak self] in
            guard let self = self, self.active else { return }
            self.level = 0
            self.startCapture()
        }
        captureRestartWork = work
        DispatchQueue.main.asyncAfter(deadline: .now() + delay, execute: work)
    }

    // MARK: 连接

    private func startConnection() {
        guard active, let nwPort = NWEndpoint.Port(rawValue: port) else { return }
        phase = .connecting
        // 重试期间保留上一次失败/断开的原因，不要被“正在连接”闪掉
        if !status.hasSuffix("重试…") { status = "正在连接 \(host):\(port)…" }

        let tcp = NWProtocolTCP.Options()
        tcp.noDelay = true
        tcp.connectionTimeout = 5
        tcp.enableKeepalive = true
        tcp.keepaliveIdle = 5
        tcp.keepaliveInterval = 2
        tcp.keepaliveCount = 3
        let parameters = NWParameters(tls: nil, tcp: tcp)

        let connection = NWConnection(host: NWEndpoint.Host(host), port: nwPort, using: parameters)
        self.connection = connection
        connection.stateUpdateHandler = { [weak self, weak connection] state in
            DispatchQueue.main.async {
                guard let self = self, let connection = connection, connection === self.connection else { return }
                self.handle(state, of: connection)
            }
        }
        Log.write("net: connecting to \(host):\(port)")
        connection.start(queue: netQueue)
    }

    private func handle(_ state: NWConnection.State, of connection: NWConnection) {
        switch state {
        case .ready:
            Log.write("net: connected")
            phase = .connected
            status = "已连接 \(host):\(port)"
            sender.attach(connection)
            watchForClose(connection)
        case .waiting(let error):
            failAndRetry(reason: describe(error, path: connection.currentPath))
        case .failed(let error):
            if phase == .connected {
                failAndRetry(reason: describe(error, path: nil), prefix: "连接已中断")
            } else {
                failAndRetry(reason: describe(error, path: connection.currentPath))
            }
        default:
            break
        }
    }

    /// 接收端从不发数据；读到 EOF 或出错就说明对方关了连接。
    private func watchForClose(_ connection: NWConnection) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 4096) { [weak self, weak connection] _, _, isComplete, error in
            guard let connection = connection else { return }
            if isComplete || error != nil {
                DispatchQueue.main.async {
                    guard let self = self, connection === self.connection, self.phase == .connected else { return }
                    self.failAndRetry(reason: nil, prefix: "对方已断开连接")
                }
            } else {
                self?.watchForClose(connection)
            }
        }
    }

    /// 连不上或连接断了：保持采集，过 retryDelay 秒自动重连，直到用户点“断开”。
    private func failAndRetry(reason: String?, prefix: String = "连接失败") {
        let summary = reason.map { "\(prefix)：\($0)" } ?? prefix
        Log.write("net: \(summary)")
        sender.attach(nil)
        connection?.cancel()
        connection = nil
        phase = .connecting
        status = "\(summary)，\(Int(retryDelay)) 秒后重试…"
        retryWork?.cancel()
        let work = DispatchWorkItem { [weak self] in self?.startConnection() }
        retryWork = work
        DispatchQueue.main.asyncAfter(deadline: .now() + retryDelay, execute: work)
    }

    private func describe(_ error: NWError, path: NWPath?) -> String {
        if #available(macOS 14.2, *), path?.unsatisfiedReason == .localNetworkDenied {
            return "系统拦截了本地网络访问（系统设置 › 隐私与安全性 › 本地网络 里打开 MicSender；如果开关已经是开的，关掉再打开一次）"
        }
        if case .posix(let code) = error {
            switch code {
            case .ECONNREFUSED: return "对方拒绝连接（接收端没在监听这个端口？）"
            case .ETIMEDOUT: return "连接超时（IP 不对或对方防火墙拦截？）"
            case .EHOSTUNREACH, .EHOSTDOWN: return "找不到这台主机（不在同一局域网，或本地网络权限未允许）"
            case .ENETUNREACH, .ENETDOWN: return "网络不可用"
            case .ECONNRESET, .EPIPE: return "对方重置了连接"
            default: break
            }
        }
        return error.localizedDescription
    }
}

// MARK: - 界面

struct LevelBar: View {
    let level: Float

    var body: some View {
        GeometryReader { geo in
            ZStack(alignment: .leading) {
                Capsule().fill(Color.primary.opacity(0.12))
                Capsule()
                    .fill(level > 0.92 ? Color.red : (level > 0.75 ? Color.yellow : Color.green))
                    .frame(width: max(0, geo.size.width * CGFloat(level)))
            }
        }
        .frame(height: 10)
        .animation(.linear(duration: 0.05), value: level)
    }
}

struct ContentView: View {
    @StateObject private var controller = Controller()
    @AppStorage("host") private var host = ""
    @AppStorage("port") private var port = "48555"

    private var dotColor: Color {
        switch controller.phase {
        case .idle: return .gray
        case .connecting: return .orange
        case .connected: return .green
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                TextField("IP 地址", text: $host)
                    .textFieldStyle(.roundedBorder)
                    .frame(minWidth: 150)
                Text(":")
                TextField("端口", text: $port)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 70)
            }
            .disabled(controller.active)

            HStack(spacing: 8) {
                Button(controller.active ? "断开" : "连接") {
                    if controller.active {
                        controller.disconnect()
                    } else {
                        controller.connect(host: host, port: port)
                    }
                }
                .keyboardShortcut(.defaultAction)

                Circle().fill(dotColor).frame(width: 10, height: 10)
                Text(controller.status)
                    .font(.callout)
                    .lineLimit(3)
                    .fixedSize(horizontal: false, vertical: true)
            }

            VStack(alignment: .leading, spacing: 4) {
                LevelBar(level: controller.level)
                Text(controller.micInfo.isEmpty ? "麦克风：未采集" : controller.micInfo)
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .lineLimit(1)
            }
        }
        .padding(16)
        .frame(width: 340)
        .onAppear {
            // 方便脚本/快捷方式启动后直接连：open -a MicSender --args --autoconnect
            if CommandLine.arguments.contains("--autoconnect") {
                controller.connect(host: host, port: port)
            }
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationWillFinishLaunching(_ notification: Notification) {
        Log.start()
        Log.write("MicSender launched")
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

@main
struct MicSenderApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate

    var body: some Scene {
        Window("MicSender", id: "main") {
            ContentView()
        }
        .windowResizability(.contentSize)
    }
}
