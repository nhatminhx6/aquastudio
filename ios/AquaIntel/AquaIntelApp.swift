import SwiftUI

@main
struct AquaIntelApp: App {
    private enum Tab { case store, posts, trade, favorites, mac }

    @State private var mac = Mac()
    @State private var tab = Tab.store
    @State private var offered: Pairing?
    @State private var problem: String?

    var body: some Scene {
        WindowGroup {
            Group {
                if mac.pairing == nil {
                    NavigationStack { WelcomeView(offer: offer) }
                } else {
                    TabView(selection: $tab) {
                        StoreView(openPosts: { tab = .posts }, openTrade: { tab = .trade }).tabGround().tabItem { Label("Kho", systemImage: "cylinder.split.1x2").environment(\.symbolVariants, .none) }.tag(Tab.store)
                        PostsView().tabGround().tabItem { Label("Bài viết", systemImage: "text.alignleft").environment(\.symbolVariants, .none) }.tag(Tab.posts)
                        TradeView().tabGround().tabItem { Label("Buôn bán", systemImage: "bag").environment(\.symbolVariants, .none) }.tag(Tab.trade)
                        PostsView(favorites: true) { tab = .posts }.tabGround().tabItem { Label("Yêu thích", systemImage: "heart").environment(\.symbolVariants, .none) }.tag(Tab.favorites)
                        ConnectView(offer: offer).tabGround().tabItem { Label("Kết nối", systemImage: "laptopcomputer").environment(\.symbolVariants, .none) }.tag(Tab.mac)
                    }
                    .id(mac.pairing?.id)
                }
            }
            .environment(mac)
            .onOpenURL { offer($0.absoluteString) }
            // Any page can open an aquaintel:// link, so a new Mac is never accepted silently.
            .alert("Ghép nối với \(offered?.name ?? "Mac")?", isPresented: Binding { offered != nil } set: { if !$0 { offered = nil } }, presenting: offered) { pairing in
                Button("Hủy", role: .cancel) {}
                Button("Ghép nối") {
                    do { try mac.pair(pairing); tab = .store } catch { problem = error.localizedDescription }
                }
            } message: { _ in Text("Chỉ tiếp tục nếu anh vừa quét mã trên máy Mac của mình.") }
            .notice($problem)
        }
    }

    private func offer(_ link: String) {
        if let pairing = Pairing(link: link) { offered = pairing }
        else { problem = "Mã này không phải mã ghép nối AquaIntel." }
    }
}

extension View {
    func tabGround() -> some View { toolbarBackground(Paint.ground, for: .tabBar).toolbarBackground(.visible, for: .tabBar) }

    func notice(_ text: Binding<String?>) -> some View {
        alert("Chưa xong", isPresented: Binding { text.wrappedValue != nil } set: { if !$0 { text.wrappedValue = nil } }) {
            Button("Đóng", role: .cancel) {}
        } message: { Text(text.wrappedValue ?? "") }
    }
}

/// Fills a screen that could not load.
struct Unreachable: View {
    let text: String
    let retry: () async -> Void
    var body: some View {
        ContentUnavailableView {
            Label("Chưa đọc được dữ liệu", systemImage: "wifi.exclamationmark")
        } description: { Text(text) } actions: {
            Button("Thử lại") { Task { await retry() } }.buttonStyle(Soft()).frame(width: 220)
        }
    }
}
