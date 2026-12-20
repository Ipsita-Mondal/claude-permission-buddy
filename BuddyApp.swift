// PermissionBuddy: always-on-top transparent overlay that hosts the buddy, plus a menu bar icon.
// Watches ~/.claude/permission-buddy/trigger.json (written by the Claude Code hooks):
//   event "permission"   -> wake + speak the alert line
//   event "reminder"     -> keep running, speak a short nudge
//   event "request"      -> show the Allow/Deny card for requests/<id>.json (permission-request.py)
//   event "request_done" -> the hook stopped waiting: hide the card
//   event "clear"        -> go back to sleep
// The overlay ignores the mouse except over the card and the listening pill.
// Control-Shift-A (or the menu) starts push-to-talk: you speak, ask.py answers in character.
import AVFoundation
import Carbon
import Cocoa
import Speech
import WebKit

/// Takes the first click even though the panel never becomes the active window.
final class ClickableWebView: WKWebView {
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
}

final class BuddyAppDelegate: NSObject, NSApplicationDelegate, WKScriptMessageHandler {
    private var overlayWindow: NSPanel!
    private var webView: ClickableWebView!
    private var pickerWindow: NSWindow?
    private var pickerWebView: WKWebView?
    private var statusItem: NSStatusItem!
    private var hotKeyReference: EventHotKeyRef?

    private var lastHandledTriggerText = ""
    private var interactiveRects: [CGRect] = []     // page coordinates (top-left origin)
    private var activeRequestId: String?
    private var lastRequestShownAt = Date.distantPast
    private var watchedPageFilesStamp = ""

    // push-to-talk
    private let speechRecognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-IN"))
    private let audioEngine = AVAudioEngine()
    private var recognitionRequest: SFSpeechAudioBufferRecognitionRequest?
    private var recognitionTask: SFSpeechRecognitionTask?
    private var isListening = false
    private var heardText = ""
    private var silenceTimer: Timer?
    private var listenLimitTimer: Timer?

    private let supportDirectory = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent(".claude/permission-buddy")
    private var webDirectory: URL { supportDirectory.appendingPathComponent("web") }

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.accessory)
        guard let screen = NSScreen.main else { NSApp.terminate(nil); return }

        let configuration = WKWebViewConfiguration()
        configuration.userContentController.add(self, name: "buddy")
        webView = ClickableWebView(frame: NSRect(origin: .zero, size: screen.frame.size), configuration: configuration)
        webView.setValue(false, forKey: "drawsBackground")   // only the buddy is visible

        // A non-activating panel: clicking the card never steals focus from your terminal.
        overlayWindow = NSPanel(contentRect: screen.frame, styleMask: [.borderless, .nonactivatingPanel],
                                backing: .buffered, defer: false)
        overlayWindow.isOpaque = false
        overlayWindow.backgroundColor = .clear
        overlayWindow.hasShadow = false
        overlayWindow.level = .screenSaver
        overlayWindow.ignoresMouseEvents = true
        overlayWindow.hidesOnDeactivate = false
        overlayWindow.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        overlayWindow.contentView = webView
        loadOverlayPage()

        setUpStatusItem()
        registerHotKey()

        Timer.scheduledTimer(withTimeInterval: 0.2, repeats: true) { [weak self] _ in
            self?.pollTriggerFile()
            self?.reloadIfCharacterChanged()
        }
        // Let clicks through everywhere except over the card / pill.
        Timer.scheduledTimer(withTimeInterval: 1.0 / 30.0, repeats: true) { [weak self] _ in
            self?.updateClickThrough()
        }
        if CommandLine.arguments.contains("--picker") { openPicker() }
    }

    private func loadOverlayPage() {
        watchedPageFilesStamp = pageFilesStamp()
        // Drop cached copies first: a reload could otherwise keep the old character.js / script.js.
        WKWebsiteDataStore.default().removeData(
            ofTypes: [WKWebsiteDataTypeMemoryCache, WKWebsiteDataTypeDiskCache],
            modifiedSince: .distantPast) { [weak self] in
            guard let self = self else { return }
            self.webView.loadFileURL(self.webDirectory.appendingPathComponent("index.html"),
                                     allowingReadAccessTo: self.webDirectory)
        }
    }

    // set_character.sh, the picker and a new sprite.js all take effect without a restart.
    private func pageFilesStamp() -> String {
        ["character.js", "script.js", "sprite.js", "animations.js", "dist/buddy.js"].map { name -> String in
            let path = webDirectory.appendingPathComponent(name).path
            let date = (try? FileManager.default.attributesOfItem(atPath: path)[.modificationDate]) as? Date
            return "\(date?.timeIntervalSince1970 ?? 0)"
        }.joined(separator: "|")
    }

    private func reloadIfCharacterChanged() {
        let stamp = pageFilesStamp()
        guard stamp != watchedPageFilesStamp else { return }
        watchedPageFilesStamp = stamp
        interactiveRects = []
        overlayWindow.orderOut(nil)
        loadOverlayPage()
    }

    private func updateClickThrough() {
        guard overlayWindow.isVisible, !interactiveRects.isEmpty else {
            if !overlayWindow.ignoresMouseEvents { overlayWindow.ignoresMouseEvents = true }
            return
        }
        let mouse = NSEvent.mouseLocation
        let frame = overlayWindow.frame
        let pagePoint = CGPoint(x: mouse.x - frame.minX, y: frame.height - (mouse.y - frame.minY))
        let overSomethingClickable = interactiveRects.contains { $0.insetBy(dx: -4, dy: -4).contains(pagePoint) }
        if overlayWindow.ignoresMouseEvents == overSomethingClickable {
            overlayWindow.ignoresMouseEvents = !overSomethingClickable
        }
    }

    // MARK: messages from the pages

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        if let text = message.body as? String {
            switch text {
            case "awake": overlayWindow.orderFrontRegardless()
            case "asleep": overlayWindow.orderOut(nil); interactiveRects = []
            default: break
            }
            return
        }
        guard let body = message.body as? [String: Any], let type = body["type"] as? String else { return }
        if type != "rects" { log("page message \(type) \(body["name"] as? String ?? "") \(body["kind"] as? String ?? "")") }
        switch type {
        case "rects":
            let rawRects = body["rects"] as? [[Double]] ?? []
            interactiveRects = rawRects.filter { $0.count == 4 }.map { CGRect(x: $0[0], y: $0[1], width: $0[2], height: $0[3]) }
        case "answer":
            if let requestId = body["id"] as? String, let decision = body["decision"] as? String {
                writeAnswer(requestId: requestId, decision: decision)
            }
        case "focusApp":
            // brings the terminal / editor the request came from to the front
            if let path = body["path"] as? String, path.hasSuffix(".app"),
               FileManager.default.fileExists(atPath: path) {
                NSWorkspace.shared.openApplication(at: URL(fileURLWithPath: path),
                                                   configuration: NSWorkspace.OpenConfiguration())
            }
        case "ask": finishListening(send: true)
        case "cancelAsk": finishListening(send: false)
        case "pickerPreview":
            if let name = body["name"] as? String { previewVoice(name, kind: body["kind"] as? String ?? "permission") }
        case "pickerSelect":
            if let name = body["name"] as? String { selectCharacter(name) }
        case "saveScript":
            if let name = body["name"] as? String, let script = body["script"] as? [String: Any] {
                saveScript(name: name, script: script)
            }
        case "setOption":
            if let key = body["key"] as? String, ["size", "card", "card_wait_seconds"].contains(key) {
                var config = readConfig()
                config[key] = body["value"]
                writeConfig(config)
            }
        default: break
        }
    }

    private func javaScriptString(_ text: String) -> String {
        let data = (try? JSONSerialization.data(withJSONObject: [text])) ?? Data("[\"\"]".utf8)
        let array = String(data: data, encoding: .utf8) ?? "[\"\"]"
        return String(array.dropFirst().dropLast())   // a quoted, escaped JS string literal
    }

    private func runInPage(_ script: String) {
        webView.evaluateJavaScript("window.buddy && \(script)", completionHandler: nil)
    }

    // MARK: trigger file

    private func moveOverlayToScreenUnderMouse() {
        let mouseLocation = NSEvent.mouseLocation
        guard let targetScreen = NSScreen.screens.first(where: { $0.frame.contains(mouseLocation) }) ?? NSScreen.main,
              overlayWindow.frame != targetScreen.frame else { return }
        overlayWindow.setFrame(targetScreen.frame, display: true)
        webView.frame = NSRect(origin: .zero, size: targetScreen.frame.size)
    }

    private func pollTriggerFile() {
        let triggerURL = supportDirectory.appendingPathComponent("trigger.json")
        guard let triggerText = try? String(contentsOf: triggerURL, encoding: .utf8),
              triggerText != lastHandledTriggerText,
              let triggerData = triggerText.data(using: .utf8),
              let triggerJSON = try? JSONSerialization.jsonObject(with: triggerData) as? [String: Any]
        else { return }
        lastHandledTriggerText = triggerText

        let eventName = triggerJSON["event"] as? String ?? ""
        let messageText = triggerJSON["message"] as? String ?? ""
        let triggerTimestamp = triggerJSON["ts"] as? Double ?? 0
        guard Date().timeIntervalSince1970 - triggerTimestamp < 15 else { return }   // stale

        switch eventName {
        case "permission":
            // The card already said it; the 6-second terminal notification shouldn't say it again.
            if activeRequestId != nil && Date().timeIntervalSince(lastRequestShownAt) < 20 { return }
            moveOverlayToScreenUnderMouse()
            overlayWindow.orderFrontRegardless()
            runInPage("window.buddy.wake()")
            speak(["permission", messageText])
        case "reminder":
            runInPage("window.buddy.wake()")
            speak(["reminder", messageText])
        case "request":
            showRequest(requestId: messageText)
        case "preview":
            // trigger.sh preview CHARACTER [permission|reminder]: the dashboard's Hear, from a shell
            let parts = messageText.split(separator: " ").map(String.init)
            if let name = parts.first { previewVoice(name, kind: parts.count > 1 ? parts[1] : "permission") }
        case "request_done":
            if activeRequestId == messageText {
                activeRequestId = nil
                runInPage("window.buddy.hideRequest('terminal')")
            }
        case "clear":
            if let requestId = activeRequestId { writeAnswer(requestId: requestId, decision: "dismissed") }
            if !isListening { runInPage("window.buddy.sleep()") }
        default:
            break
        }
    }

    private func showRequest(requestId: String) {
        let requestURL = supportDirectory.appendingPathComponent("requests/\(requestId).json")
        guard let requestText = try? String(contentsOf: requestURL, encoding: .utf8),
              (try? JSONSerialization.jsonObject(with: Data(requestText.utf8))) != nil else { return }
        activeRequestId = requestId
        lastRequestShownAt = Date()
        moveOverlayToScreenUnderMouse()
        overlayWindow.orderFrontRegardless()
        webView.evaluateJavaScript("window.buddy && window.buddy.showRequest(\(requestText))") { [weak self] result, _ in
            guard let self = self, (result as? Bool) == true else { return }
            // Tell the hook the card is on screen, so it keeps waiting for a click.
            let seenURL = self.supportDirectory.appendingPathComponent("requests/\(requestId).seen")
            FileManager.default.createFile(atPath: seenURL.path, contents: Data())
        }
        speak(["permission", ""])
    }

    private func writeAnswer(requestId: String, decision: String) {
        let answersURL = supportDirectory.appendingPathComponent("answers")
        try? FileManager.default.createDirectory(at: answersURL, withIntermediateDirectories: true)
        let answerData = (try? JSONSerialization.data(withJSONObject: ["decision": decision])) ?? Data()
        try? answerData.write(to: answersURL.appendingPathComponent("\(requestId).json"))
        if activeRequestId == requestId { activeRequestId = nil }
        runInPage("window.buddy.hideRequest(\(javaScriptString(decision)))")
    }

    private func log(_ line: String) {
        let logURL = supportDirectory.appendingPathComponent("speak.log")
        if !FileManager.default.fileExists(atPath: logURL.path) { FileManager.default.createFile(atPath: logURL.path, contents: nil) }
        if let handle = try? FileHandle(forWritingTo: logURL) {
            handle.seekToEndOfFile()
            handle.write(Data("\(Date()) \(line)\n".utf8))
            try? handle.close()
        }
    }

    private func speak(_ arguments: [String]) {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        process.arguments = ["python3", supportDirectory.appendingPathComponent("speak.py").path] + arguments
        // errors go to speak.log, so a silent voice can be explained
        let logURL = supportDirectory.appendingPathComponent("speak.log")
        if !FileManager.default.fileExists(atPath: logURL.path) { FileManager.default.createFile(atPath: logURL.path, contents: nil) }
        if let log = try? FileHandle(forWritingTo: logURL) {
            log.seekToEndOfFile()
            log.write(Data("\(Date()) speak.py \(arguments.joined(separator: " "))\n".utf8))
            process.standardError = log
            process.standardOutput = FileHandle.nullDevice
        }
        do { try process.run() } catch {
            try? FileHandle(forWritingTo: logURL).write(Data("could not start speak.py: \(error)\n".utf8))
        }
    }

    private func readConfig() -> [String: Any] {
        let configURL = supportDirectory.appendingPathComponent("config.json")
        guard let data = try? Data(contentsOf: configURL),
              let config = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return [:] }
        return config
    }

    private func writeConfig(_ config: [String: Any]) {
        if let data = try? JSONSerialization.data(withJSONObject: config, options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: supportDirectory.appendingPathComponent("config.json"))
        }
        writePageScript(config)
    }

    /// web/script.js: your lines and options, read by the buddy and the dashboard.
    private func writePageScript(_ config: [String: Any]) {
        let scripts = config["scripts"] as? [String: Any] ?? [:]
        var options: [String: Any] = [:]
        for key in ["size", "card", "card_wait_seconds"] { if let value = config[key] { options[key] = value } }
        let scriptsJSON = (try? JSONSerialization.data(withJSONObject: scripts)).flatMap { String(data: $0, encoding: .utf8) } ?? "{}"
        let optionsJSON = (try? JSONSerialization.data(withJSONObject: options)).flatMap { String(data: $0, encoding: .utf8) } ?? "{}"
        let text = "window.BUDDY_SCRIPTS = \(scriptsJSON);\nwindow.BUDDY_OPTIONS = \(optionsJSON);\n"
        try? text.write(to: webDirectory.appendingPathComponent("script.js"), atomically: true, encoding: .utf8)
        reloadIfCharacterChanged()
    }

    private func saveScript(name: String, script: [String: Any]) {
        guard ["naughty_kid", "gadget_cat", "silent_cat"].contains(name) else { return }
        var config = readConfig()
        var scripts = config["scripts"] as? [String: Any] ?? [:]
        // keep only filled-in lines; an empty field means "use the default"
        let kept = script.compactMapValues { value -> String? in
            guard let text = value as? String else { return nil }
            let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
            return trimmed.isEmpty ? nil : String(trimmed.prefix(300))
        }
        scripts[name] = kept.isEmpty ? nil : kept
        config["scripts"] = scripts
        writeConfig(config)
    }

    private func currentCharacter() -> String {
        readConfig()["buddy_voice"] as? String ?? "naughty_kid"
    }

    // MARK: menu bar + picker

    private func setUpStatusItem() {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let image = NSImage(systemSymbolName: "face.smiling", accessibilityDescription: "Permission buddy") {
            image.isTemplate = true
            statusItem.button?.image = image
        } else {
            statusItem.button?.title = "Buddy"
        }
        let menu = NSMenu()
        menu.addItem(withTitle: "Buddy dashboard…", action: #selector(openPicker), keyEquivalent: "").target = self
        menu.addItem(withTitle: "Ask buddy  (⌃⇧A)", action: #selector(toggleListening), keyEquivalent: "").target = self
        menu.addItem(withTitle: "Wake buddy (test)", action: #selector(testWake), keyEquivalent: "").target = self
        menu.addItem(.separator())
        menu.addItem(withTitle: "Quit buddy", action: #selector(quit), keyEquivalent: "").target = self
        statusItem.menu = menu
    }

    @objc private func testWake() {
        moveOverlayToScreenUnderMouse()
        overlayWindow.orderFrontRegardless()
        runInPage("window.buddy.wake()")
        speak(["permission", ""])
    }

    @objc private func quit() { NSApp.terminate(nil) }

    @objc func openPicker() {
        if pickerWindow == nil {
            let configuration = WKWebViewConfiguration()
            configuration.userContentController.add(self, name: "buddy")
            let pickerView = WKWebView(frame: NSRect(x: 0, y: 0, width: 980, height: 700), configuration: configuration)
            pickerView.loadFileURL(webDirectory.appendingPathComponent("picker.html"), allowingReadAccessTo: webDirectory)
            let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 980, height: 700),
                                  styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
            window.title = "Buddy dashboard"
            window.contentView = pickerView
            window.isReleasedWhenClosed = false
            window.center()
            pickerWindow = window
            pickerWebView = pickerView
        }
        else { pickerWebView?.reload() }
        NSApp.activate(ignoringOtherApps: true)
        pickerWindow?.makeKeyAndOrderFront(nil)
    }

    private func previewVoice(_ name: String, kind: String) {
        // plays the character's line with your script (made and cached the first time)
        guard ["permission", "reminder"].contains(kind) else { return }
        speak(["--line", name, kind])
    }

    private func selectCharacter(_ name: String) {
        guard ["naughty_kid", "gadget_cat", "silent_cat"].contains(name) else { return }
        try? "window.BUDDY_CHARACTER = \"\(name)\";\n".write(
            to: webDirectory.appendingPathComponent("character.js"), atomically: true, encoding: .utf8)
        var config = readConfig()
        config["buddy_voice"] = name
        writeConfig(config)   // also reloads the overlay with the new character
        pickerWebView?.evaluateJavaScript("markCurrent(\(javaScriptString(name)))", completionHandler: nil)
    }

    // MARK: push-to-talk

    private func registerHotKey() {
        var eventType = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, _, userData in
            guard let userData = userData else { return noErr }
            let delegate = Unmanaged<BuddyAppDelegate>.fromOpaque(userData).takeUnretainedValue()
            DispatchQueue.main.async { delegate.toggleListening() }
            return noErr
        }, 1, &eventType, Unmanaged.passUnretained(self).toOpaque(), nil)
        let hotKeyId = EventHotKeyID(signature: OSType(0x4255_4459), id: 1)   // "BUDY"
        RegisterEventHotKey(UInt32(kVK_ANSI_A), UInt32(controlKey | shiftKey), hotKeyId,
                            GetApplicationEventTarget(), 0, &hotKeyReference)
    }

    @objc func toggleListening() {
        if isListening { finishListening(send: true); return }
        speak(["--warm"])   // load the voice while you talk
        SFSpeechRecognizer.requestAuthorization { status in
            DispatchQueue.main.async {
                guard status == .authorized else {
                    self.showSubtitle(name: "BUDDY", text: "I can't hear you yet: allow Speech Recognition for PermissionBuddy in System Settings → Privacy & Security.")
                    return
                }
                AVCaptureDevice.requestAccess(for: .audio) { granted in
                    DispatchQueue.main.async {
                        if granted { self.startListening() } else {
                            self.showSubtitle(name: "BUDDY", text: "I can't hear you yet: allow the Microphone for PermissionBuddy in System Settings → Privacy & Security.")
                        }
                    }
                }
            }
        }
    }

    private func showSubtitle(name: String, text: String) {
        moveOverlayToScreenUnderMouse()
        overlayWindow.orderFrontRegardless()
        runInPage("window.buddy.startAsk() && window.buddy.subtitle(\(javaScriptString(name)), \(javaScriptString(text)), 7)")
    }

    private func startListening() {
        guard !isListening, let recognizer = speechRecognizer, recognizer.isAvailable else {
            showSubtitle(name: "BUDDY", text: "Speech recognition isn't available right now.")
            return
        }
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        let inputNode = audioEngine.inputNode
        let format = inputNode.outputFormat(forBus: 0)
        inputNode.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in request.append(buffer) }
        audioEngine.prepare()
        do { try audioEngine.start() } catch {
            inputNode.removeTap(onBus: 0)
            showSubtitle(name: "BUDDY", text: "I couldn't open the microphone.")
            return
        }
        recognitionRequest = request
        heardText = ""
        isListening = true
        moveOverlayToScreenUnderMouse()
        overlayWindow.orderFrontRegardless()
        runInPage("window.buddy.startAsk() && window.buddy.listening('')")

        recognitionTask = recognizer.recognitionTask(with: request) { [weak self] result, error in
            DispatchQueue.main.async {
                guard let self = self, self.isListening else { return }
                if let result = result {
                    self.heardText = result.bestTranscription.formattedString
                    self.runInPage("window.buddy.listening(\(self.javaScriptString(self.heardText)))")
                    // Stop on its own once you pause.
                    self.silenceTimer?.invalidate()
                    self.silenceTimer = Timer.scheduledTimer(withTimeInterval: 1.8, repeats: false) { _ in
                        self.finishListening(send: true)
                    }
                    if result.isFinal { self.finishListening(send: true) }
                } else if error != nil {
                    self.finishListening(send: true)
                }
            }
        }
        listenLimitTimer?.invalidate()
        listenLimitTimer = Timer.scheduledTimer(withTimeInterval: 15, repeats: false) { [weak self] _ in
            self?.finishListening(send: true)
        }
    }

    private func finishListening(send: Bool) {
        guard isListening else { return }
        isListening = false
        silenceTimer?.invalidate()
        listenLimitTimer?.invalidate()
        audioEngine.stop()
        audioEngine.inputNode.removeTap(onBus: 0)
        recognitionRequest?.endAudio()
        recognitionTask?.cancel()
        recognitionRequest = nil
        recognitionTask = nil
        runInPage("window.buddy.listening(null)")

        let question = heardText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard send else { runInPage("window.buddy.endAsk()"); return }
        guard !question.isEmpty else {
            runInPage("window.buddy.subtitle('BUDDY', \"I didn't catch that. Press ⌃⇧A and try again!\", 4) && window.buddy.endAsk(4)")
            return
        }
        ask(question)
    }

    private func ask(_ question: String) {
        let character = currentCharacter()
        runInPage("window.buddy.subtitle('YOU', \(javaScriptString(question)), 30) && window.buddy.thinking(true)")
        let askScript = supportDirectory.appendingPathComponent("ask.py").path
        DispatchQueue.global().async {
            let process = Process()
            process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
            process.arguments = ["python3", "-I", askScript, character, question]
            let output = Pipe()
            process.standardOutput = output
            process.standardError = FileHandle.nullDevice
            var answer = ""
            if (try? process.run()) != nil {
                process.waitUntilExit()
                answer = String(data: output.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
            }
            answer = answer.trimmingCharacters(in: .whitespacesAndNewlines)
            if answer.isEmpty { answer = "Hmm, I couldn't think of an answer. Ask me again?" }
            DispatchQueue.main.async {
                self.runInPage("window.buddy.thinking(false) && window.buddy.answer(\(self.javaScriptString(answer)))")
                let speaker = Process()
                speaker.executableURL = URL(fileURLWithPath: "/usr/bin/env")
                speaker.arguments = ["python3", self.supportDirectory.appendingPathComponent("speak.py").path,
                                     "--say", character, answer]
                speaker.terminationHandler = { _ in
                    DispatchQueue.main.async { self.runInPage("window.buddy.endAsk(3)") }
                }
                try? speaker.run()
            }
        }
    }
}

let application = NSApplication.shared
let appDelegate = BuddyAppDelegate()
application.delegate = appDelegate
application.run()
