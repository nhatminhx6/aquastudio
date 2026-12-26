import SwiftUI

/// What an entry form opens with: a new line of one kind, or an old line to correct.
struct Draft {
    var kind: String
    var old: Entry?
    var name = "", unit = ""
    init(_ kind: String, name: String = "", unit: String = "") { self.kind = kind; self.name = name; self.unit = unit }
    init(_ entry: Entry) { kind = entry.kind; old = entry; name = entry.name; unit = entry.unit }
}

enum Typed {
    /// Money is typed in thousands, as on the Mac: 120 is 120k and 2,5 is 2.500 đồng.
    /// A dot before three digits groups them. Any other dot is the decimal key of a phone set to English.
    static func dong(_ text: String) -> Int? {
        let plain = text.replacing(/[\sk]/.ignoresCase(), with: "").replacing(/\.(?=\d{3}(\D|$))/, with: "").replacing(",", with: ".")
        guard plain.wholeMatch(of: /\d{1,9}(\.\d{0,3})?/) != nil, let value = Double(plain) else { return nil }
        return Int((value * 1000).rounded())
    }

    static func milli(_ text: String) -> Int? {
        let plain = text.trimmingCharacters(in: .whitespaces).replacing(",", with: ".")
        guard plain.wholeMatch(of: /\d{1,6}(\.\d{1,3})?/) != nil, let value = Double(plain), value > 0 else { return nil }
        return Int((value * 1000).rounded())
    }
}

/// A sale, a purchase or a cost.
struct EntryForm: View {
    let draft: Draft
    let trade: Trade

    @Environment(Mac.self) private var mac
    @Environment(\.dismiss) private var dismiss
    @State private var kind: String
    @State private var category: String
    @State private var name: String
    @State private var qty: String
    @State private var unit: String
    @State private var price: String
    @State private var day: Date
    @State private var note: String
    @State private var saving = false
    @State private var asking = false
    @State private var error: String?

    private static let units = ["Cá": ["con", "cặp", "đàn"], "Phụ kiện": ["cái", "bộ", "hộp"], "Thức ăn": ["gói", "hộp", "kg", "g"]]

    init(draft: Draft, trade: Trade) {
        self.draft = draft
        self.trade = trade
        let old = draft.old
        _kind = State(initialValue: draft.kind)
        _category = State(initialValue: old?.category ?? "Cá")
        _name = State(initialValue: draft.name)
        _qty = State(initialValue: old.map { Show.count($0.milli, grouped: false) } ?? "1")
        _unit = State(initialValue: draft.unit.isEmpty ? (draft.kind == "fee" ? "lần" : "con") : draft.unit)
        _price = State(initialValue: old.map { String(Show.money($0.price).dropLast()) } ?? "")
        _day = State(initialValue: old.flatMap { Show.day($0.day) } ?? .now)
        _note = State(initialValue: old?.note ?? "")
    }

    /// A new cost is one amount, without a quantity.
    private var simple: Bool { kind == "fee" && draft.old == nil }
    private var milli: Int? { simple ? 1000 : Typed.milli(qty) }
    private var total: Int? {
        guard let milli, let price = Typed.dong(price), price > 0 else { return nil }
        return Int((Double(milli) * Double(price) / 1000).rounded())
    }
    private var ready: Bool { total != nil && !name.trimmed.isEmpty && !unit.trimmed.isEmpty }

    var body: some View {
        FormPage(title: draft.old == nil ? Entry.kinds[kind] ?? "" : "Sửa giao dịch", dirty: !name.isEmpty || !price.isEmpty, saving: saving) {
            if draft.old != nil {
                Picker("Loại", selection: $kind) { ForEach(["in", "out", "fee"], id: \.self) { Text(Entry.kinds[$0] ?? "") } }.pickerStyle(.segmented)
            }
            HStack(spacing: 8) {
                ForEach(Entry.categories, id: \.self) { item in
                    Chip(text: item, on: category == item) {
                        guard category != item else { return }
                        category = item
                        if draft.old == nil, kind != "fee" { unit = Self.units[item]?.first ?? unit }
                    }
                }
            }
            Field(kind == "fee" ? "Khoản chi" : "Tên hàng") {
                TextField(kind == "fee" ? "Ví dụ: Vận chuyển" : "Ví dụ: \(["Cá": "Congo size 5", "Phụ kiện": "Máy lọc", "Thức ăn": "Cám 100 g"][category] ?? "")", text: $name).autocorrectionDisabled()
            }
            let ideas = ideas
            if !ideas.isEmpty {
                ScrollView(.horizontal) {
                    HStack(spacing: 8) { ForEach(ideas, id: \.text) { idea in Chip(text: idea.text, on: idea.name == name) { name = idea.name; if let unit = idea.unit { self.unit = unit } } } }
                }.scrollIndicators(.hidden)
            }
            if !simple {
                HStack(spacing: 12) {
                    Field("Số lượng") { Stepping(text: $qty) }
                    Field("Đơn vị") {
                        TextField("con", text: $unit).textInputAutocapitalization(.never).autocorrectionDisabled()
                        Menu { ForEach(Self.units[category] ?? [], id: \.self) { item in Button(item) { unit = item } } } label: {
                            Image(systemName: "chevron.up.chevron.down").foregroundStyle(Paint.muted).frame(width: 36, height: 44).accessibilityLabel("Chọn đơn vị")
                        }
                    }
                }
            }
            HStack(spacing: 12) {
                Field(simple ? "Số tiền" : "Đơn giá") { TextField("0", text: $price).keyboardType(.decimalPad); Text("k").foregroundStyle(Paint.muted) }
                DayField(day: $day)
            }
            Field("Ghi chú") { TextField("Không bắt buộc", text: $note) }
            if draft.old != nil { Button("Xóa giao dịch") { asking = true }.buttonStyle(Soft(color: Paint.red)).padding(.top, 6) }
        } bottom: {
            if let error { Text(error).font(.subheadline).foregroundStyle(Paint.red).frame(maxWidth: .infinity, alignment: .leading) }
            HStack(alignment: .lastTextBaseline) {
                VStack(alignment: .leading) {
                    Text(kind == "in" ? "Thực thu" : "Thực chi")
                    if !simple, total != nil, let milli, let each = Typed.dong(price) { Text("\(Show.count(milli)) \(unit) × \(Show.money(each))") }
                }.font(.subheadline).foregroundStyle(Paint.muted)
                Spacer()
                Text(Show.money(total ?? 0)).font(.title.bold()).tracking(-0.8).monospacedDigit().foregroundStyle(kind == "in" ? Color.accentColor : Paint.want).lineLimit(1).minimumScaleFactor(0.5)
            }
            Button(draft.old != nil ? "Lưu thay đổi" : "Lưu \(Entry.kinds[kind]?.lowercased() ?? "")") { save() }.buttonStyle(Strong()).disabled(!ready || saving).opacity(ready ? 1 : 0.45)
        }
        .alert("Xóa giao dịch này?", isPresented: $asking) {
            Button("Hủy", role: .cancel) {}
            Button("Xóa", role: .destructive) { save(remove: true) }
        } message: { Text("\(draft.old?.name ?? ""), \(Show.money(draft.old?.total ?? 0)). Kho cá sẽ được tính lại.") }
    }

    /// Selling fish starts from what is in stock. Everything else starts from names used before.
    private var ideas: [(text: String, name: String, unit: String?)] {
        let typed = name.trimmed
        func fits(_ text: String) -> Bool { typed.isEmpty || text.localizedCaseInsensitiveContains(typed) }
        if kind == "in", category == "Cá" {
            return (trade.stock?.products ?? []).filter { $0.left > 0 && fits($0.name) }.map { ("\($0.name), còn \(Show.count($0.left))", $0.name, $0.unit) }
        }
        var seen = Set<String>()
        return (trade.entries ?? []).filter { $0.category == category && ($0.kind == "fee") == (kind == "fee") && fits($0.name) && seen.insert($0.name).inserted }
            .prefix(10).map { ($0.name, $0.name, nil) }
    }

    private func save(remove: Bool = false) {
        var body: [String: Any] = ["action": remove ? "remove" : draft.old == nil ? "create" : "update"]
        if let old = draft.old { body["id"] = old.id; body["revision"] = old.revision }
        if !remove {
            guard ready, let each = Typed.dong(price) else { return }
            body.merge(["kind": kind, "category": category, "name": name.trimmed, "qty": simple ? "1" : qty.trimmed, "unit": simple ? "lần" : unit.trimmed,
                        "price": each, "day": Show.key(day), "note": note.trimmed]) { $1 }
        }
        saving = true
        Task {
            do { try await trade.cash(mac, body); dismiss() } catch { self.error = words(error) }
            saving = false
        }
    }
}

/// Dead fish in one lot, or fish owned before the app.
struct StockForm: View {
    let trade: Trade
    var fish: Stock.Fish?
    var lot: Stock.Lot?

    @Environment(Mac.self) private var mac
    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    @State private var qty = "1"
    @State private var unit = "con"
    @State private var cost = ""
    @State private var day = Date.now
    @State private var note = ""
    @State private var saving = false
    @State private var error: String?

    /// The most that can still die, in thousandths.
    private var most: Int { min((lot?.qty ?? 0) - (lot?.lost ?? 0), fish?.left ?? 0) }
    private var ready: Bool {
        guard let milli = Typed.milli(qty) else { return false }
        return lot != nil ? milli <= most : !name.trimmed.isEmpty && !unit.trimmed.isEmpty && Typed.dong(cost) != nil
    }

    var body: some View {
        FormPage(title: lot == nil ? "Cá có sẵn" : "Ghi hao hụt", dirty: !name.isEmpty || !note.isEmpty, saving: saving) {
            if let fish, let lot {
                Text("\(fish.name), \(lot.title.lowercased()), còn tối đa \(Show.count(most)) \(fish.unit) để ghi.").foregroundStyle(Paint.muted)
                Field("Số \(fish.unit) chết") { Stepping(text: $qty) }
            } else {
                Text("Cá anh đã nuôi trước khi dùng Kho cá. Không ghi vào tiền chi. Muốn trừ vào đơn đã bán thì chọn ngày trước ngày bán.").foregroundStyle(Paint.muted)
                Field("Tên cá") { TextField("Ví dụ: Congo", text: $name).autocorrectionDisabled() }
                HStack(spacing: 12) {
                    Field("Số lượng") { Stepping(text: $qty) }
                    Field("Đơn vị") { TextField("con", text: $unit).textInputAutocapitalization(.never).autocorrectionDisabled() }
                }
                Field("Giá vốn mỗi \(unit.trimmed.isEmpty ? "con" : unit)") { TextField("Không nhớ thì ghi 0", text: $cost).keyboardType(.decimalPad); Text("k").foregroundStyle(Paint.muted) }
            }
            DayField(day: $day, from: lot.flatMap { Show.day($0.day) })
            Field(lot == nil ? "Ghi chú" : "Lý do") { TextField("Không bắt buộc", text: $note) }
            if lot != nil {
                HStack(spacing: 8) { ForEach(["Sốc nước", "Nấm", "Vận chuyển"], id: \.self) { text in Chip(text: text, on: note == text) { note = text } } }
                Text("Vốn của con chết được chia đều cho con còn sống trong lô.").font(.subheadline).foregroundStyle(Paint.muted)
            }
        } bottom: {
            if let error { Text(error).font(.subheadline).foregroundStyle(Paint.red).frame(maxWidth: .infinity, alignment: .leading) }
            Button(lot == nil ? "Lưu vào kho" : "Lưu hao hụt") { save() }.buttonStyle(Strong()).disabled(!ready || saving).opacity(ready ? 1 : 0.45)
        }
    }

    private func save() {
        var body: [String: Any] = ["qty": qty.trimmed, "day": Show.key(day), "note": note.trimmed]
        if let lot { body.merge(["action": "loss", "lot": lot.uid]) { $1 } }
        else { body.merge(["action": "have", "name": name.trimmed, "unit": unit.trimmed, "price": Typed.dong(cost) ?? 0]) { $1 } }
        saving = true
        Task {
            do { try await trade.fish(mac, body); dismiss() } catch { self.error = words(error) }
            saving = false
        }
    }
}

// MARK: Parts

private extension String { var trimmed: String { trimmingCharacters(in: .whitespacesAndNewlines) } }

private struct FormPage<Content: View, Bottom: View>: View {
    let title: String
    let dirty, saving: Bool
    @ViewBuilder let content: Content
    @ViewBuilder let bottom: Bottom
    @Environment(\.dismiss) private var dismiss
    @FocusState private var typing: Bool

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) { content }.focused($typing)
                    .padding(.horizontal, 20).padding(.vertical, 14).frame(maxWidth: .infinity, alignment: .leading)
            }
            .scrollDismissesKeyboard(.interactively)
            .background(Paint.ground)
            .safeAreaInset(edge: .bottom, spacing: 0) {
                VStack(spacing: 12) { bottom }.padding(.horizontal, 20).padding(.vertical, 12).background(Paint.ground).overlay(alignment: .top) { Rule() }
            }
            .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Hủy") { dismiss() }.disabled(saving) }
                ToolbarItemGroup(placement: .keyboard) { Spacer(); Button("Xong") { typing = false } }
            }
        }
        .busy(saving)
        .interactiveDismissDisabled(dirty || saving)
    }
}

private struct Field<Content: View>: View {
    let name: String
    let content: Content
    init(_ name: String, @ViewBuilder content: () -> Content) { self.name = name; self.content = content() }
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(name).font(.subheadline).foregroundStyle(Paint.muted)
            HStack(spacing: 6) { content }.fontWeight(.semibold).padding(.horizontal, 14).frame(maxWidth: .infinity, minHeight: 50, alignment: .leading)
                .background(Paint.fill, in: .rect(cornerRadius: 14))
        }
        .accessibilityElement(children: .contain).accessibilityLabel(name)
    }
}

private struct DayField: View {
    @Binding var day: Date
    var from: Date?
    @State private var open = false

    var body: some View {
        let key = Show.key(day)
        let text = Show.age(key) < 2 ? Show.title(key) : key.split(separator: "-").reversed().joined(separator: "/")
        Field("Ngày") {
            Button { open = true } label: {
                HStack {
                    Text(text).monospacedDigit().lineLimit(1)
                    Spacer(minLength: 0)
                    Image(systemName: "calendar").foregroundStyle(Paint.muted).accessibilityHidden(true)
                }.frame(minHeight: 50).contentShape(.rect)
            }.buttonStyle(.plain).accessibilityLabel("Ngày, \(text)")
        }
        .sheet(isPresented: $open) {
            DatePicker("Ngày", selection: $day, in: min(from ?? .distantPast, .now)...Date.now, displayedComponents: .date)
                .datePickerStyle(.graphical).labelsHidden().environment(\.locale, Show.vietnam)
                .padding(.horizontal, 16).padding(.top, 20)
                .frame(maxHeight: .infinity, alignment: .top).background(Paint.ground)
                .presentationDetents([.height(440)]).presentationDragIndicator(.visible)
                .onChange(of: Show.key(day)) { open = false }
        }
    }
}

private struct Stepping: View {
    @Binding var text: String
    var body: some View {
        TextField("0", text: $text).keyboardType(.decimalPad).monospacedDigit()
        ForEach([("minus", -1000, "Bớt một"), ("plus", 1000, "Thêm một")], id: \.0) { icon, step, label in
            Button { text = Show.count(max(1000, (Typed.milli(text) ?? 0) + step), grouped: false) } label: {
                Image(systemName: icon).font(.system(size: 17, weight: .semibold)).frame(width: 34, height: 44).contentShape(.rect)
            }.accessibilityLabel(label)
        }
    }
}

private struct Chip: View {
    let text: String
    var on = false
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            Text(text).font(.subheadline.weight(.medium)).lineLimit(1).fixedSize().foregroundStyle(on ? Paint.ground : Paint.ink)
                .padding(.horizontal, 14).frame(minHeight: 40).background(on ? Color.accentColor : Paint.fill, in: .capsule).contentShape(.capsule)
        }.buttonStyle(.plain).accessibilityAddTraits(on ? .isSelected : [])
    }
}
