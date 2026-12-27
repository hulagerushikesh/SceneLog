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
final class SceneLog: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate, WKScriptMessageHandlerWithReply {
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
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = practice ? "SceneLog, practice copy (not your diary)" : "SceneLog"
        window.contentView = web
        window.contentMinSize = NSSize(width: 640, height: 480)
        window.isReleasedWhenClosed = false
        window.tabbingMode = .disallowed
        window.center()
        window.setFrameAutosaveName("SceneLog")
        window.makeKeyAndOrderFront(nil)
        web.loadHTMLString("""
            <meta charset=utf-8><body style="margin:0;height:100vh;display:grid;place-items:center;background:#f4f6f7;color:#4a565e;font:18px -apple-system">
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

    private var alreadyOpen = false

    private func heard(_ text: String) {
        if text.contains("open already") { alreadyOpen = true; return }
        guard page == nil, let at = text.range(of: #"http://localhost:\d+/"#, options: .regularExpression), let url = URL(string: String(text[at])) else { return }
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

    // MARK: what a browser would do

    func webView(_ w: WKWebView, decidePolicyFor action: WKNavigationAction) async -> WKNavigationActionPolicy {
        if action.shouldPerformDownload { return .download }
        guard let url = action.request.url else { return .cancel }
        return url.scheme == "about" || (url.host == "localhost" && url.port == page?.port) ? .allow : .cancel
    }

    func webView(_ w: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }

    func webViewWebContentProcessDidTerminate(_ w: WKWebView) { if let page { w.load(URLRequest(url: page)) } }

    func download(_ d: WKDownload, decideDestinationUsing r: URLResponse, suggestedFilename: String) async -> URL? {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename
        guard await panel.beginSheetModal(for: window) == .OK, let url = panel.url else { return nil }
        try? FileManager.default.removeItem(at: url)  // the panel has already asked about replacing it
        return url
    }

    func webView(_ w: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo) async -> [URL]? {
        let panel = NSOpenPanel()
        panel.message = "Choose a video"
        panel.prompt = "Choose"
        panel.allowedContentTypes = [.movie, .video, .avi] + [UTType(filenameExtension: "mkv")].compactMap { $0 }
        return await panel.beginSheetModal(for: window) == .OK ? panel.urls : nil
    }

    // The page asks to print. The answer comes when the print window is closed, so the page can tidy up.
    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) async -> (Any?, String?) {
        guard m.body as? String == "print" else { return (nil, "unknown") }
        await printPage()
        return (true, nil)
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

    // MARK: a forgotten password

    private func passwords(_ asked: [String: String]) -> [String: Any] {
        let p = tool(["--new-password"]), input = Pipe(), out = Pipe()
        p.standardInput = input
        p.standardOutput = out
        guard let body = try? JSONSerialization.data(withJSONObject: asked), (try? p.run()) != nil else { return [:] }
        input.fileHandleForWriting.write(body)
        try? input.fileHandleForWriting.close()
        let said = out.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        return (try? JSONSerialization.jsonObject(with: said)) as? [String: Any] ?? [:]
    }

    @objc private func forgotPassword() {
        let names = passwords([:])["names"] as? [String] ?? []
        guard !names.isEmpty else {
            let a = NSAlert()
            a.messageText = "There is no login yet"
            a.informativeText = "Make one in the SceneLog window."
            a.runModal()
            return
        }
        let who = NSPopUpButton(frame: .zero, pullsDown: false), new = NSSecureTextField(), again = NSSecureTextField()
        who.addItems(withTitles: names)
        new.placeholderString = "New password, at least 8 characters"
        again.placeholderString = "The same again"
        let form = NSStackView(views: [who, new, again])
        form.orientation = .vertical
        form.alignment = .leading
        form.frame = NSRect(x: 0, y: 0, width: 280, height: 96)
        for box in [new, again] { box.widthAnchor.constraint(equalToConstant: 280).isActive = true }
        var trouble = "Choose the name and type a new password. The list of who did what will show this."
        while true {
            let a = NSAlert()
            a.messageText = "Set a new password"
            a.informativeText = trouble
            a.accessoryView = form
            a.addButton(withTitle: "Set Password")
            a.addButton(withTitle: "Cancel")
            a.window.initialFirstResponder = new
            guard a.runModal() == .alertFirstButtonReturn else { return }
            if new.stringValue != again.stringValue { trouble = "The two passwords were different. Try again."; continue }
            let said = passwords(["name": who.titleOfSelectedItem ?? "", "password": new.stringValue])
            if let problem = said["problem"] as? String { trouble = problem + "."; continue }
            let done = NSAlert()
            done.messageText = said["names"] == nil ? "The password could not be changed" : "The new password is set"
            done.runModal()
            return
        }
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
            item("Forgot Password…", #selector(forgotPassword), to: self), .separator(),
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
