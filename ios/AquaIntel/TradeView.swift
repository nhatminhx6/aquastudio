import SwiftUI

/// The cashbook and the fish stock as the Mac last sent them.
@MainActor @Observable
final class Trade {
    private(set) var entries: [Entry]?
    private(set) var stock: Stock?
    private(set) var failure: String?
    private(set) var loaded = Date.now

    /// Returns what to tell the user when older data is still on screen.
    func load(_ mac: Mac) async -> String? {
        do {
            // Both or nothing: a Mac too old for the stock would also ignore new entries.
            async let book: Cashbook = mac.call("/cash")
            async let fish: Stock = mac.call("/stock")
            let (rows, kept) = try await (book.rows, fish)
            (entries, stock, failure, loaded) = (rows, kept, nil, .now)
        } catch {
            guard let text = words(error) else { return nil }
            failure = text
            return entries == nil ? nil : text
        }
        return nil
    }

    func cash(_ mac: Mac, _ body: [String: Any]) async throws {
        let book: Cashbook = try await mac.call("/cash", body)
        entries = book.rows
        _ = await load(mac)
    }

    func fish(_ mac: Mac, _ body: [String: Any]) async throws {
        stock = try await mac.call("/stock", body)
        _ = await load(mac)
    }
}

/// Buying and selling: the cashbook on one side, the fish stock on the other.
struct TradeView: View {
    enum Route: Hashable { case fish(String), match }
    enum Sheet: Identifiable {
        case entry(Draft), have, loss(Stock.Fish, Stock.Lot)
        var id: String {
            switch self {
            case .entry(let draft): "entry\(draft.kind)\(draft.old?.id ?? 0)"
            case .have: "have"
            case .loss(_, let lot): "loss" + lot.uid
            }
        }
    }
    private enum Side: String, CaseIterable { case all = "Thu và chi", incoming = "Chỉ thu", spent = "Chỉ chi" }

    @Environment(Mac.self) private var mac
    @State private var trade = Trade()
    /// A month as in "2026-12", or empty for all time. Starts on this month, as on the Mac.
    @State private var month = String(Show.key(.now).prefix(7))
    @State private var fishy = false
    @State private var query = ""
    @State private var side = Side.all
    @State private var category = ""
    @State private var sheet: Sheet?
    @State private var problem: String?

    var body: some View {
        NavigationStack {
            Group {
                if let entries = trade.entries, let stock = trade.stock { list(entries, stock) }
                else if let failure = trade.failure { Unreachable(text: failure) { await load() } }
                else { ProgressView("Đang đọc sổ…").frame(maxWidth: .infinity, maxHeight: .infinity) }
            }
            .background(Paint.ground)
            .plainTop()
            .navigationDestination(for: Route.self) { route in
                switch route {
                case .fish(let id): FishView(id: id, month: month, trade: trade, sheet: $sheet)
                case .match: MatchView(trade: trade, sheet: $sheet)
                }
            }
        }
        .task(id: mac.changes) { await load() }
        .sheet(item: $sheet) { sheet in
            switch sheet {
            case .entry(let draft): EntryForm(draft: draft, trade: trade)
            case .have: StockForm(trade: trade)
            case .loss(let fish, let lot): StockForm(trade: trade, fish: fish, lot: lot)
            }
        }
        .notice($problem)
    }

    private func load() async { if let text = await trade.load(mac) { problem = text } }

    private func list(_ entries: [Entry], _ stock: Stock) -> some View {
        List {
            HStack(alignment: .firstTextBaseline) {
                Text("Buôn bán").font(.largeTitle.bold()).tracking(-0.8).accessibilityAddTraits(.isHeader)
                Spacer()
                months(entries, stock)
            }.bare(8, 0)
            Updated(at: trade.loaded, failed: trade.failure != nil).bare(0, 10)
            Picker("Phần", selection: $fishy) { Text("Sổ thu chi").tag(false); Text("Kho cá").tag(true) }
                .pickerStyle(.segmented).controlSize(.large).bare(0, 18)
            if fishy { kept(stock) } else { book(entries) }
        }
        .plainList()
        .scrollDismissesKeyboard(.immediately)
        .refreshable { await load() }
    }

    private func months(_ entries: [Entry], _ stock: Stock) -> some View {
        let days = entries.map(\.day) + stock.products.flatMap { $0.results.map(\.day) } + [Show.key(.now)]
        return Picker("Thời gian", selection: $month) {
            ForEach(Set(days.map { String($0.prefix(7)) }).sorted(by: >), id: \.self) { Text(Show.month($0)).tag($0) }
            Text("Tất cả").tag("")
        }
        .pickerStyle(.menu).labelsHidden().buttonStyle(.borderless)
    }

    // MARK: Cashbook

    @ViewBuilder private func book(_ entries: [Entry]) -> some View {
        let active = entries.filter { $0.day.hasPrefix(month) }
        let incoming = sum(active.filter(\.incoming)), spent = sum(active.filter { !$0.incoming }), fees = sum(active.filter { $0.kind == "fee" })
        let words = query.trimmingCharacters(in: .whitespaces)
        let shown = active.filter {
            (side == .all || $0.incoming == (side == .incoming)) && (category.isEmpty || $0.category == category)
                && (words.isEmpty || ($0.name + " " + $0.note).localizedCaseInsensitiveContains(words))
        }
        Total(name: "Còn lại, \(Show.month(month).lowercased())", value: Show.money(incoming - spent), bad: incoming < spent).bare(0, 18)
        Pair(("Thu", Show.money(incoming), "\(active.filter(\.incoming).count) giao dịch bán", .accentColor),
             ("Chi", Show.money(spent), "Nhập \(Show.money(spent - fees)), phí \(Show.money(fees))", Paint.want)).bare(0, 20)
        HStack(spacing: 10) {
            add("in", "arrow.down.left", main: true)
            add("out", "arrow.up.right")
            add("fee", "minus")
        }.bare(0, 14)
        if entries.isEmpty {
            Text("Sổ chưa có giao dịch nào.").foregroundStyle(Paint.muted).bare(20, 24)
        } else {
            HStack(spacing: 10) { search("Tìm tên hàng, ghi chú"); filter }.bare(0, 4)
            if shown.isEmpty { Text(active.isEmpty ? "Không có giao dịch nào trong kỳ này." : "Không có giao dịch nào khớp.").foregroundStyle(Paint.muted).bare(20, 24) }
            // The Mac sends the newest first.
            ForEach(Dictionary(grouping: shown, by: \.day).sorted { $0.key > $1.key }, id: \.key) { day, rows in
                Text(Show.title(day)).font(.subheadline.weight(.semibold)).foregroundStyle(Paint.muted).accessibilityAddTraits(.isHeader).bare(18, 2)
                ForEach(rows) { entry in Button { sheet = .entry(Draft(entry)) } label: { row(entry) }.buttonStyle(.plain).bare() }
            }
            let used = Entry.categories.filter { name in active.contains { $0.category == name } }
            if used.count > 1 {
                Heading(text: "Theo nhóm hàng").bare(28, 4)
                ForEach(used, id: \.self) { name in
                    let rows = active.filter { $0.category == name }
                    Line(title: name) { EmptyView() } trail: {
                        Text("+" + Show.money(sum(rows.filter(\.incoming)))).foregroundStyle(.tint)
                        Text("−" + Show.money(sum(rows.filter { !$0.incoming }))).foregroundStyle(Paint.want)
                    }.monospacedDigit().bare()
                }
            }
        }
    }

    private func sum(_ rows: [Entry]) -> Int { rows.reduce(0) { $0 + $1.total } }

    private func add(_ kind: String, _ icon: String, main: Bool = false) -> some View {
        Button { sheet = .entry(Draft(kind)) } label: {
            VStack(spacing: 6) { Image(systemName: icon).font(.system(size: 18, weight: .semibold)).frame(height: 20); Text(Entry.kinds[kind] ?? "").font(.subheadline.weight(.semibold)).lineLimit(1).minimumScaleFactor(0.8) }
                .foregroundStyle(main ? Paint.ground : Paint.ink)
                .frame(maxWidth: .infinity, minHeight: 74)
                .background(main ? Color.accentColor : Paint.fill, in: .rect(cornerRadius: 16)).contentShape(.rect)
        }.buttonStyle(.borderless)
    }

    private func search(_ prompt: String) -> some View {
        HStack(spacing: 9) {
            Image(systemName: "magnifyingglass").foregroundStyle(Paint.muted).accessibilityHidden(true)
            TextField("Tìm", text: $query, prompt: Text(prompt).foregroundStyle(Paint.muted)).submitLabel(.search).autocorrectionDisabled()
            if !query.isEmpty { Button("Xóa chữ", systemImage: "xmark.circle.fill") { query = "" }.labelStyle(.iconOnly).buttonStyle(.borderless).tint(Paint.muted) }
        }
        .padding(.horizontal, 13).frame(minHeight: 46).background(Paint.fill, in: .rect(cornerRadius: 14))
    }

    private var filter: some View {
        let on = side != .all || !category.isEmpty
        return Menu {
            Picker("Loại", selection: $side) { ForEach(Side.allCases, id: \.self) { Text($0.rawValue).tag($0) } }
            Picker("Nhóm hàng", selection: $category) { Text("Mọi nhóm hàng").tag(""); ForEach(Entry.categories, id: \.self) { Text($0).tag($0) } }
        } label: {
            Image(systemName: "line.3.horizontal.decrease").foregroundStyle(on ? Paint.ground : Paint.muted).frame(width: 46, height: 46)
                .background(on ? Color.accentColor : Paint.fill, in: .rect(cornerRadius: 14)).accessibilityLabel(on ? "Lọc, đang bật" : "Lọc")
        }
    }

    private func row(_ entry: Entry) -> some View {
        let about = "\(Show.count(entry.milli)) \(entry.unit) × \(Show.money(entry.price))"
        let first = entry.kind == "fee" ? "Chi phí, \(entry.category)" : entry.category == "Cá" ? about : "\(about), \(entry.category)"
        return VStack(spacing: 0) {
            Line(title: entry.name, note: [first, entry.note].filter { !$0.isEmpty }.joined(separator: "\n")) { EmptyView() } trail: {
                Text((entry.incoming ? "+" : "−") + Show.money(entry.total)).fontWeight(.semibold).monospacedDigit().lineLimit(1)
                    .foregroundStyle(entry.incoming ? Color.accentColor : Paint.want)
            }.padding(.vertical, 5)
            Rule()
        }
        .accessibilityElement(children: .combine).accessibilityHint("Sửa hoặc xóa")
    }

    // MARK: Stock

    @ViewBuilder private func kept(_ stock: Stock) -> some View {
        let live = stock.products.filter { $0.left > 0 }, words = query.trimmingCharacters(in: .whitespaces)
        // Fish and groups of fish cannot be added together, so each unit gets its own number.
        let units = Dictionary(grouping: live, by: \.unit).map { ($0.key, $0.value.reduce(0) { $0 + $1.left }) }.sorted { $0.1 > $1.1 }
        let gain = stock.products.reduce(0) { $0 + $1.gain(month) }
        let fees = stock.fees.filter { $0.day.hasPrefix(month) }.reduce(0) { $0 + $1.total }
        let shown = stock.products.filter { words.isEmpty || $0.name.localizedCaseInsensitiveContains(words) }
        Total(name: "Đang có, \(live.count) dòng cá", value: units.isEmpty ? "0 con" : units.map { "\(Show.count($0.1)) \($0.0)" }.joined(separator: " + ")).bare(0, 18)
        Pair(("Vốn trong kho", Show.money(stock.products.reduce(0) { $0 + $1.value }), "", Paint.ink),
             (month.isEmpty ? "Lãi từ trước tới nay" : "Lãi \(Show.month(month).lowercased())", Show.money(gain - fees), "Bán cá \(Show.money(gain)), phí \(Show.money(fees))", gain < fees ? Paint.red : Paint.ink)).bare(0, 18)
        if !stock.unmatched.isEmpty {
            HStack(spacing: 13) {
                Image(systemName: "exclamationmark.triangle").font(.system(size: 20)).foregroundStyle(Paint.want).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text("\(stock.unmatched.count) đơn bán chưa khớp kho").fontWeight(.semibold)
                    Text("\(Show.money(stock.unmatched.reduce(0) { $0 + $1.total })) chưa tính vào lãi").font(.subheadline).foregroundStyle(Paint.muted)
                }
                Spacer(minLength: 0)
                Chevron()
            }
            .padding(.horizontal, 16).padding(.vertical, 13).background(Paint.want.opacity(0.1), in: .rect(cornerRadius: 16))
            .background { NavigationLink(value: Route.match) { EmptyView() }.opacity(0) }
            .bare(0, 12)
        }
        HStack(spacing: 10) {
            Button("Nhập lô mới") { sheet = .entry(Draft("out")) }
            Button("Cá có sẵn") { sheet = .have }
        }
        .buttonStyle(Soft()).bare(0, 8)
        if stock.products.isEmpty {
            Text("Kho chưa có cá. Bấm Nhập lô mới, hoặc Cá có sẵn nếu anh đã nuôi từ trước.").foregroundStyle(Paint.muted).bare(20, 24)
        }
        if stock.products.count > 6 { search("Tìm dòng cá").bare(4, 6) }
        ForEach(shown.filter { $0.left > 0 } + shown.filter { $0.left <= 0 }) { fish in
            VStack(spacing: 0) {
                Line(title: fish.name, note: fish.about) { EmptyView() } trail: {
                    Text(fish.left > 0 ? "\(Show.count(fish.left)) \(fish.unit)" : "Đã hết").fontWeight(.semibold).monospacedDigit()
                    Chevron()
                }.opacity(fish.left > 0 ? 1 : 0.55)
                Rule()
            }
            .background { NavigationLink(value: Route.fish(fish.id)) { EmptyView() }.opacity(0) }
            .bare()
        }
    }
}

/// The one number that sums up a screen.
struct Total: View {
    let name, value: String
    var bad = false
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(name).font(.callout).foregroundStyle(Paint.muted)
            Text(value).font(.system(size: 50, weight: .bold)).tracking(-2).monospacedDigit().lineLimit(1).minimumScaleFactor(0.4).foregroundStyle(bad ? Paint.red : Paint.ink)
        }.accessibilityElement(children: .combine)
    }
}

private struct Pair: View {
    typealias Cell = (name: String, value: String, note: String, color: Color)
    let left, right: Cell
    init(_ left: Cell, _ right: Cell) { self.left = left; self.right = right }

    var body: some View {
        HStack(alignment: .top, spacing: 0) {
            cell(left)
            cell(right).padding(.leading, 18).overlay(alignment: .leading) { Rectangle().fill(Paint.line).frame(width: 1) }
        }
    }

    private func cell(_ cell: Cell) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(cell.name).font(.subheadline).foregroundStyle(Paint.muted)
            Text(cell.value).font(.title2.bold()).tracking(-0.5).monospacedDigit().foregroundStyle(cell.color).lineLimit(1).minimumScaleFactor(0.5)
            if !cell.note.isEmpty { Text(cell.note).font(.footnote).foregroundStyle(Paint.muted) }
        }
        .frame(maxWidth: .infinity, alignment: .leading).accessibilityElement(children: .combine)
    }
}
