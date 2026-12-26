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
    var accounts: Accounts!
    var pane: NSView!
    var video: VideoEditor?
    var post: PostWindow!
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
    var activity: NSObjectProtocol?
    let status = NSTextField(labelWithString:"Facebook")
    let retry = NSButton(title:"Tải lại",target:nil,action:nil)
    let back = NSButton(title:"Quay về nhóm",target:nil,action:nil)
    let close = NSButton(title:"Đóng",target:nil,action:nil)
    var edge: NSLayoutConstraint!
    var shown = false
    var asking = false
    var hunting = false
    var groupURL: URL?
    var arrived = false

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
        let view = NSMenu(title:"Hiển thị")
        let toggle = view.addItem(withTitle:"Hiện hoặc ẩn khung Facebook",action:#selector(toggleFacebook),keyEquivalent:"f")
        toggle.keyEquivalentModifierMask=[.command,.shift]
        toggle.target=self
        menu.addItem(withTitle:"Hiển thị",action:nil,keyEquivalent:"").submenu=view
        NSApp.mainMenu=menu
        window=NSWindow(contentRect:NSRect(x:0,y:0,width:1200,height:800),styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title="AquaIntel"
        window.isReleasedWhenClosed=false
        window.minSize=NSSize(width:850,height:550)
        let rootView=window.contentView!
        dashboard=WKWebView(frame:.zero)
        pane=NSView()
        accounts=Accounts(window:window,host:base.host!)
        accounts.switched={[weak self] signIn in self?.changeAccount(signIn:signIn)}
        accounts.connect(dashboard)
        window.subtitle="Facebook: "+accounts.name
        activity=ProcessInfo.processInfo.beginActivity(options:.userInitiatedAllowingIdleSystemSleep,reason:"Thu thập nhóm theo lịch")
        dashboard.navigationDelegate=self
        // The dashboard sits on top, so a scan keeps running behind it at full size.
        for v in [pane!,dashboard!] as [NSView] {
            v.translatesAutoresizingMaskIntoConstraints=false
            rootView.addSubview(v)
            v.topAnchor.constraint(equalTo:rootView.topAnchor).isActive=true
            v.bottomAnchor.constraint(equalTo:rootView.bottomAnchor).isActive=true
        }
        let buttons=NSStackView(views:[retry,back,close])
        buttons.spacing=6
        for v in [status,buttons] as [NSView] {
            v.translatesAutoresizingMaskIntoConstraints=false
            pane.addSubview(v)
        }
        retry.target=self
        retry.action=#selector(reloadFacebook)
        status.lineBreakMode = .byTruncatingTail
        status.setContentCompressionResistancePriority(.defaultLow,for:.horizontal)
        back.target=self
        back.action=#selector(returnToGroup)
        close.target=self
        close.action=#selector(closeFacebook)
        edge=dashboard.trailingAnchor.constraint(equalTo:rootView.trailingAnchor)
        NSLayoutConstraint.activate([
            dashboard.leadingAnchor.constraint(equalTo:rootView.leadingAnchor),
            edge,
            pane.trailingAnchor.constraint(equalTo:rootView.trailingAnchor),
            status.leadingAnchor.constraint(equalTo:pane.leadingAnchor,constant:12),
            status.topAnchor.constraint(equalTo:pane.topAnchor,constant:12),
            status.trailingAnchor.constraint(lessThanOrEqualTo:buttons.leadingAnchor,constant:-6),
            buttons.trailingAnchor.constraint(equalTo:pane.trailingAnchor,constant:-8),
            buttons.centerYAnchor.constraint(equalTo:status.centerYAnchor)
        ])
        mountSource()
        width=pane.widthAnchor.constraint(equalToConstant:680)
        width.isActive=true
        arrange()
        post=PostWindow(parent:window)
        video=VideoEditor(web:dashboard,window:window,host:base.host!)
        dashboard.load(URLRequest(url:base))
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
    }
    /// A web view keeps the cookie store it was made with, so each account needs a new one.
    func mountSource() {
        if let old=source {
            old.navigationDelegate=nil
            old.stopLoading()
            old.removeFromSuperview()
        }
        let config=WKWebViewConfiguration()
        config.websiteDataStore=accounts.store
        source=WKWebView(frame:.zero,configuration:config)
        keepAwake(source)
        source.navigationDelegate=self
        source.translatesAutoresizingMaskIntoConstraints=false
        pane.addSubview(source)
        NSLayoutConstraint.activate([
            source.topAnchor.constraint(equalTo:pane.topAnchor,constant:42),
            source.bottomAnchor.constraint(equalTo:pane.bottomAnchor),
            source.leadingAnchor.constraint(equalTo:pane.leadingAnchor),
            source.trailingAnchor.constraint(equalTo:pane.trailingAnchor)
        ])
    }
    /// A running scan reloads its group as the new account. Posts already saved are skipped.
    func changeAccount(signIn:Bool) {
        post.close()
        mountSource()
        idle=0;stalled=0;waiting=0;tries=[:];seenOnPage=[];started=Date();arrived=false
        manual=signIn
        asking=signIn && !running.isEmpty
        if signIn {
            status.stringValue="Đăng nhập "+accounts.name
            source.load(URLRequest(url:URL(string:"https://www.facebook.com/")!))
        } else {
            status.stringValue="Facebook"
            if let url=groupURL {source.load(URLRequest(url:url))}
        }
        show(signIn)
    }
    /// WebKit suspends a page whose window is covered, so the feed stops loading while the user works
    /// in another app. There is no public switch for this. Without it the scan waits, see scan.js.
    func keepAwake(_ web:WKWebView) {
        let name=NSSelectorFromString("_setWindowOcclusionDetectionEnabled:")
        guard web.responds(to:name) else {return}
        typealias Setter = @convention(c) (NSObject,Selector,Bool)->Void
        unsafeBitCast(web.method(for:name),to:Setter.self)(web,name,false)
    }
    var width:NSLayoutConstraint!
    func show(_ visible:Bool) {
        shown=visible
        arrange()
    }
    func arrange() {
        // A hidden view puts the page to sleep. Behind the dashboard it stays awake.
        pane.isHidden = !shown && running.isEmpty
        back.isHidden = groupURL==nil
        width.constant=min(680,window.frame.width*0.58)
        edge.constant=shown ? -width.constant : 0
    }
    @objc func closeFacebook(){show(false)}
    @objc func toggleFacebook(){
        if source.url==nil && running.isEmpty {
            manual=true;status.stringValue="Facebook"
            source.load(URLRequest(url:URL(string:"https://www.facebook.com/")!))
        }
        show(!shown)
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
    func webView(_ webView:WKWebView,didCommit navigation:WKNavigation!) {if webView===source {arrived=true}}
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
        if webView===source, url.scheme=="https", let h=url.host, h=="facebook.com" || h.hasSuffix(".facebook.com") {
            decisionHandler(.allow);return
        }
        // Posts open in a popup, or in the default browser with Cmd held. Every other link goes to the browser.
        // The Facebook pane is only for signing in and scanning.
        if webView===dashboard, url.scheme=="https", action.navigationType == .linkActivated {
            if PostWindow.shows(url) && !action.modifierFlags.contains(.command) {post.open(url,store:accounts.store)}
            else {NSWorkspace.shared.open(url)}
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
            // Hunting only looks at the top of each group, so a slow tick would be most of the visit.
            try? await Task.sleep(nanoseconds:hunting ? 500_000_000 : 1_250_000_000)
        }
    }
    func step(_ job:Object) async throws {
        guard let token=job["token"] as? String,let link=job["url"] as? String,let url=URL(string:link) else {
            hunting=false
            if !running.isEmpty {source.stopLoading();running="";groupURL=nil;if asking {asking=false;show(false)} else {arrange()}}
            return
        }
        if token != running {
            hunting=job["hunt"] as? Bool == true;arrived=false
            running=token;groupURL=url;idle=0;stalled=0;waiting=0;tries=[:];seenOnPage=[];started=Date()
            if manual || asking {shown=false}
            manual=false;asking=false;arrange();status.stringValue="Facebook · Đang tải nhóm"
            source.load(URLRequest(url:url))
            return
        }
        var reply:Object=["token":token]
        // Posts are readable long before Facebook finishes loading. Until the new page arrives, the old one is still there.
        if source.isLoading && !(hunting && arrived) {
            if Date().timeIntervalSince(started)<60 {return}
            reply["done"]=true;reply["message"]="Facebook tải quá lâu. Bấm Tiếp tục để thử lại."
        } else {
            if !source.isLoading {started=Date()}
            if manual && source.url?.path.hasPrefix("/groups/") != true {
                status.stringValue="Đăng nhập xong thì bấm Quay về nhóm"
                reply["message"]="Đăng nhập Facebook trong khung bên phải, xong thì bấm Quay về nhóm."
                _ = try await api(reply)
                return
            }
            var args=job
            args["group"]=url.lastPathComponent
            args["tries"]=tries
            args["waited"]=waiting
            let web=source!
            let result:Any?
            do {result=try await web.callAsyncJavaScript(script,arguments:args,in:nil,contentWorld:.defaultClient)}
            catch {
                if web !== source {return}
                // A page still being built can fail to answer. Try again before giving up on the group.
                waiting+=1
                if hunting && waiting<=20 {return}
                throw error
            }
            // The account changed meanwhile. The new page reads these posts again.
            if web !== source {return}
            guard let state=result as? Object else {throw URLError(.cannotParseResponse)}
            // Rows only come from the group's own feed, so the title is that group's name.
            if state["rows"] != nil, let title=source.title {reply["title"]=title}
            if let msg=state["error"] as? String {
                reply["done"]=true;reply["message"]=msg
            } else if state["login"] as? Bool == true {
                manual=true
                if !asking {asking=true;show(true)}
                status.stringValue="Đăng nhập hoặc xác minh tại đây"
                reply["message"]="Hoàn tất yêu cầu Facebook trong khung bên phải."
            } else if state["paused"] as? Bool == true {
                status.stringValue="Facebook · Tạm chờ"
                reply["message"]="Tạm chờ vì cửa sổ AquaIntel đang thu nhỏ hoặc ẩn. Mở lại cửa sổ để quét tiếp."
            } else if state["waiting"] as? Bool == true {
                waiting+=1
                if waiting>(hunting ? 55 : 22) {
                    reply["done"]=true;reply["message"]="Không thấy bảng tin nhóm. Kiểm tra quyền truy cập."
                } else {return}
            } else if let id=state["expand"] as? String {
                tries[id,default:0]+=1
                // Save cards read before expanding a later post.
                reply["rows"]=state["rows"] ?? []
                seenOnPage.formUnion(state["observed"] as? [String] ?? [])
            } else {
                if asking {asking=false;show(false)}
                waiting=0;manual=false;status.stringValue="Facebook · Đang thu thập"
                let before=seenOnPage.count
                seenOnPage.formUnion(state["observed"] as? [String] ?? [])
                idle=before==seenOnPage.count ? idle+1 : 0
                stalled=(state["moved"] as? Bool == true || before != seenOnPage.count) ? 0 : stalled+1
                reply["rows"]=state["rows"] ?? []
                if stalled>=(hunting ? 80 : 32) || idle>=(hunting ? 160 : 64) {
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
