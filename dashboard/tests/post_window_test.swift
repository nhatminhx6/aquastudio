import Cocoa
import WebKit

// Real windows, but the pages fail or stay blank unless a link is given to look at by hand.
@main struct Test { @MainActor static func main() async {
    let app=NSApplication.shared
    app.setActivationPolicy(.accessory)
    func url(_ s:String)->URL {URL(string:s)!}
    precondition(PostWindow.shows(url("https://www.facebook.com/groups/1/posts/2/")))
    for bad in ["https://developers.facebook.com/apps/","https://www.google.com/groups/1","http://www.facebook.com/groups/1","https://notfacebook.com/groups/1","https://facebook.com.evil.vn/groups/1"] {
        precondition(!PostWindow.shows(url(bad)),bad)
    }
    let main=NSWindow(contentRect:NSRect(x:0,y:0,width:1200,height:800),styleMask:[.titled],backing:.buffered,defer:false)
    main.isReleasedWhenClosed=false
    main.center();main.orderFront(nil)
    let post=PostWindow(parent:main)
    var opened=[URL]()
    post.openInBrowser={opened.append($0)}
    let link=url(CommandLine.arguments.dropFirst().first ?? "https://www.facebook.com/groups/1/posts/2/")
    let store=WKWebsiteDataStore.nonPersistent()
    post.open(link,store:store)
    let first=post.web
    precondition(post.panel!.isVisible && main.childWindows==[post.panel!])
    precondition(first!.configuration.websiteDataStore===store)
    post.open(link,store:store)
    precondition(main.childWindows?.count==1 && post.web !== first,"a second post reuses the popup")
    if CommandLine.arguments.count>1 {
        print("window",post.panel!.windowNumber);fflush(stdout)
        try? await Task.sleep(for:.seconds(12))
        print("page",post.web?.url?.absoluteString ?? "-",post.web?.title ?? "-")
    }
    post.browse()
    precondition(opened.count==1 && PostWindow.onFacebook(opened[0]))
    precondition(post.panel==nil && post.web==nil && (main.childWindows ?? []).isEmpty,"closed with its page")
    post.open(link,store:store)
    precondition(post.panel!.isVisible,"opens again after closing")
    post.close()
    print("post window ok",opened[0])
}}
