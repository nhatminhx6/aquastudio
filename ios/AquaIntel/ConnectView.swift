import SwiftUI

/// The paired Mac.
struct ConnectView: View {
    private enum Status { case asking, good(Date), bad(String) }

    @Environment(Mac.self) private var mac
    @State private var status = Status.asking
    @State private var leaving = false
    let offer: (String) -> Void

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 30) {
                    VStack(alignment: .leading, spacing: 14) {
                        ScreenTitle(text: "Kết nối")
                        card
                        Button("Kiểm tra kết nối") { Task { await test() } }.buttonStyle(Soft()).disabled(asking)
                    }
                    VStack(alignment: .leading, spacing: 4) {
                        Heading(text: "Mac khác")
                        Line(title: "Dán mã đã chép", note: "Hoặc quét mã QR bằng Camera") { Icon(name: "qrcode") } trail: { Paste(offer: offer) }
                    }
                    VStack(alignment: .leading, spacing: 6) {
                        Heading(text: "Ngắt kết nối")
                        Text("iPhone sẽ quên máy Mac này. Dữ liệu trên Mac vẫn còn nguyên.").font(.subheadline).foregroundStyle(Paint.muted)
                        Button("Ngắt kết nối") { leaving = true }.buttonStyle(Soft(color: Paint.red)).padding(.top, 8)
                    }
                }
                .padding(.horizontal, 20).padding(.top, 8).padding(.bottom, 28)
            }
            .background(Paint.ground)
            .plainTop()
        }
        .task { await test() }
        .confirmationDialog("Ngắt kết nối với Mac?", isPresented: $leaving, titleVisibility: .visible) {
            Button("Ngắt kết nối", role: .destructive) { mac.forget() }
            Button("Hủy", role: .cancel) {}
        }
    }

    private var asking: Bool { if case .asking = status { true } else { false } }

    private var card: some View {
        VStack(alignment: .leading, spacing: 0) {
            Image(systemName: "laptopcomputer").symbolRenderingMode(.monochrome).font(.system(size: 36, weight: .light)).foregroundStyle(Paint.bright).accessibilityHidden(true)
            Text(mac.pairing?.name ?? "Mac").font(.title2.bold()).foregroundStyle(.white).padding(.top, 18)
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

/// What a phone without a Mac shows.
struct WelcomeView: View {
    let offer: (String) -> Void

    var body: some View {
        ScrollView {
            VStack(spacing: 0) {
                VStack(alignment: .leading, spacing: 28) {
                    HStack(spacing: 16) {
                        Image(systemName: "laptopcomputer").symbolRenderingMode(.monochrome).font(.system(size: 50, weight: .light))
                        Path { $0.move(to: CGPoint(x: 0, y: 1)); $0.addLine(to: CGPoint(x: 54, y: 1)) }
                            .stroke(Paint.deepBar, style: StrokeStyle(lineWidth: 2, dash: [5, 4])).frame(width: 54, height: 2)
                        Image(systemName: "iphone").symbolRenderingMode(.monochrome).font(.system(size: 42, weight: .light))
                    }
                    .foregroundStyle(Paint.bright).accessibilityHidden(true)
                    Text("Kết nối với Mac để xem kho dữ liệu").font(.largeTitle.bold()).tracking(-0.8).foregroundStyle(.white)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 26).padding(.top, 44).padding(.bottom, 36)
                VStack(spacing: 0) {
                    step(1, "Mở AquaIntel trên Mac", "Vào Hệ thống, chọn Đồng bộ")
                    Rule()
                    step(2, "Bật kết nối iPhone", "Mã QR sẽ hiện ra")
                    Rule()
                    step(3, "Quét bằng Camera", "Bấm mở AquaIntel khi iPhone hỏi")
                    HStack {
                        Text("Hoặc dán mã đã chép").fontWeight(.semibold)
                        Spacer()
                        Paste(offer: offer)
                    }
                    .padding(.leading, 16).padding(.trailing, 10).frame(minHeight: 60)
                    .background(Paint.fill, in: .rect(cornerRadius: 15)).padding(.top, 18)
                    Text("Dữ liệu ở lại trên Mac, iPhone chỉ giữ mã ghép nối.").font(.footnote).foregroundStyle(Paint.muted).padding(.top, 16)
                }
                .padding(.horizontal, 22).padding(.top, 12).padding(.bottom, 28)
                .frame(maxWidth: .infinity)
                .background(Paint.ground, in: .rect(topLeadingRadius: 26, topTrailingRadius: 26))
                .background(alignment: .top) { Paint.deep.frame(height: 60) }
            }
        }
        .scrollBounceBehavior(.basedOnSize)
        .background { VStack(spacing: 0) { Paint.deep; Paint.ground }.ignoresSafeArea() }
        .navigationBarTitleDisplayMode(.inline)
        .darkTop()
    }

    private func step(_ number: Int, _ title: String, _ note: String) -> some View {
        Line(title: title, note: note) {
            Text("\(number)").font(.title.bold()).foregroundStyle(.tint).frame(width: 30, alignment: .leading)
        } trail: { EmptyView() }
        .frame(minHeight: 72)
        .accessibilityElement(children: .combine)
    }
}

/// The system's own button, because it reads the clipboard without asking first.
private struct Paste: View {
    let offer: (String) -> Void
    var body: some View {
        PasteButton(payloadType: String.self) { texts in
            Task { @MainActor in offer(texts.first ?? "") }
        }
        .buttonBorderShape(.capsule)
    }
}
