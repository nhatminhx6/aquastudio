import Cocoa
import WebKit

import Network

/// Answers every request with one cacheable 2 MB script.
final class Site: @unchecked Sendable {
    let listener:NWListener
    init() throws {
        listener=try NWListener(using:.tcp)
        listener.newConnectionHandler={link in
            link.start(queue:.global())
            link.receive(minimumIncompleteLength:1,maximumLength:65536) {data,_,_,_ in
                let page=String(decoding:data ?? Data(),as:UTF8.self).hasPrefix("GET / ")
                let body=page ? Data("<script src=big.js></script>".utf8) : Data(repeating:0x20,count:2_000_000)
                let head="HTTP/1.1 200 OK\r\nContent-Type: \(page ? "text/html" : "text/javascript")\r\nCache-Control: max-age=86400\r\nContent-Length: \(body.count)\r\nConnection: close\r\n\r\n"
                link.send(content:Data(head.utf8)+body,completion:.contentProcessed {_ in link.cancel()})
            }
        }
        listener.start(queue:.global())
    }
    func port() async->UInt16 {
        while listener.port==nil || listener.port==0 {try? await Task.sleep(for:.milliseconds(20))}
        return listener.port!.rawValue
    }
}

// Real WebKit stores with made-up cookies. Never opens Facebook.
@main struct Test { @MainActor static func main() async {
    _=NSApplication.shared
    let suite="aquaintel-accounts-test-\(UUID().uuidString)"
    let defaults=UserDefaults(suiteName:suite)!
    defer {defaults.removePersistentDomain(forName:suite)}
    func fresh()->Accounts {Accounts(window:nil,host:"127.0.0.1",defaults:defaults)}
    func signIn(_ store:WKWebsiteDataStore) async {
        await store.httpCookieStore.setCookie(HTTPCookie(properties:[.name:"c_user",.value:"1",.domain:".facebook.com",.path:"/",.secure:"TRUE",.expires:Date().addingTimeInterval(3600)])!)
    }
    let a=fresh()
    var prompts=[Bool]()
    a.switched={prompts.append($0)}
    precondition(a.current==Accounts.first && a.store===WKWebsiteDataStore.default())
    await a.add("Phụ")
    let second=a.current
    precondition(second != Accounts.first && prompts==[true])
    await signIn(a.store)
    let own=await Accounts.signedIn(a.store),shared=await Accounts.signedIn(.default())
    precondition(own)
    precondition(!shared,"accounts share cookies")
    // A made-up page big enough to be written to the disk cache of this test's own store.
    let site=try! Site()
    let config=WKWebViewConfiguration()
    config.websiteDataStore=a.store
    let web=WKWebView(frame:NSRect(x:0,y:0,width:100,height:100),configuration:config)
    let before=await Accounts.cacheSize()
    web.load(URLRequest(url:URL(string:"http://127.0.0.1:\(await site.port())/")!))
    var full=before
    for _ in 0..<40 where full<before+1_000_000 {
        try? await Task.sleep(for:.milliseconds(250))
        full=await Accounts.cacheSize()
    }
    precondition(full>=before+1_000_000,"nothing was cached")
    await a.clearCache()
    let cleared=await Accounts.cacheSize(),kept=await Accounts.signedIn(a.store)
    precondition(cleared<full-1_000_000,"the cache survives clearing")
    precondition(kept,"clearing the cache must not sign out")
    await a.use(Accounts.first)
    await a.use(second)
    precondition(prompts==[true,true,false],"a kept sign-in must not ask again")
    a.rename(second,"Nick 2")
    let b=fresh()
    precondition(b.current==second && b.name=="Nick 2","the choice is lost on restart")
    await b.remove(second)
    await b.remove(Accounts.first)
    precondition(b.list.count==2,"the account in use and the first one must stay")
    await b.use(Accounts.first)
    await b.remove(second)
    precondition(b.list.count==1)
    let left=await Accounts.signedIn(WKWebsiteDataStore(forIdentifier:UUID(uuidString:second)!))
    precondition(!left,"cookies survive removal")
    try? await WKWebsiteDataStore.remove(forIdentifier:UUID(uuidString:second)!)
    print("accounts ok")
}}
