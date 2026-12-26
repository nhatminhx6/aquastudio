import SwiftUI

/// How much is saved, day by day, and deletion of chosen parts.
struct StoreView: View {
    /// A deletion the Mac has counted and the user has not confirmed yet.
    struct Plan {
        let parts: [[String]]
        let extras: [String]
        let rows: Int
        let title, detail: String
    }

    private enum Route: Hashable { case days, day(String) }

    let openPosts, openTrade: () -> Void

    @Environment(Mac.self) private var mac
    @State private var loaded = Date.now
    @State private var data: Storage?
    @State private var failure: String?
    @State private var problem: String?
    @State private var plan: Plan?
    @State private var working = false

    var body: some View {
        NavigationStack {
            Group {
                if let data { overview(data) }
                else if let failure { Unreachable(text: failure) { await load() } }
                else { ProgressView("Đang đọc dữ liệu…").frame(maxWidth: .infinity, maxHeight: .infinity) }
            }
            .background(Paint.ground)
            .navigationBarTitleDisplayMode(.inline)
            .darkTop(data != nil)
            .toolbar {
                if data != nil {
                    ToolbarItem(placement: .topBarLeading) {
                        HStack(spacing: 8) {
                            Circle().fill(failure == nil ? Paint.bright : Paint.want).frame(width: 8, height: 8)
                            Text(failure == nil ? "\(mac.pairing?.name ?? "Mac"), cập nhật \(Show.time(loaded))" : "Mất kết nối, dữ liệu lúc \(Show.time(loaded))")
                                .font(.subheadline).foregroundStyle(Paint.deepText).lineLimit(1)
                        }
                        .padding(.leading, 4).fixedSize()
                    }
                }
            }
            .navigationDestination(for: Route.self) { route in
                if let data {
                    switch route {
                    case .days: DaysView(days: data.days) { row($0) }
                    case .day(let day): DayView(day: day, data: data, busy: working) { parts in Task { await prepare(parts) } }
                    }
                }
            }
        }
        .busy(working)
        .task(id: mac.changes) { await load() }
        .alert(plan?.title ?? "", isPresented: Binding { plan != nil } set: { if !$0 { plan = nil } }, presenting: plan) { plan in
            Button("Hủy", role: .cancel) {}
            Button("Xóa vĩnh viễn", role: .destructive) { Task { await delete(plan) } }
        } message: { Text($0.detail) }
        .notice($problem)
    }

    private func overview(_ data: Storage) -> some View {
        ScrollView {
            VStack(spacing: 0) {
                hero(data)
                VStack(alignment: .leading, spacing: 30) {
                    if let day = data.days.max(by: { $0.day < $1.day }) {
                        VStack(alignment: .leading, spacing: 14) {
                            HStack(alignment: .firstTextBaseline) {
                                Heading(text: Show.title(day.day))
                                Spacer()
                                Button("Xem bài", action: openPosts).font(.callout.weight(.medium))
                            }
                            Trio(day: day)
                        }
                        if day.categories.values.contains(where: { $0 > 0 }) {
                            VStack(alignment: .leading, spacing: 8) {
                                Heading(text: "Sản phẩm")
                                Products(counts: day.categories, limit: 5)
                            }
                        }
                    }
                    days(data)
                    if !data.extras.isEmpty { others(data) }
                    cleaning(data)
                }
                .padding(.horizontal, 22).padding(.vertical, 26)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Paint.ground, in: .rect(topLeadingRadius: 26, topTrailingRadius: 26))
                .background(alignment: .top) { Paint.deep.frame(height: 60) }
            }
        }
        // Pulling down shows more of the band, not a gap.
        .background { VStack(spacing: 0) { Paint.deep; Paint.ground } }
        .refreshable { await load() }
    }

    private func hero(_ data: Storage) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(Show.number(data.posts)).font(.system(size: 60, weight: .bold)).tracking(-2.4).monospacedDigit().lineLimit(1).minimumScaleFactor(0.5).foregroundStyle(.white)
            HStack(alignment: .firstTextBaseline) {
                Text("bài đã lưu, \(Show.size(data.total))").foregroundStyle(Paint.deepText)
                Spacer()
                if let today = data.days.first(where: { Show.age($0.day) == 0 }), today.new > 0 {
                    Text("+\(Show.number(today.new)) hôm nay").fontWeight(.semibold).foregroundStyle(Paint.bright)
                }
            }
            .font(.callout)
            if data.mirrored > 0 {
                Text("Gồm \(Show.number(data.mirrored)) bài từ máy khác").font(.footnote).foregroundStyle(Paint.deepText).padding(.top, 3)
            }
            chart(data).padding(.top, 24)
        }
        .padding(.horizontal, 22).padding(.top, 10).padding(.bottom, 24)
        .background(Paint.deep)
    }

    /// New posts on each of the last 14 days. A bar opens its day.
    private func chart(_ data: Storage) -> some View {
        let counts = Dictionary(data.days.map { ($0.day, $0.new) }, uniquingKeysWith: +)
        let keys = (0..<14).reversed().compactMap { Calendar.current.date(byAdding: .day, value: -$0, to: .now).map(Show.key) }
        let most = max(1, keys.map { counts[$0] ?? 0 }.max() ?? 1)
        return VStack(spacing: 8) {
            HStack(alignment: .bottom, spacing: 6) {
                ForEach(keys, id: \.self) { key in
                    let count = counts[key] ?? 0
                    NavigationLink(value: Route.day(key)) {
                        RoundedRectangle(cornerRadius: count > 0 ? 5 : 2).fill(key == keys.last && count > 0 ? Paint.bright : Paint.deepBar)
                            .frame(height: count > 0 ? max(8, 92 * Double(count) / Double(most)) : 4)
                            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
                            .contentShape(.rect)
                    }
                    .buttonStyle(.plain).disabled(counts[key] == nil)
                    .accessibilityLabel("\(Show.title(key)), \(count) bài mới")
                }
            }
            .frame(height: 92)
            HStack {
                Text(Show.short(keys.first ?? ""))
                Spacer()
                Text("Hôm nay")
            }
            .font(.caption).foregroundStyle(Paint.deepText).accessibilityHidden(true)
        }
    }

    private func days(_ data: Storage) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Heading(text: "Từng ngày")
            if data.days.isEmpty { Text("Chưa có bài nào được lưu.").foregroundStyle(Paint.muted).padding(.top, 6) }
            let few = data.days.count > 4 ? 3 : 4
            ForEach(data.days.prefix(few)) { day in
                row(day)
                if day.id != data.days.prefix(few).last?.id { Rule() }
            }
            if data.days.count > few {
                Rule()
                NavigationLink(value: Route.days) {
                    HStack { Text("Xem tất cả \(data.days.count) ngày").fontWeight(.medium).foregroundStyle(.tint); Spacer(); Chevron() }
                        .frame(minHeight: 54).contentShape(.rect)
                }.buttonStyle(.plain)
            }
        }
    }

    private func row(_ day: Storage.Day) -> some View {
        NavigationLink(value: Route.day(day.day)) {
            Line(title: "\(Show.number(day.new)) bài mới", note: "\(Show.number(day.comments)) bình luận, \(Show.size(day.bytes))") {
                let parts = day.day.split(separator: "-").compactMap { Int($0) }
                if parts.count == 3 {
                    VStack(spacing: 0) {
                        Text("\(parts[2])").font(.title3.bold()).monospacedDigit()
                        Text("Th \(parts[1])").font(.caption).foregroundStyle(Paint.muted)
                    }
                    .frame(width: 40)
                    .accessibilityElement().accessibilityLabel(Show.title(day.day))
                }
            } trail: { Chevron() }
        }
        .buttonStyle(.plain)
    }

    private func others(_ data: Storage) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Heading(text: "Dữ liệu khác")
            // What holds something comes first.
            let items = data.extras.filter { $0.count > 0 } + data.extras.filter { $0.count == 0 }
            ForEach(items) { item in
                if item.id == "cash", item.count > 0 {
                    Button(action: openTrade) { other(item, opens: true) }.buttonStyle(.plain)
                } else {
                    other(item).accessibilityElement(children: .combine)
                }
                if item.id != items.last?.id { Rule() }
            }
        }
    }

    private func other(_ item: Storage.Extra, opens: Bool = false) -> some View {
        Line(title: item.name, note: item.count > 0 ? Show.size(item.bytes) : "") {
            Icon(name: Self.icons[item.id] ?? "tray")
        } trail: {
            Text(Show.number(item.count)).fontWeight(.semibold).monospacedDigit()
            if opens { Chevron() }
        }
        .opacity(item.count > 0 ? 1 : 0.55)
    }

    private static let icons = ["alerts": "bell", "radar": "person", "cash": "creditcard", "video": "play.rectangle", "fanpage": "bubble.left"]

    @ViewBuilder private func cleaning(_ data: Storage) -> some View {
        let free = data.parts.filter { !$0.busy }
        let removable = data.extras.filter { $0.removable && $0.count > 0 }
        if !free.isEmpty || !removable.isEmpty {
            VStack(alignment: .leading, spacing: 4) {
                Heading(text: "Dọn dẹp")
                if !free.isEmpty {
                    let old = free.filter { Show.age($0.day) > 30 }
                    Menu {
                        ForEach([7, 30, 90], id: \.self) { age in
                            let parts = free.filter { Show.age($0.day) > age }
                            Button("Quá \(age) ngày (\(parts.count) lượt)", role: .destructive) { Task { await prepare(parts) } }.disabled(parts.isEmpty)
                        }
                    } label: {
                        Line(title: "Xóa dữ liệu cũ", note: old.isEmpty ? "Chưa có lượt nào quá 30 ngày"
                             : "Quá 30 ngày: \(old.count) lượt, \(Show.size(old.reduce(0) { $0 + $1.bytes }))") { Icon(name: "trash") } trail: { Chevron() }
                    }
                }
                ForEach(removable) { item in
                    if !free.isEmpty || item.id != removable.first?.id { Rule() }
                    Button { Task { await prepare([], extra: item) } } label: {
                        Line(title: "Xóa " + item.name.prefix(1).lowercased() + item.name.dropFirst(), note: "\(Show.number(item.count)) mục") {
                            Icon(name: Self.icons[item.id] ?? "tray")
                        } trail: { Chevron() }
                    }.buttonStyle(.plain)
                }
            }
            .disabled(working)
        }
    }

    private func load() async {
        do {
            data = try await mac.call("/storage")
            loaded = .now
            failure = nil
        } catch {
            guard let text = words(error) else { return }
            if data != nil, failure == nil { problem = text }
            failure = text
        }
    }

    private func prepare(_ parts: [Storage.Part], extra: Storage.Extra? = nil) async {
        let chosen = parts.map { [$0.key, $0.day] }, extras = extra.map { [$0.id] } ?? []
        working = true
        defer { working = false }
        do {
            let sum: Check = try await mac.call("/storage", ["action": "check", "parts": chosen, "extras": extras])
            var lines = [String]()
            if sum.parts > 0 {
                lines.append(sum.gone > 0 ? "\(Show.number(sum.gone)) bài sẽ mất hẳn khỏi app." : "Không mất bài nào, vì các bài này còn trong lượt khác.")
                if sum.gone > 0, sum.posts > sum.gone { lines.append("\(Show.number(sum.posts - sum.gone)) bài vẫn còn vì có trong lượt khác.") }
                if data?.paired == true { lines.append("Bản sao trên máy đồng bộ cũng bị xóa ở lần đồng bộ sau.") }
            }
            if let extra { lines.append("Xóa \(Show.number(extra.count)) mục trên Mac.") }
            lines.append("Không hoàn tác được.")
            plan = Plan(parts: chosen, extras: extras, rows: sum.rows,
                        title: extra.map { "Xóa \($0.name)?" } ?? "Xóa \(sum.parts) lượt, khoảng \(Show.size(sum.bytes))?",
                        detail: lines.joined(separator: "\n"))
        } catch { problem = words(error) }
    }

    private func delete(_ plan: Plan) async {
        working = true
        defer { working = false }
        do {
            data = try await mac.call("/storage", ["action": "delete", "parts": plan.parts, "extras": plan.extras, "rows": plan.rows])
            mac.changed()
        } catch { problem = words(error) }
    }
}

private struct DaysView<Row: View>: View {
    let days: [Storage.Day]
    @ViewBuilder let row: (Storage.Day) -> Row
    var body: some View {
        ScrollView {
            LazyVStack(spacing: 0) { ForEach(days) { row($0); Rule() } }.padding(.horizontal, 22)
        }
        .background(Paint.ground)
        .navigationTitle("Từng ngày")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct DayView: View {
    let day: String
    let data: Storage
    let busy: Bool
    let delete: ([Storage.Part]) -> Void

    var body: some View {
        let parts = data.parts.filter { $0.day == day }, free = parts.filter { !$0.busy }
        List {
            if let sum = data.days.first(where: { $0.day == day }) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(Show.number(sum.new)).font(.system(size: 60, weight: .bold)).tracking(-2.4).monospacedDigit().lineLimit(1).minimumScaleFactor(0.5)
                    Text("bài mới, \(Show.number(sum.comments)) bình luận").font(.callout).foregroundStyle(Paint.muted)
                }.bare(4, 24)
                Trio(day: sum).bare(0, 30)
                if sum.categories.values.contains(where: { $0 > 0 }) {
                    VStack(alignment: .leading, spacing: 8) {
                        Heading(text: "Sản phẩm")
                        Products(counts: sum.categories)
                    }.bare(0, 30)
                }
                HStack(alignment: .firstTextBaseline) {
                    Heading(text: "Lượt quét")
                    Spacer()
                    Text(Show.size(sum.bytes)).font(.callout).foregroundStyle(Paint.muted)
                }.bare(0, 4)
                ForEach(parts) { part in
                    VStack(spacing: 0) {
                        Line(title: data.name(part.group), note: "\(Names.run(part.kind)), \(Show.clock(part))\n\(Show.number(part.comments)) bình luận, \(part.busy ? "đang quét" : Show.size(part.bytes))") {
                            EmptyView()
                        } trail: {
                            Text(Show.number(part.posts)).fontWeight(.semibold).monospacedDigit().accessibilityLabel("\(part.posts) bài")
                        }
                        .padding(.vertical, 8)
                        Rule()
                    }
                    .bare()
                    .swipeActions { if !part.busy { Button("Xóa", role: .destructive) { delete([part]) }.tint(.red) } }
                }
                Text("Vuốt trái để xóa một lượt.").font(.footnote).foregroundStyle(Paint.muted).bare(12, 24)
            } else {
                ContentUnavailableView("Ngày này không còn dữ liệu", systemImage: "tray").bare(120)
            }
        }
        .plainList()
        .navigationTitle(Show.age(day) < 2 ? "\(Show.title(day)), \(Show.short(day))" : Show.title(day))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if !free.isEmpty {
                Button("Xóa cả ngày này", systemImage: "trash") { delete(free) }.tint(Paint.red).disabled(busy)
            }
        }
    }
}
