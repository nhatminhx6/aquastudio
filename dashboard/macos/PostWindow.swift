import Cocoa
import WebKit

/// A popup over the main window that shows one Facebook post, signed in as the current account.
@MainActor
final class PostWindow: NSObject, WKNavigationDelegate, WKUIDelegate, NSWindowDelegate {
    private weak var parent:NSWindow?
    private(set) var panel:NSPanel?
    private(set) var web:WKWebView?
    private var post:URL?
    private let back=NSButton(title:"‹ Quay lại",target:nil,action:nil)
    private let status=NSTextField(labelWithString:"")
    private var watching=[NSKeyValueObservation]()
    /// Replaced in tests.
    var openInBrowser:(URL)->Void = {NSWorkspace.shared.open($0)}

    init(parent:NSWindow?) {self.parent=parent}

    static func onFacebook(_ url:URL)->Bool {
        guard url.scheme=="https",let host=url.host else {return false}
        return host=="facebook.com" || host.hasSuffix(".facebook.com")
    }
    /// Group and post links. Other Facebook links, like the developer pages, belong in the browser.
    static func shows(_ url:URL)->Bool {onFacebook(url) && url.path.hasPrefix("/groups/")}

    func open(_ url:URL,store:WKWebsiteDataStore) {
        post=url
        let panel=self.panel ?? makePanel()
        // A web view keeps the store it was made with, and a new one also starts with a clean history.
        dropWeb()
        let config=WKWebViewConfiguration()
        config.websiteDataStore=store
        let web=WKWebView(frame:.zero,configuration:config)
        web.navigationDelegate=self
        web.uiDelegate=self
        web.allowsBackForwardNavigationGestures=true
        web.translatesAutoresizingMaskIntoConstraints=false
        let content=panel.contentView!
        content.addSubview(web)
        NSLayoutConstraint.activate([
            web.topAnchor.constraint(equalTo:content.topAnchor,constant:42),
            web.bottomAnchor.constraint(equalTo:content.bottomAnchor),
            web.leadingAnchor.constraint(equalTo:content.leadingAnchor),
            web.trailingAnchor.constraint(equalTo:content.trailingAnchor)
        ])
        self.web=web
        watching=[
            web.observe(\.canGoBack,options:[.initial,.new]) {[weak self] _,_ in MainActor.assumeIsolated {self?.refresh()}},
            web.observe(\.isLoading,options:[.initial,.new]) {[weak self] _,_ in MainActor.assumeIsolated {self?.refresh()}}
        ]
        web.load(URLRequest(url:url))
        panel.makeKeyAndOrderFront(nil)
        panel.makeFirstResponder(web)
    }
    func close() {panel?.close()}

    private func makePanel()->NSPanel {
        let size=parent?.frame.size ?? NSSize(width:1200,height:800)
        let made=NSPanel(contentRect:NSRect(x:0,y:0,width:min(820,size.width*0.8),height:max(480,size.height*0.88)),
                         styleMask:[.titled,.closable,.resizable],backing:.buffered,defer:false)
        made.title="Bài viết Facebook"
        made.isReleasedWhenClosed=false
        made.hidesOnDeactivate=false
        made.minSize=NSSize(width:480,height:400)
        made.delegate=self
        let browser=NSButton(title:"Mở bằng web ↗",target:self,action:#selector(browse))
        browser.toolTip="Mở trang này trong trình duyệt mặc định"
        let done=NSButton(title:"Đóng",target:self,action:#selector(dismiss))
        done.keyEquivalent="w"
        done.keyEquivalentModifierMask = .command
        back.target=self
        back.action=#selector(goBack)
        status.textColor = .secondaryLabelColor
        status.lineBreakMode = .byTruncatingTail
        status.setContentCompressionResistancePriority(.defaultLow,for:.horizontal)
        let left=NSStackView(views:[back,status]),right=NSStackView(views:[browser,done])
        let content=made.contentView!
        for v in [left,right] {
            v.translatesAutoresizingMaskIntoConstraints=false
            content.addSubview(v)
            v.centerYAnchor.constraint(equalTo:content.topAnchor,constant:21).isActive=true
        }
        NSLayoutConstraint.activate([
            left.leadingAnchor.constraint(equalTo:content.leadingAnchor,constant:12),
            left.trailingAnchor.constraint(lessThanOrEqualTo:right.leadingAnchor,constant:-8),
            right.trailingAnchor.constraint(equalTo:content.trailingAnchor,constant:-8)
        ])
        if let parent {
            made.setFrameOrigin(NSPoint(x:parent.frame.midX-made.frame.width/2,y:parent.frame.midY-made.frame.height/2))
            // Stays above the list, so another post can be picked while this one is open.
            parent.addChildWindow(made,ordered:.above)
        } else {made.center()}
        panel=made
        return made
    }
    private func refresh() {
        back.isHidden = web?.canGoBack != true
        status.stringValue = web?.isLoading==true ? "Đang tải…" : ""
    }
    private func dropWeb() {
        watching=[]
        web?.navigationDelegate=nil
        web?.uiDelegate=nil
        web?.stopLoading()
        web?.removeFromSuperview()
        web=nil
    }
    @objc func browse() {
        // A sign-in page is no use in the browser, which has its own sign-in.
        let page=web?.url.flatMap {url in
            Self.onFacebook(url) && !["/login","/checkpoint"].contains(where:{url.path.hasPrefix($0)}) ? url : nil
        }
        if let url=page ?? post {openInBrowser(url);close()}
    }
    @objc private func goBack() {web?.goBack()}
    @objc private func dismiss() {close()}
    /// Dropping the page also stops any video still playing in it.
    func windowWillClose(_ notification:Notification) {
        dropWeb()
        if let panel {parent?.removeChildWindow(panel)}
        panel=nil
    }

    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url=action.request.url else {decisionHandler(.cancel);return}
        // Facebook embeds its verification provider in a cross-origin frame.
        if action.targetFrame?.isMainFrame==false {
            decisionHandler(url.scheme=="https" || ["about:blank","about:srcdoc"].contains(url.absoluteString) ? .allow : .cancel)
            return
        }
        // l.facebook.com only forwards to other sites.
        if Self.onFacebook(url),url.host != "l.facebook.com" {decisionHandler(.allow);return}
        if url.scheme=="https",action.navigationType == .linkActivated {openInBrowser(url)}
        decisionHandler(.cancel)
    }
    /// Links that ask for a new tab stay in this popup.
    func webView(_ webView:WKWebView,createWebViewWith configuration:WKWebViewConfiguration,for action:WKNavigationAction,windowFeatures:WKWindowFeatures)->WKWebView? {
        if let url=action.request.url,Self.onFacebook(url),url.host != "l.facebook.com" {webView.load(URLRequest(url:url))}
        return nil
    }
    func webView(_ webView:WKWebView,didFailProvisionalNavigation navigation:WKNavigation!,withError error:Error) {
        let code=(error as NSError).code
        // Cancelled loads and links handed to the browser are not failures.
        if code != NSURLErrorCancelled && code != 102 {status.stringValue="Không tải được bài. Kiểm tra mạng hoặc bấm Mở bằng web."}
    }
}
