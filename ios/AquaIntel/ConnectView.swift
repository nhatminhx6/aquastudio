import SwiftUI

/// The Mac mini and whether it answers.
struct ConnectView: View {
    private enum Status { case asking, good(Date), bad(String) }

    @Environment(Mac.self) private var mac
    @State private var status = Status.asking

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    ScreenTitle(text: "Máy chủ")
                    card
                    Button("Kiểm tra kết nối") { Task { await test() } }.buttonStyle(Soft()).disabled(asking)
                    Text("Dữ liệu nằm trên Mac mini. App tự tải lại mỗi khi anh mở, ở đâu có mạng cũng xem được.")
                        .font(.footnote).foregroundStyle(Paint.muted)
                }
                .padding(.horizontal, 20).padding(.top, 8).padding(.bottom, 28)
            }
            .background(Paint.ground)
            .plainTop()
        }
        .task(id: mac.changes) { await test() }
    }

    private var asking: Bool { if case .asking = status { true } else { false } }

    private var card: some View {
        VStack(alignment: .leading, spacing: 0) {
            Image(systemName: "macmini").symbolRenderingMode(.monochrome).font(.system(size: 36, weight: .light)).foregroundStyle(Paint.bright).accessibilityHidden(true)
            Text(Mac.name).font(.title2.bold()).foregroundStyle(.white).padding(.top, 18)
            Text(mac.server?.host ?? "").font(.footnote).foregroundStyle(Paint.deepText).padding(.top, 2)
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                switch status {
                case .asking: ProgressView().controlSize(.mini).tint(.white); Text("Đang kiểm tra")
                case .good(let date): dot(Paint.bright); Text("Đang kết nối, kiểm tra lúc \(Show.time(date))")
                case .bad(let text): dot(.orange); Text(text)
                }
            }
            .font(.subheadline).foregroundStyle(Paint.deepText).padding(.top, 5)
        }
        .padding(22).frame(maxWidth: .infinity, alignment: .leading)
        .background(Paint.deep, in: .rect(cornerRadius: 22))
        .accessibilityElement(children: .combine)
    }

    private func dot(_ color: Color) -> some View { Circle().fill(color).frame(width: 8, height: 8) }

    private func test() async {
        status = .asking
        do {
            let _: Done = try await mac.call("/hello")
            status = .good(.now)
        } catch { if let text = words(error) { status = .bad(text) } }
    }
}

/// What a build without Server.xcconfig shows.
struct MissingServer: View {
    var body: some View {
        ContentUnavailableView {
            Label("Chưa có địa chỉ Mac mini", systemImage: "macmini")
        } description: {
            Text("Mở iphone_server.command trên Mac mini, chép file Server.xcconfig vào thư mục ios của dự án rồi build lại app.")
        }
    }
}
