// SceneLog's own window on the Mac.
//
// The app itself is the small web server in src/scenelog/app.py; this starts it,
// shows its page in a window, and stops it on quitting. Everything the server
// needs (Python, the packages, the detector file) lies inside the app, so there
// is nothing to install. The diary lives in Library/Application Support/SceneLog.
//
// Built by scripts/make_mac_app.py.

import AppKit
import UniformTypeIdentifiers
import UserNotifications
import WebKit

@main
enum Start {
    static func main() {
        let app = NSApplication.shared, delegate = SceneLog()
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        withExtendedLifetime(delegate) { app.run() }
    }
}

@MainActor
final class SceneLog: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate, WKScriptMessageHandlerWithReply, UNUserNotificationCenterDelegate {
    private var window: NSWindow!
    private var web: WKWebView!
    private var server: Process?
    private var hold: Pipe?  // the server stops when our end of this closes, also after a crash
    private var page: URL?
    private var quitting = false

    private let inside = Bundle.main.resourceURL!
    private var python: URL { inside.appending(path: "python/bin/python3.12") }
    private var script: URL { inside.appending(path: "app/scripts/app.py") }
    private let other = ProcessInfo.processInfo.environment["SCENELOG_STORE"]  // for trying things out on a practice copy
    private var practice: Bool { other != nil }
    private var store: URL {
        if let other { return URL(filePath: other) }
        return URL.applicationSupportDirectory.appending(path: "SceneLog/scenelog.db")
    }

    // MARK: opening and closing

    // Before the launch is over, or the press on a notice that opened SceneLog is lost.
    func applicationWillFinishLaunching(_ n: Notification) { UNUserNotificationCenter.current().delegate = self }

    func applicationDidFinishLaunching(_ n: Notification) {
        makeMenu()
        makeWindow()
        startServer()
        NSApp.activate()
    }

    private func makeWindow() {
        let settings = WKWebViewConfiguration()
        settings.websiteDataStore = .nonPersistent()  // nothing of the diary is left in a browser cache
        settings.userContentController.addScriptMessageHandler(self, contentWorld: .page, name: "scenelog")
        settings.mediaTypesRequiringUserActionForPlayback = []
        web = WKWebView(frame: .zero, configuration: settings)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsMagnification = false
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1160, height: 800),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        window.title = practice ? "SceneLog, practice copy (not your diary)" : "SceneLog"
        window.titlebarAppearsTransparent = true  // the page runs up to the top edge and leaves room for the buttons
        window.titleVisibility = practice ? .visible : .hidden
        window.backgroundColor = NSColor(name: nil) { $0.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua
            ? NSColor(red: 0.086, green: 0.106, blue: 0.122, alpha: 1) : NSColor(red: 0.961, green: 0.969, blue: 0.973, alpha: 1) }
        web.underPageBackgroundColor = window.backgroundColor
        window.contentView = web
        window.contentMinSize = NSSize(width: 800, height: 520)
        window.isReleasedWhenClosed = false
        window.tabbingMode = .disallowed
        window.center()
        window.setFrameAutosaveName("SceneLog")
        window.makeKeyAndOrderFront(nil)
        web.loadHTMLString("""
            <meta charset=utf-8><style>:root { color-scheme:light dark } body { margin:0; height:100vh; display:grid; place-items:center; background:light-dark(#f5f7f8, #161b1f); color:light-dark(#47555d, #b0bcc3); font:18px -apple-system }</style>
            <p>Opening SceneLog…</p>
            """, baseURL: nil)
    }

    func applicationShouldHandleReopen(_ app: NSApplication, hasVisibleWindows: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }

    // The red button hides the window; a video being read goes on. Quitting stops it, and it carries on next time.
    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { false }

    func applicationShouldTerminate(_ app: NSApplication) -> NSApplication.TerminateReply {
        guard let server, server.isRunning else { return .terminateNow }
        quitting = true
        window.orderOut(nil)
        try? hold?.fileHandleForWriting.close()
        let giveUp = Date().addingTimeInterval(20)
        Timer.scheduledTimer(withTimeInterval: 0.1, repeats: true) { timer in
            MainActor.assumeIsolated {
                if server.isRunning && Date() < giveUp { return }
                timer.invalidate()
                if server.isRunning { server.terminate() }
                NSApp.reply(toApplicationShouldTerminate: true)
            }
        }.also { RunLoop.main.add($0, forMode: .modalPanel) }
        return .terminateLater
    }

    // MARK: the server

    private func tool(_ arguments: [String]) -> Process {
        let p = Process()
        p.executableURL = python
        p.arguments = ["-I", script.path, "--store", store.path, "--window"] + arguments
        return p
    }

    private func startServer() {
        do {
            try FileManager.default.createDirectory(at: store.deletingLastPathComponent(), withIntermediateDirectories: true)
            let p = tool(["--port", "0"]), out = Pipe(), input = Pipe()
            let notes = store.deletingLastPathComponent().appending(path: "SceneLog.log")
            FileManager.default.createFile(atPath: notes.path, contents: nil)
            p.standardOutput = out
            p.standardInput = input
            p.standardError = try FileHandle(forWritingTo: notes)
            out.fileHandleForReading.readabilityHandler = { handle in
                let data = handle.availableData
                if data.isEmpty { handle.readabilityHandler = nil; return }
                let text = String(decoding: data, as: UTF8.self)
                DispatchQueue.main.async { MainActor.assumeIsolated { self.heard(text) } }
            }
            p.terminationHandler = { _ in DispatchQueue.main.async { MainActor.assumeIsolated { self.serverEnded() } } }
            try p.run()
            server = p
            hold = input
        } catch {
            sorry("SceneLog could not start", error.localizedDescription)
        }
    }

    private var alreadyOpen = false, said = ""

    private func heard(_ text: String) {
        said += text  // a line can arrive in pieces
        while let end = said.firstIndex(of: "\n") {
            let line = String(said[..<end])
            said.removeSubrange(...end)
            understand(line)
        }
    }

    private func understand(_ line: String) {
        if line.hasPrefix("{") {
            if let all = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any], let n = all["notice"] as? [String: Any] { give(n) }
            return
        }
        if line.contains("open already") { alreadyOpen = true; return }
        // the address, with the key that opens the page
        guard page == nil, let at = line.range(of: #"http://localhost:\d+/\S*"#, options: .regularExpression), let url = URL(string: String(line[at])) else { return }
        page = url
        web.load(URLRequest(url: url))
    }

    private func serverEnded() {
        if quitting { return }
        if alreadyOpen {
            sorry("SceneLog is already open", "It is open in another window or browser page on this Mac. Close that one first, then open SceneLog again.")
        } else {
            sorry("SceneLog stopped", "Open it again. A video that was being read carries on where it was. If this keeps happening, the file SceneLog.log in Library, Application Support, SceneLog says why.")
        }
    }

    private func sorry(_ what: String, _ why: String) {
        let a = NSAlert()
        a.messageText = what
        a.informativeText = why
        a.runModal()
        quitting = true
        NSApp.terminate(nil)
    }

    // MARK: notices

    private var there = false  // the page has loaded and can be asked for things
    private var pressed: [String: Any]?  // a notice that was pressed before the page was there

    private func give(_ notice: [String: Any]) {
        guard let title = notice["title"] as? String, let text = notice["text"] as? String else { return }
        let c = UNMutableNotificationContent()
        c.title = title
        c.subtitle = practice ? "Practice copy, not your diary" : ""
        c.body = text
        c.sound = .default
        c.threadIdentifier = notice["camera"] as? String ?? ""
        c.userInfo = ["notice": notice, "store": store.path]
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil))
    }

    /// on, off, or ask when macOS has not asked the person yet
    private func notices() async -> String {
        let s = await UNUserNotificationCenter.current().notificationSettings()
        if s.authorizationStatus == .notDetermined { return "ask" }
        return s.authorizationStatus == .authorized && (s.alertSetting == .enabled || s.notificationCenterSetting == .enabled) ? "on" : "off"
    }

    // Also while SceneLog is in front: the alert may be of another page than the one being read.
    nonisolated func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification) async -> UNNotificationPresentationOptions { [.banner, .list, .sound] }

    nonisolated func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive r: UNNotificationResponse) async {
        let info = r.notification.request.content.userInfo
        guard let data = try? JSONSerialization.data(withJSONObject: info["notice"] ?? [:]) else { return }
        await open(data, of: info["store"] as? String)
    }

    private func open(_ data: Data, of diary: String?) {
        window?.makeKeyAndOrderFront(nil)  // a press can also be what opens SceneLog
        NSApp.activate()
        guard diary == store.path, let n = try? JSONSerialization.jsonObject(with: data) as? [String: Any], n["alert"] != nil else { return }
        pressed = n
        showPressed()
    }

    private func showPressed() {
        guard there, let n = pressed else { return }
        pressed = nil
        web.callAsyncJavaScript("await fromNotice(n)", arguments: ["n": n], in: nil, in: .page)
    }

    func webView(_ w: WKWebView, didFinish navigation: WKNavigation!) {
        there = page != nil && w.url?.port == page?.port  // not the "Opening SceneLog" before it
        showPressed()
    }

    // MARK: what a browser would do

    func webView(_ w: WKWebView, decidePolicyFor action: WKNavigationAction) async -> WKNavigationActionPolicy {
        if action.shouldPerformDownload { return .download }
        guard let url = action.request.url else { return .cancel }
        return url.scheme == "about" || (url.host == "localhost" && url.port == page?.port) ? .allow : .cancel
    }

    func webView(_ w: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }

    func webViewWebContentProcessDidTerminate(_ w: WKWebView) {
        there = false
        if let page { w.load(URLRequest(url: page)) }
    }

    private var saved: URL?  // the file saved last
    private var coming: [ObjectIdentifier: (part: URL, to: URL)] = [:]  // a file goes to its place when all of it is there

    private func tell(_ how: String, _ name: String = "") {
        web.callAsyncJavaScript("fileSaved(how, name)", arguments: ["how": how, "name": name], in: nil, in: .page)
    }

    func download(_ d: WKDownload, decideDestinationUsing r: URLResponse, suggestedFilename: String) async -> URL? {
        guard (r as? HTTPURLResponse)?.statusCode == 200 else { tell("gone"); return nil }  // not the file, but why there is none
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename
        panel.allowedContentTypes = [UTType(filenameExtension: (suggestedFilename as NSString).pathExtension)].compactMap { $0 }
        guard await panel.beginSheetModal(for: window) == .OK, let url = panel.url else { tell("stopped"); return nil }
        guard let near = try? FileManager.default.url(for: .itemReplacementDirectory, in: .userDomainMask, appropriateFor: url, create: true) else { tell("failed"); return nil }
        let part = near.appending(path: suggestedFilename)
        coming[ObjectIdentifier(d)] = (part, url)
        return part
    }

    func downloadDidFinish(_ d: WKDownload) {
        guard let (part, to) = coming.removeValue(forKey: ObjectIdentifier(d)) else { return }
        defer { try? FileManager.default.removeItem(at: part.deletingLastPathComponent()) }
        do {
            if FileManager.default.fileExists(atPath: to.path) {  // the panel has already asked about replacing it
                _ = try FileManager.default.replaceItemAt(to, withItemAt: part)
            } else {
                try FileManager.default.moveItem(at: part, to: to)
            }
            saved = to
            tell("saved", to.lastPathComponent)
        } catch { tell("failed") }
    }

    func download(_ d: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        if let (part, _) = coming.removeValue(forKey: ObjectIdentifier(d)) { try? FileManager.default.removeItem(at: part.deletingLastPathComponent()) }
        tell("failed")  // when nothing was chosen, the page has heard that already
    }

    func webView(_ w: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo) async -> [URL]? {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.message = panel.allowsMultipleSelection ? "Choose a video, or several from the same camera" : "Choose a video"
        panel.prompt = "Choose"
        panel.allowedContentTypes = [.movie, .video, .avi] + ["mkv", "dav", "ts", "mpg", "asf"].compactMap { UTType(filenameExtension: $0) }
        return await panel.beginSheetModal(for: window) == .OK ? panel.urls : nil
    }

    // What the page asks of the window. After printing, the answer comes when the print window is closed, so the page can tidy up.
    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) async -> (Any?, String?) {
        switch m.body as? String {
        case "print":
            await printPage()
            return (true, nil)
        case "show the saved file":
            if let saved { NSWorkspace.shared.activateFileViewerSelecting([saved]) }
            return (true, nil)
        case "notices": break
        case "ask for notices":
            _ = try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound])
        case "try a notice":
            give(["title": "This is how an alert looks", "text": "Press a notice to see the clip of its alert."])
        case "open notice settings":
            NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.Notifications-Settings.extension?id=\(Bundle.main.bundleIdentifier ?? "")")!)
        default: return (nil, "unknown")
        }
        return (await notices(), nil)
    }

    private var printed: CheckedContinuation<Void, Never>?

    private func printPage() async {
        let info = NSPrintInfo.shared.copy() as! NSPrintInfo
        info.horizontalPagination = .fit
        info.isVerticallyCentered = false
        for edge in [\NSPrintInfo.topMargin, \.bottomMargin, \.leftMargin, \.rightMargin] { info[keyPath: edge] = 40 }
        let job = web.printOperation(with: info)
        job.view?.frame = NSRect(origin: .zero, size: info.paperSize)
        await withCheckedContinuation { done in
            printed = done
            job.runModal(for: window, delegate: self, didRun: #selector(didPrint(_:success:context:)), contextInfo: nil)
        }
    }

    @objc private func didPrint(_ job: NSPrintOperation, success: Bool, context: UnsafeMutableRawPointer?) {
        printed?.resume()
        printed = nil
    }

    // MARK: menus

    private func makeMenu() {
        let bar = NSMenu()
        func menu(_ title: String, _ items: [NSMenuItem]) {
            let top = NSMenuItem(), m = NSMenu(title: title)
            items.forEach(m.addItem)
            top.submenu = m
            bar.addItem(top)
            if title == "Window" { NSApp.windowsMenu = m }
        }
        func item(_ title: String, _ action: Selector, _ key: String = "", _ flags: NSEvent.ModifierFlags = .command, to target: AnyObject? = nil) -> NSMenuItem {
            let i = NSMenuItem(title: title, action: action, keyEquivalent: key)
            i.keyEquivalentModifierMask = flags
            i.target = target
            return i
        }
        menu("SceneLog", [
            item("About SceneLog", #selector(NSApplication.orderFrontStandardAboutPanel(_:))), .separator(),
            item("Hide SceneLog", #selector(NSApplication.hide(_:)), "h"), .separator(),
            item("Quit SceneLog", #selector(NSApplication.terminate(_:)), "q")])
        menu("Edit", [
            item("Undo", Selector(("undo:")), "z"), item("Redo", Selector(("redo:")), "z", [.command, .shift]), .separator(),
            item("Cut", #selector(NSText.cut(_:)), "x"), item("Copy", #selector(NSText.copy(_:)), "c"),
            item("Paste", #selector(NSText.paste(_:)), "v"), item("Select All", #selector(NSText.selectAll(_:)), "a")])
        menu("View", [
            item("Bigger", #selector(bigger), "+", to: self), item("Smaller", #selector(smaller), "-", to: self),
            item("Normal Size", #selector(normal), "0", to: self), .separator(),
            item("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control])])
        menu("Window", [
            item("Close", #selector(NSWindow.performClose(_:)), "w"), item("Minimise", #selector(NSWindow.performMiniaturize(_:)), "m")])
        NSApp.mainMenu = bar
    }

    @objc private func bigger() { web.pageZoom = min(2, web.pageZoom + 0.1) }
    @objc private func smaller() { web.pageZoom = max(0.7, web.pageZoom - 0.1) }
    @objc private func normal() { web.pageZoom = 1 }
}

private extension Timer {
    func also(_ what: (Timer) -> Void) { what(self) }
}
