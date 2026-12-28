import SwiftUI

@main
struct AquaIntelApp: App {
    private enum Tab { case store, posts, trade, favorites, mac }

    @State private var mac = Mac()
    @State private var tab = Tab.store
    /// Set while the app is out of sight. Notification Center and alerts do not count.
    @State private var away = false
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            Group {
                if mac.server == nil {
                    MissingServer()
                } else {
                    TabView(selection: $tab) {
                        StoreView(openPosts: { tab = .posts }, openTrade: { tab = .trade }).tabGround().tabItem { Label("Kho", systemImage: "cylinder.split.1x2").environment(\.symbolVariants, .none) }.tag(Tab.store)
                        PostsView().tabGround().tabItem { Label("Bài viết", systemImage: "text.alignleft").environment(\.symbolVariants, .none) }.tag(Tab.posts)
                        TradeView().tabGround().tabItem { Label("Buôn bán", systemImage: "bag").environment(\.symbolVariants, .none) }.tag(Tab.trade)
                        PostsView(favorites: true) { tab = .posts }.tabGround().tabItem { Label("Yêu thích", systemImage: "heart").environment(\.symbolVariants, .none) }.tag(Tab.favorites)
                        ConnectView().tabGround().tabItem { Label("Máy chủ", systemImage: "macmini").environment(\.symbolVariants, .none) }.tag(Tab.mac)
                    }
                }
            }
            .environment(mac)
            .onChange(of: phase) { _, now in
                if now == .background { away = true }
                else if now == .active, away { away = false; mac.changed() }
            }
        }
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
