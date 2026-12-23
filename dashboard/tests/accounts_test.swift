import Cocoa
import WebKit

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
