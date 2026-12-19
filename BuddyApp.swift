// PermissionBuddy: click-through, always-on-top transparent overlay that hosts the 3D buddy.
// Watches ~/.claude/permission-buddy/trigger.json (written by the Claude Code hook).
//   event "permission" -> wake + say "heyyyy broooo"
//   event "reminder"   -> keep running, say a short nudge
//   event "clear"      -> go back to sleep
import Cocoa
import WebKit

final class BuddyAppDelegate: NSObject, NSApplicationDelegate, WKScriptMessageHandler {
    private var overlayWindow: NSWindow!
    private var webView: WKWebView!
    private var lastHandledTriggerText = ""
    private let supportDirectory = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent(".claude/permission-buddy")

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.accessory)
        guard let screen = NSScreen.main else { NSApp.terminate(nil); return }

        let configuration = WKWebViewConfiguration()
        configuration.userContentController.add(self, name: "buddy")
        webView = WKWebView(frame: NSRect(origin: .zero, size: screen.frame.size), configuration: configuration)
        // Transparent web content so only the character and bubble are visible.
        webView.setValue(false, forKey: "drawsBackground")

        overlayWindow = NSWindow(contentRect: screen.frame, styleMask: .borderless, backing: .buffered, defer: false)
        overlayWindow.isOpaque = false
        overlayWindow.backgroundColor = .clear
        overlayWindow.hasShadow = false
        overlayWindow.level = .screenSaver
        overlayWindow.ignoresMouseEvents = true   // never blocks clicks
        overlayWindow.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        overlayWindow.contentView = webView

        let webDirectory = supportDirectory.appendingPathComponent("web")
        webView.loadFileURL(webDirectory.appendingPathComponent("index.html"), allowingReadAccessTo: webDirectory)

        Timer.scheduledTimer(withTimeInterval: 0.2, repeats: true) { [weak self] _ in
            self?.pollTriggerFile()
        }
    }

    // The page tells us when the character is on screen so the window can be hidden when idle.
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        switch message.body as? String {
        case "awake": overlayWindow.orderFrontRegardless()
        case "asleep": overlayWindow.orderOut(nil)
        default: break
        }
    }

    // Show the overlay on whichever display the mouse is on, so it's never on the wrong screen.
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
        let messageText = (triggerJSON["message"] as? String ?? "").replacingOccurrences(of: "'", with: "\\'")
        let triggerTimestamp = triggerJSON["ts"] as? Double ?? 0
        // Ignore stale triggers left over from a previous session.
        guard Date().timeIntervalSince1970 - triggerTimestamp < 15 else { return }

        switch eventName {
        case "permission":
            moveOverlayToScreenUnderMouse()
            overlayWindow.orderFrontRegardless()
            webView.evaluateJavaScript("window.buddy.wake('heyyyy broooo!')")
            speak(kind: "permission", message: messageText)
        case "reminder":
            webView.evaluateJavaScript("window.buddy.wake('still waiting bro!')")
            speak(kind: "reminder", message: messageText)
        case "clear":
            webView.evaluateJavaScript("window.buddy.sleep()")
        default:
            break
        }
    }

    private func speak(kind: String, message: String) {
        let speakScriptPath = supportDirectory.appendingPathComponent("speak.py").path
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        process.arguments = ["python3", speakScriptPath, kind, message]
        try? process.run()
    }
}

let application = NSApplication.shared
let appDelegate = BuddyAppDelegate()
application.delegate = appDelegate
application.run()
