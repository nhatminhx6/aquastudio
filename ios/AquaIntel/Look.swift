import SwiftUI

/// Colors the system does not have. The accent is in the asset catalog.
enum Paint {
    static let ground = pair(0xFFFFFF, 0x0B1212)
    static let ink = pair(0x0C1A1A, 0xEEF4F3)
    static let muted = pair(0x5D6B6A, 0x93A3A1)
    static let line = pair(0xE6EBEA, 0x1F2A29)
    static let fill = pair(0xF1F4F3, 0x182120)
    static let want = pair(0xC2410C, 0xFF9A62)
    static let question = pair(0x3B5BCC, 0x93ABFF)
    static let talk = pair(0x8A4A9E, 0xD49BE6)
    static let red = pair(0xC5302B, 0xFF7B74)
    static let heart = pair(0xE0356B, 0xFF5C8D)
    // The dark band looks the same in both appearances, because its bar always uses the dark one.
    static let deep = pair(0x062B2B, 0x062B2B)
    static let deepText = pair(0x8FB5B1, 0x8FB5B1)
    static let deepBar = pair(0x2B5A57, 0x2B5A57)
    static let bright = pair(0x5FE0CC, 0x5FE0CC)

    private static func pair(_ light: UInt32, _ dark: UInt32) -> Color {
        Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(hex: dark) : UIColor(hex: light) })
    }
}

private extension UIColor {
    convenience init(hex: UInt32) {
        self.init(red: CGFloat(hex >> 16 & 255) / 255, green: CGFloat(hex >> 8 & 255) / 255, blue: CGFloat(hex & 255) / 255, alpha: 1)
    }
}

/// The name of a screen that has no navigation bar.
struct ScreenTitle: View {
    let text: String
    var note = ""
    var body: some View {
        HStack(alignment: .firstTextBaseline) {
            Text(text).font(.largeTitle.bold()).tracking(-0.8).accessibilityAddTraits(.isHeader)
            Spacer()
            Text(note).font(.callout).foregroundStyle(Paint.muted).monospacedDigit()
        }
    }
}

/// How fresh the list on screen is.
struct Updated: View {
    let at: Date
    let failed: Bool
    var body: some View {
        HStack(spacing: 6) {
            Circle().fill(failed ? Paint.want : Color.accentColor).frame(width: 7, height: 7)
            Text(failed ? "Mất kết nối, dữ liệu lúc \(Show.time(at))" : "Cập nhật \(Show.time(at))")
        }
        .font(.footnote).foregroundStyle(Paint.muted).accessibilityElement(children: .combine)
    }
}

struct Heading: View {
    let text: String
    var body: some View { Text(text).font(.title3.bold()).tracking(-0.3).accessibilityAddTraits(.isHeader) }
}

struct Rule: View {
    var body: some View { Rectangle().fill(Paint.line).frame(height: 1).accessibilityHidden(true) }
}

/// Two lines of text with something before and after them.
struct Line<Lead: View, Trail: View>: View {
    let title: String
    var note = ""
    @ViewBuilder let lead: Lead
    @ViewBuilder let trail: Trail
    var body: some View {
        HStack(spacing: 14) {
            lead
            VStack(alignment: .leading, spacing: 2) {
                Text(title).fontWeight(.semibold).foregroundStyle(Paint.ink).lineLimit(2)
                if !note.isEmpty { Text(note).font(.subheadline).foregroundStyle(Paint.muted) }
            }
            .multilineTextAlignment(.leading)
            Spacer(minLength: 0)
            trail
        }
        .frame(minHeight: 62)
        .contentShape(.rect)
    }
}

struct Icon: View {
    let name: String
    var body: some View { Image(systemName: name).font(.system(size: 19)).foregroundStyle(Paint.muted).frame(width: 28).accessibilityHidden(true) }
}

struct Chevron: View {
    var body: some View { Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Paint.muted.opacity(0.7)).accessibilityHidden(true) }
}

/// The three numbers that matter most in a day.
struct Trio: View {
    let day: Storage.Day
    var body: some View {
        HStack(spacing: 0) {
            cell(day.buying, "Tìm mua", Paint.want)
            cell(day.selling, "Rao bán", Paint.ink, line: true)
            cell(day.priced, "Có giá", Paint.ink, line: true)
        }
    }

    private func cell(_ count: Int, _ name: String, _ color: Color, line: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            Text(Show.number(count)).font(.title.bold()).tracking(-0.6).monospacedDigit().foregroundStyle(color).lineLimit(1).minimumScaleFactor(0.6)
            Text(name).font(.subheadline).foregroundStyle(Paint.muted)
        }
        .padding(.leading, line ? 18 : 0)
        .frame(maxWidth: .infinity, alignment: .leading)
        .overlay(alignment: .leading) { if line { Rectangle().fill(Paint.line).frame(width: 1) } }
        .accessibilityElement(children: .combine)
    }
}

struct Products: View {
    let counts: [String: Int]
    var limit = Int.max
    var body: some View {
        let sorted = counts.filter { $0.value > 0 }.sorted { ($1.value, $0.key) < ($0.value, $1.key) }
        VStack(spacing: 0) {
            ForEach(sorted.prefix(limit), id: \.key) { id, count in
                HStack(spacing: 10) {
                    Text(Names.category(id)).lineLimit(1).minimumScaleFactor(0.8).frame(width: 124, alignment: .leading)
                    GeometryReader { space in
                        Capsule().fill(.tint).frame(width: max(8, space.size.width * Double(count) / Double(sorted[0].value)), height: 8)
                            .frame(maxHeight: .infinity)
                    }
                    Text(Show.number(count)).fontWeight(.semibold).monospacedDigit().frame(minWidth: 36, alignment: .trailing)
                }
                .font(.subheadline).frame(height: 34)
                .accessibilityElement(children: .combine)
            }
        }
    }
}

struct Soft: ButtonStyle {
    var color = Paint.ink
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.fontWeight(.semibold).foregroundStyle(color)
            .frame(maxWidth: .infinity, minHeight: 52)
            .background(Paint.fill, in: .rect(cornerRadius: 15))
            .opacity(configuration.isPressed ? 0.6 : 1)
    }
}

struct Strong: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.fontWeight(.semibold).foregroundStyle(Paint.ground)
            .frame(maxWidth: .infinity, minHeight: 52)
            .background(.tint, in: .rect(cornerRadius: 15))
            .opacity(configuration.isPressed ? 0.7 : 1)
    }
}

extension View {
    /// A list row that brings its own spacing and line.
    func bare(_ top: CGFloat = 0, _ bottom: CGFloat = 0) -> some View {
        listRowInsets(EdgeInsets(top: top, leading: 20, bottom: bottom, trailing: 20))
            .listRowSeparator(.hidden).listRowBackground(Paint.ground)
    }

    /// For screens without a navigation bar: nothing shows behind the clock.
    func plainTop() -> some View {
        toolbar(.hidden, for: .navigationBar)
            .safeAreaInset(edge: .top, spacing: 0) { Color.clear.frame(height: 0).background(Paint.ground) }
    }

    /// The dark band goes on behind the bar. The bar's own background would draw a line under it.
    func darkTop(_ on: Bool = true) -> some View {
        toolbarBackground(.hidden, for: .navigationBar)
            .toolbarColorScheme(on ? .dark : nil, for: .navigationBar)
            .safeAreaInset(edge: .top, spacing: 0) { Color.clear.frame(height: 0).background(on ? Paint.deep : Paint.ground) }
    }

    func plainList() -> some View {
        listStyle(.plain).scrollContentBackground(.hidden).background(Paint.ground).environment(\.defaultMinListRowHeight, 1)
    }

    func busy(_ on: Bool) -> some View {
        overlay { if on { ProgressView().controlSize(.large).padding(24).background(.regularMaterial, in: .rect(cornerRadius: 16)) } }
    }
}
