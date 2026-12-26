import Cocoa
import CoreImage
import WebKit

/// Facebook sign-ins, one cookie store each. aquaintel/accounts.js lists and switches them through the
/// "facebook" message handler. Passwords never pass through here, only Facebook's own page sees them.
@MainActor
final class Accounts: NSObject, WKScriptMessageHandlerWithReply {
    struct Account: Codable {
        var id:String
        var name:String
    }
    /// The sign-in from before accounts existed lives in WebKit's default store.
    static let first="default"
    private(set) var list:[Account]
    private(set) var current:String
    private let host:String
    private let defaults:UserDefaults
    private weak var window:NSWindow?
    /// Called after the current account changes. True when it still has to sign in.
    var switched:(Bool)->Void = {_ in}

    var name:String {list.first {$0.id==current}!.name}
    var store:WKWebsiteDataStore {store(current)}
    /// WebKit drops cookies it has not written yet when a store closes, so each one stays open.
    private var open=[String:WKWebsiteDataStore]()

    init(window:NSWindow?,host:String,defaults:UserDefaults = .standard) {
        self.window=window
        self.host=host
        self.defaults=defaults
        let saved=defaults.data(forKey:"facebookAccounts").flatMap {try? JSONDecoder().decode([Account].self,from:$0)} ?? []
        let accounts=saved.contains {$0.id==Self.first} ? saved : [Account(id:Self.first,name:"Tài khoản 1")]+saved
        let chosen=defaults.string(forKey:"facebookAccount") ?? Self.first
        list=accounts
        current=accounts.contains {$0.id==chosen} ? chosen : Self.first
    }

    func connect(_ web:WKWebView) {
        web.configuration.userContentController.addScriptMessageHandler(self,contentWorld:.page,name:"facebook")
    }

    func store(_ id:String)->WKWebsiteDataStore {
        if let kept=open[id] {return kept}
        guard id != Self.first,let key=UUID(uuidString:id) else {return .default()}
        let store=WKWebsiteDataStore(forIdentifier:key)
        open[id]=store
        return store
    }
    static func signedIn(_ store:WKWebsiteDataStore) async->Bool {
        await store.httpCookieStore.allCookies().contains {
            $0.name=="c_user" && !$0.value.isEmpty && ($0.domain=="facebook.com" || $0.domain.hasSuffix(".facebook.com"))
        }
    }

    func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage,
                               replyHandler:@escaping @MainActor @Sendable (Any?,String?)->Void) {
        guard message.frameInfo.isMainFrame,message.frameInfo.securityOrigin.host==host,
              let body=message.body as? [String:Any],let action=body["action"] as? String else {
            replyHandler(nil,"Yêu cầu tài khoản không hợp lệ.");return
        }
        let id=body["id"] as? String ?? ""
        Task {
            switch action {
            case "list": break
            case "cache": replyHandler(await Self.cacheSize(),nil);return
            case "clearCache": await clearCache();replyHandler(await Self.cacheSize(),nil);return
            case "qr": replyHandler(Self.qr(body["text"] as? String ?? ""),nil);return
            case "add": if let name=ask("Thêm tài khoản Facebook","Đặt tên để dễ nhận ra. Sau đó đăng nhập trong khung Facebook.","Tài khoản \(list.count+1)") {await add(name)}
            case "use": await use(id)
            case "rename":
                if let old=list.first(where:{$0.id==id}),let name=ask("Đổi tên tài khoản","Tên này chỉ hiện trong AquaIntel.",old.name) {rename(id,name)}
            case "remove": if confirmRemoval(id) {await remove(id)}
            default: replyHandler(nil,"Yêu cầu tài khoản không hợp lệ.");return
            }
            replyHandler(await state(),nil)
        }
    }

    func state() async->[[String:Any]] {
        var rows=[[String:Any]]()
        for item in list {
            rows.append(["id":item.id,"name":item.name,"current":item.id==current,
                         "removable":item.id != Self.first && item.id != current,
                         "signedIn":await Self.signedIn(store(item.id))])
        }
        return rows
    }
    func add(_ name:String) async {
        let item=Account(id:UUID().uuidString,name:name)
        list.append(item)
        await use(item.id)
    }
    func use(_ id:String) async {
        guard id != current,list.contains(where:{$0.id==id}) else {return}
        current=id
        save()
        let ready=await Self.signedIn(store)
        // A second click may have moved on while the cookies loaded.
        if current==id {switched(!ready)}
    }
    func rename(_ id:String,_ name:String) {
        guard let i=list.firstIndex(where:{$0.id==id}) else {return}
        list[i].name=name
        save()
    }
    func remove(_ id:String) async {
        guard id != Self.first,id != current,list.contains(where:{$0.id==id}),let key=UUID(uuidString:id) else {return}
        list.removeAll {$0.id==id}
        save()
        // Clearing works even if WebKit still holds the store open. Dropping its folder may not.
        await store(id).removeData(ofTypes:WKWebsiteDataStore.allWebsiteDataTypes(),modifiedSince:.distantPast)
        open[id]=nil
        try? await WKWebsiteDataStore.remove(forIdentifier:key)
    }
    /// Images, videos and scripts Facebook lets a browser keep. Sign-ins are stored elsewhere and stay.
    func clearCache() async {
        for item in list {
            await store(item.id).removeData(ofTypes:[WKWebsiteDataTypeDiskCache,WKWebsiteDataTypeMemoryCache],modifiedSince:.distantPast)
        }
    }
    /// Bytes on disk. WebKit has no call for this, so it counts the cache folder of every store.
    static func cacheSize() async->Int {
        await Task.detached {
            let files=FileManager.default,app=Bundle.main.bundleIdentifier ?? ProcessInfo.processInfo.processName
            let library=files.urls(for:.libraryDirectory,in:.userDomainMask)[0]
            let stores=library.appending(path:"WebKit/\(app)/WebsiteDataStore")
            let folders=[library.appending(path:"Caches/\(app)/WebKit/NetworkCache")]
                + ((try? files.contentsOfDirectory(at:stores,includingPropertiesForKeys:nil)) ?? []).map {$0.appending(path:"NetworkCache")}
            var total=0
            for folder in folders {
                let found=files.enumerator(at:folder,includingPropertiesForKeys:[.totalFileAllocatedSizeKey])
                while let file=found?.nextObject() as? URL {
                    total+=(try? file.resourceValues(forKeys:[.totalFileAllocatedSizeKey]))?.totalFileAllocatedSize ?? 0
                }
            }
            return total
        }.value
    }
    /// A PNG in base64 for the iPhone pairing code. The page has no QR maker of its own.
    static func qr(_ text:String)->String? {
        guard !text.isEmpty,let filter=CIFilter(name:"CIQRCodeGenerator") else {return nil}
        filter.setValue(Data(text.utf8),forKey:"inputMessage")
        filter.setValue("M",forKey:"inputCorrectionLevel")
        guard let image=filter.outputImage?.transformed(by:CGAffineTransform(scaleX:8,y:8)),
              let pixels=CIContext().createCGImage(image,from:image.extent) else {return nil}
        return NSBitmapImageRep(cgImage:pixels).representation(using:.png,properties:[:])?.base64EncodedString()
    }
    private func save() {
        defaults.set(try? JSONEncoder().encode(list),forKey:"facebookAccounts")
        defaults.set(current,forKey:"facebookAccount")
        window?.subtitle="Facebook: "+name
    }

    private func ask(_ title:String,_ detail:String,_ value:String)->String? {
        let alert=NSAlert()
        alert.messageText=title
        alert.informativeText=detail
        alert.addButton(withTitle:"Lưu")
        alert.addButton(withTitle:"Hủy")
        let field=NSTextField(string:value)
        field.frame=NSRect(x:0,y:0,width:260,height:24)
        alert.accessoryView=field
        alert.window.initialFirstResponder=field
        guard alert.runModal() == .alertFirstButtonReturn else {return nil}
        let name=String(field.stringValue.trimmingCharacters(in:.whitespacesAndNewlines).prefix(40))
        return name.isEmpty ? value : name
    }
    private func confirmRemoval(_ id:String)->Bool {
        guard id != Self.first,id != current,let item=list.first(where:{$0.id==id}) else {return false}
        let alert=NSAlert()
        alert.messageText="Xóa \(item.name) khỏi AquaIntel?"
        alert.informativeText="Phiên đăng nhập trên máy này sẽ bị xóa. Tài khoản Facebook và các bài đã lưu vẫn còn."
        alert.addButton(withTitle:"Hủy")
        alert.addButton(withTitle:"Xóa")
        return alert.runModal() == .alertSecondButtonReturn
    }
}
