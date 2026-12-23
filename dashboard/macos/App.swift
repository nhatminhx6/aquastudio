import Cocoa
import WebKit

typealias Object = [String:Any]

@MainActor
final class Aqua: NSObject, NSApplicationDelegate, WKNavigationDelegate {
    let server = Process()
    let secret = UUID().uuidString
    let root = Bundle.main.bundleURL.deletingLastPathComponent()
    var base: URL!
    var window: NSWindow!
    var dashboard: WKWebView!
    var source: WKWebView!
    var pane: NSView!
    var video: VideoEditor?
    var script = ""
    var running = ""
    var tries = [String:Int]()
    var seenOnPage = Set<String>()
    var idle = 0
    var stalled = 0
    var waiting = 0
    var started = Date()
    var worker: Task<Void,Never>?
    var manual = false
    let status = NSTextField(labelWithString:"Facebook")
    let retry = NSButton(title:"Tải lại",target:nil,action:nil)
    let back = NSButton(title:"Quay về nhóm",target:nil,action:nil)
    var groupURL: URL?

    func applicationDidFinishLaunching(_ notification:Notification) {
        do {
            let dom = try String(contentsOf:root.appendingPathComponent("aquaintel/dom.cjs"),encoding:.utf8)
            script = dom.components(separatedBy:"module.exports")[0] + "\n" +
                (try String(contentsOf:root.appendingPathComponent("macos/scan.js"),encoding:.utf8))
            let pipe = Pipe()
            server.executableURL = root.appendingPathComponent(".venv/bin/python")
            server.currentDirectoryURL = root
            server.arguments = ["-m","aquaintel.ui"]
            var env = ProcessInfo.processInfo.environment
            env["AQUA_NATIVE_SECRET"] = secret
            env["AQUA_UI_PORT"] = "0"
            server.environment = env
            server.standardOutput = pipe
            try server.run()
            let output = pipe.fileHandleForReading
            let line = String(decoding:output.availableData,as:UTF8.self)
            guard let address = line.split(separator:" ").last,
                  let url = URL(string:String(address).trimmingCharacters(in:.whitespacesAndNewlines)),
                  url.host=="127.0.0.1" else { throw CocoaError(.executableLoad) }
            output.readabilityHandler = { h in if h.availableData.isEmpty { h.readabilityHandler=nil } }
            base = url
            configure()
            worker=Task { await self.loop() }
        } catch {
            let alert = NSAlert(error:error)
            alert.informativeText="Không thể khởi động AquaIntel. Giữ ứng dụng trong thư mục dashboard cùng .venv và aquaintel."
            alert.runModal()
            NSApp.terminate(nil)
        }
    }

    func configure() {
        let menu = NSMenu()
        let appMenu = NSMenu()
        appMenu.addItem(withTitle:"Thoát AquaIntel",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        menu.addItem(withTitle:"AquaIntel",action:nil,keyEquivalent:"").submenu = appMenu
        let edit = NSMenu(title:"Sửa")
        for (label,key,action) in [("Cắt","x","cut:"),("Sao chép","c","copy:"),("Dán","v","paste:"),("Chọn tất cả","a","selectAll:")] {
            edit.addItem(withTitle:label,action:Selector(action),keyEquivalent:key)
        }
        menu.addItem(withTitle:"Sửa",action:nil,keyEquivalent:"").submenu=edit
        NSApp.mainMenu=menu
        window=NSWindow(contentRect:NSRect(x:0,y:0,width:1200,height:800),styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title="AquaIntel"
        window.isReleasedWhenClosed=false
        window.minSize=NSSize(width:850,height:550)
        let rootView=window.contentView!
        dashboard=WKWebView(frame:.zero)
        pane=NSView()
        source=WKWebView(frame:.zero)
        dashboard.navigationDelegate=self
        source.navigationDelegate=self
        for v in [dashboard!,pane!] as [NSView] {
            v.translatesAutoresizingMaskIntoConstraints=false
            rootView.addSubview(v)
            v.topAnchor.constraint(equalTo:rootView.topAnchor).isActive=true
            v.bottomAnchor.constraint(equalTo:rootView.bottomAnchor).isActive=true
        }
        for v in [source!,status,back,retry] as [NSView] {
            v.translatesAutoresizingMaskIntoConstraints=false
            pane.addSubview(v)
        }
        retry.target=self
        retry.action=#selector(reloadFacebook)
        status.lineBreakMode = .byTruncatingTail
        status.setContentCompressionResistancePriority(.defaultLow,for:.horizontal)
        back.target=self
        back.action=#selector(returnToGroup)
        NSLayoutConstraint.activate([
            dashboard.leadingAnchor.constraint(equalTo:rootView.leadingAnchor),
            dashboard.trailingAnchor.constraint(equalTo:pane.leadingAnchor),
            pane.trailingAnchor.constraint(equalTo:rootView.trailingAnchor),
            status.leadingAnchor.constraint(equalTo:pane.leadingAnchor,constant:12),
            status.topAnchor.constraint(equalTo:pane.topAnchor,constant:12),
            status.trailingAnchor.constraint(lessThanOrEqualTo:retry.leadingAnchor,constant:-6),
            retry.trailingAnchor.constraint(equalTo:back.leadingAnchor,constant:-6),
            retry.centerYAnchor.constraint(equalTo:back.centerYAnchor),
            back.trailingAnchor.constraint(equalTo:pane.trailingAnchor,constant:-8),
            back.centerYAnchor.constraint(equalTo:status.centerYAnchor),
            source.topAnchor.constraint(equalTo:pane.topAnchor,constant:42),
            source.bottomAnchor.constraint(equalTo:pane.bottomAnchor),
            source.leadingAnchor.constraint(equalTo:pane.leadingAnchor),
            source.trailingAnchor.constraint(equalTo:pane.trailingAnchor)
        ])
        width=pane.widthAnchor.constraint(equalToConstant:0)
        width.isActive=true
        pane.isHidden=true
        video=VideoEditor(web:dashboard,window:window,host:base.host!)
        dashboard.load(URLRequest(url:base))
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
    }
    var width:NSLayoutConstraint!
    func show(_ visible:Bool) {
        pane.isHidden = !visible
        width.constant=visible ? min(680,window.frame.width*0.58) : 0
    }
    @objc func reloadFacebook(){
        started=Date()
        waiting=0
        source.reloadFromOrigin()
    }
    @objc func returnToGroup(){
        if let url=groupURL { manual=false; waiting=0; started=Date(); source.load(URLRequest(url:url)) }
        else { show(false) }
    }
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url=action.request.url else {decisionHandler(.cancel);return}
        // Facebook embeds its verification provider in a cross-origin frame.
        // Keep the main document restricted to Facebook and reject popups.
        if webView===source, action.targetFrame?.isMainFrame == false,
           url.scheme == "https" || url.absoluteString == "about:blank" || url.absoluteString == "about:srcdoc" {
            decisionHandler(.allow)
            return
        }
        if webView===dashboard && url.host==base.host && url.port==base.port && url.scheme=="http" {
            if url.path.hasPrefix("/archive/csv/") || url.path.hasPrefix("/archive/json/") || url.path.hasSuffix(".csv") || url.path.hasSuffix(".json") {
                decisionHandler(.cancel)
                let panel=NSSavePanel()
                panel.nameFieldStringValue=url.path.hasSuffix(".csv") || url.path.hasPrefix("/archive/csv/") ? "posts.csv":"posts.json"
                panel.beginSheetModal(for:window){ response in
                    guard response == .OK, let file=panel.url else {return}
                    Task {
                        do {
                            let (data,resp)=try await URLSession.shared.data(from:url)
                            guard (resp as? HTTPURLResponse)?.statusCode==200 else {throw URLError(.badServerResponse)}
                            try data.write(to:file,options:.atomic)
                        } catch {NSAlert(error:error).runModal()}
                    }
                }
                return
            }
            decisionHandler(.allow);return
        }
        if let h=url.host, url.scheme=="https", h=="facebook.com" || h.hasSuffix(".facebook.com") {
            if webView===source {decisionHandler(.allow);return}
            if running.isEmpty && action.navigationType == .linkActivated {
                manual=true;show(true);status.stringValue="Facebook";source.load(URLRequest(url:url))
            }
        }
        // User-activated public Radar links open in the default browser.
        if webView===dashboard, url.scheme=="https", action.navigationType == .linkActivated,
           let h=url.host, h != "facebook.com", !h.hasSuffix(".facebook.com") {
            NSWorkspace.shared.open(url)
        }
        decisionHandler(.cancel)
    }
    func api(_ payload:Object?=nil) async throws -> Object {
        var req=URLRequest(url:base.appendingPathComponent("native"),cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:8)
        req.setValue(secret,forHTTPHeaderField:"X-Aqua")
        if let obj=payload {
            req.httpMethod="POST"
            req.setValue("application/json",forHTTPHeaderField:"Content-Type")
            req.httpBody=try JSONSerialization.data(withJSONObject:obj)
        }
        let (data,response)=try await URLSession.shared.data(for:req)
        guard (response as? HTTPURLResponse)?.statusCode==200,let result=try JSONSerialization.jsonObject(with:data) as? Object else {throw URLError(.badServerResponse)}
        return result
    }
    func loop() async {
        while !Task.isCancelled {
            do {
                let job=try await api()
                try await step(job)
            } catch {
                if !running.isEmpty {
                    _ = try? await api(["token":running,"done":true,"message":"Lỗi đọc Facebook. Kiểm tra mạng và bấm Tiếp tục."])
                }
            }
            try? await Task.sleep(nanoseconds:1_250_000_000)
        }
    }
    func step(_ job:Object) async throws {
        guard let token=job["token"] as? String,let link=job["url"] as? String,let url=URL(string:link) else {
            if !running.isEmpty {source.stopLoading();running="";groupURL=nil;show(false)}
            return
        }
        if token != running {
            running=token;groupURL=url;idle=0;stalled=0;waiting=0;tries=[:];seenOnPage=[];started=Date()
            manual=false;show(true);status.stringValue="Facebook · Đang tải nhóm"
            source.load(URLRequest(url:url))
            return
        }
        var reply:Object=["token":token]
        if source.isLoading {
            if Date().timeIntervalSince(started)<60 {return}
            reply["done"]=true;reply["message"]="Facebook tải quá lâu. Bấm Tiếp tục để thử lại."
        } else {
            started=Date()
            if manual && source.url?.path == "/" {status.stringValue="Bấm Quay về nhóm";return}
            var args=job
            args["group"]=url.lastPathComponent
            args["tries"]=tries
            let result=try await source.callAsyncJavaScript(script,arguments:args,in:nil,contentWorld:.defaultClient)
            guard let state=result as? Object else {throw URLError(.cannotParseResponse)}
            if let msg=state["error"] as? String {
                reply["done"]=true;reply["message"]=msg
            } else if state["login"] as? Bool == true {
                manual=true
                status.stringValue="Đăng nhập hoặc xác minh tại đây"
                reply["message"]="Hoàn tất yêu cầu Facebook trong khung bên phải."
            } else if state["waiting"] as? Bool == true {
                waiting+=1
                if waiting>22 {
                    reply["done"]=true;reply["message"]="Không thấy bảng tin nhóm. Kiểm tra quyền truy cập."
                } else {return}
            } else if let id=state["expand"] as? String {
                tries[id,default:0]+=1
                // Save cards read before expanding a later post.
                reply["rows"]=state["rows"] ?? []
                seenOnPage.formUnion(state["observed"] as? [String] ?? [])
            } else {
                waiting=0;manual=false;status.stringValue="Facebook · Đang thu thập"
                let before=seenOnPage.count
                seenOnPage.formUnion(state["observed"] as? [String] ?? [])
                idle=before==seenOnPage.count ? idle+1 : 0
                stalled=(state["moved"] as? Bool == true || before != seenOnPage.count) ? 0 : stalled+1
                reply["rows"]=state["rows"] ?? []
                if stalled>=32 || idle>=64 {
                    reply["done"]=true;reply["message"]="Facebook không tải thêm bài có ID sau khi cuộn. Đã kiểm tra \(seenOnPage.count) bài trong lượt này; bấm Tiếp tục để thử lại."
                } else if idle>=5 {
                    reply["message"]="Đang cuộn tìm thêm bài · đã thấy \(seenOnPage.count) ID…"
                }
            }
        }
        _ = try await api(reply)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool{true}
    func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply {
        guard video?.busy==true else {return .terminateNow}
        let alert=NSAlert()
        alert.messageText="Đang xuất video"
        alert.informativeText="Thoát lúc này sẽ hủy video đang xuất."
        alert.addButton(withTitle:"Tiếp tục xuất")
        alert.addButton(withTitle:"Thoát")
        if alert.runModal() == .alertSecondButtonReturn {return .terminateNow}
        window.makeKeyAndOrderFront(nil)
        return .terminateCancel
    }
    func applicationWillTerminate(_ notification:Notification){
        worker?.cancel()
        if server.isRunning {server.terminate()}
    }
}
@main struct Main { @MainActor static func main() {
let app=NSApplication.shared
let delegate=Aqua()
app.setActivationPolicy(.regular)
app.delegate=delegate
app.run()
}}
