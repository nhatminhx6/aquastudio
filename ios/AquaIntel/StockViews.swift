import SwiftUI

/// One kind of fish: what is left, what it cost and every lot it came in.
struct FishView: View {
    let id, month: String
    let trade: Trade
    @Binding var sheet: TradeView.Sheet?

    @Environment(Mac.self) private var mac
    @State private var doomed: (id: Int, revision: Int, text: String)?
    @State private var working = false
    @State private var problem: String?

    var body: some View {
        Group {
            if let fish = trade.stock?.products.first(where: { $0.id == id }) { page(fish) }
            else { ContentUnavailableView("Dòng cá này không còn trong kho", systemImage: "fish") }
        }
        .background(Paint.ground)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .busy(working)
        .alert("Xóa mục này?", isPresented: Binding { doomed != nil } set: { if !$0 { doomed = nil } }, presenting: doomed) { item in
            Button("Hủy", role: .cancel) {}
            Button("Xóa", role: .destructive) { remove(item.id, item.revision) }
        } message: { Text("\($0.text). Kho cá sẽ được tính lại.") }
        .notice($problem)
    }

    private func page(_ fish: Stock.Fish) -> some View {
        let gain = fish.gain(month)
        return ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                Text(fish.name).font(.title.bold()).tracking(-0.6).accessibilityAddTraits(.isHeader)
                Total(name: "Còn trong kho", value: "\(Show.count(fish.left)) \(fish.unit)").padding(.top, 10)
                Rule().padding(.top, 14)
                Grid(alignment: .topLeading, horizontalSpacing: 20, verticalSpacing: 16) {
                    GridRow {
                        fact("Vốn thật", fish.each.map { "\(Show.money($0)) mỗi \(fish.unit)" } ?? "Đã hết")
                        fact(month.isEmpty ? "Lãi" : "Lãi \(Show.month(month).lowercased())", Show.money(gain), gain < 0 ? Paint.red : gain > 0 ? .accentColor : Paint.ink)
                    }
                    GridRow {
                        fact("Đã bán", "\(Show.count(fish.sold)) \(fish.unit)")
                        fact("Chết", "\(Show.count(fish.lost)) \(fish.unit)" + (fish.lost > 0 ? ", \(Int((100 * Double(fish.lost) / Double(max(1, fish.qty))).rounded()))%" : ""), fish.lost > 0 ? Paint.want : Paint.ink)
                    }
                }.padding(.vertical, 16)
                Rule()
                Heading(text: "Các lô").padding(.top, 22)
                ForEach(fish.lots) { lot in self.lot(lot, fish); Rule() }
            }
            .padding(.horizontal, 22).padding(.bottom, 24).frame(maxWidth: .infinity, alignment: .leading)
        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            if fish.left > 0 {
                Button("Bán \(fish.name)") { sheet = .entry(Draft("in", name: fish.name, unit: fish.unit)) }.buttonStyle(Strong())
                    .padding(.horizontal, 20).padding(.vertical, 12).background(Paint.ground).overlay(alignment: .top) { Rule() }
            }
        }
    }

    private func fact(_ name: String, _ value: String, _ color: Color = Paint.ink) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(name).font(.subheadline).foregroundStyle(Paint.muted)
            Text(value).fontWeight(.semibold).monospacedDigit().foregroundStyle(color)
        }.frame(maxWidth: .infinity, alignment: .leading).accessibilityElement(children: .combine)
    }

    private func lot(_ lot: Stock.Lot, _ fish: Stock.Fish) -> some View {
        let parts = [("Còn", lot.left, Color.accentColor), ("Bán", lot.sold, Paint.muted.opacity(0.55)), ("Chết", lot.lost, Paint.want)].filter { $0.1 > 0 }
        return VStack(alignment: .leading, spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                HStack { Text(lot.title); Spacer(); Text("còn \(Show.count(lot.left))").monospacedDigit() }.fontWeight(.semibold)
                Text("\(Show.count(lot.qty)) \(fish.unit), vốn \(Show.money(lot.cost))" + (lot.each.map { ", vốn thật \(Show.money($0)) mỗi \(fish.unit)" } ?? "")).font(.subheadline).foregroundStyle(Paint.muted)
                if !lot.note.isEmpty { Text(lot.note).font(.subheadline).foregroundStyle(Paint.muted) }
            }
            GeometryReader { space in
                let room = space.size.width - 3 * Double(max(0, parts.count - 1)) - 5 * Double(parts.count)
                HStack(spacing: 3) {
                    ForEach(parts, id: \.0) { _, amount, color in
                        RoundedRectangle(cornerRadius: 3).fill(color).frame(width: 5 + max(0, room) * Double(amount) / Double(max(1, lot.qty)))
                    }
                }
            }.frame(height: 8).accessibilityHidden(true)
            if parts.count > 1 {
                HStack(spacing: 16) {
                    ForEach(parts, id: \.0) { name, amount, color in
                        HStack(spacing: 6) { RoundedRectangle(cornerRadius: 3).fill(color).frame(width: 9, height: 9); Text("\(name) \(Show.count(amount))") }
                    }
                }.font(.subheadline).foregroundStyle(Paint.muted).monospacedDigit()
            }
            ForEach(lot.losses) { loss in
                let text = [Show.short(loss.day), "chết \(Show.count(loss.qty))", loss.note].filter { !$0.isEmpty }.joined(separator: ", ")
                HStack {
                    Text(text).font(.subheadline)
                    Spacer()
                    Button("Xóa") { doomed = (loss.id, loss.revision, "Hao hụt \(text)") }.font(.subheadline).tint(Paint.red).frame(minHeight: 40)
                }.padding(.horizontal, 13).background(Paint.fill, in: .rect(cornerRadius: 12))
            }
            HStack(spacing: 24) {
                if fish.left > 0, lot.qty > lot.lost { Button("Ghi hao hụt") { sheet = .loss(fish, lot) }.tint(Paint.want) }
                if lot.kind == "have" { Button("Xóa lô") { doomed = (lot.id, lot.revision, lot.title) }.tint(Paint.red) }
            }.font(.subheadline.weight(.semibold))
        }.padding(.vertical, 16)
    }

    private func remove(_ id: Int, _ revision: Int) {
        working = true
        Task {
            do { try await trade.fish(mac, ["action": "remove", "id": id, "revision": revision]) } catch { problem = words(error) }
            working = false
        }
    }
}

/// Sales the stock cannot explain. Their money stays out of the profit until they are sorted out.
struct MatchView: View {
    let trade: Trade
    @Binding var sheet: TradeView.Sheet?

    @Environment(Mac.self) private var mac
    @State private var working = false
    @State private var problem: String?
    @State private var chosen: (sale: Stock.Sale, fish: Stock.Fish)?

    var body: some View {
        let sales = trade.stock?.unmatched ?? []
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Text("Đơn bán chưa khớp kho").font(.title.bold()).tracking(-0.6).accessibilityAddTraits(.isHeader)
                Text(sales.isEmpty ? "Mọi đơn bán đã khớp với kho." : "Chọn dòng cá đã bán để trừ kho và tính lãi. Tên cũ được giữ trong ghi chú.").foregroundStyle(Paint.muted).padding(.bottom, 6)
                ForEach(sales) { card($0) }
            }.padding(.horizontal, 20).padding(.bottom, 24).frame(maxWidth: .infinity, alignment: .leading)
        }
        .background(Paint.ground)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .busy(working)
        .alert("Trừ vào \(chosen?.fish.name ?? "")?", isPresented: Binding { chosen != nil } set: { if !$0 { chosen = nil } }, presenting: chosen) { pick in
            Button("Hủy", role: .cancel) {}
            Button("Trừ kho") { assign(pick.sale, pick.fish) }
        } message: { Text("Đơn \($0.sale.name), \(Show.count($0.sale.qty)) \($0.sale.unit) sẽ đổi tên thành \($0.fish.name).") }
        .notice($problem)
    }

    private func card(_ sale: Stock.Sale) -> some View {
        let choices = sale.known ? [] : (trade.stock?.products ?? []).filter { $0.unit == sale.unit }
        return VStack(alignment: .leading, spacing: 4) {
            HStack { Text(sale.name); Spacer(); Text(Show.money(sale.total)).monospacedDigit().foregroundStyle(.tint) }.fontWeight(.semibold)
            Text("\(Show.short(sale.day)), bán \(Show.count(sale.qty)) \(sale.unit). " + (sale.known
                ? "Kho lúc đó thiếu \(Show.count(sale.missing)) \(sale.unit), kiểm tra lại ngày và số lượng nhập." : "Kho chưa có lô nào tên này."))
                .font(.subheadline).foregroundStyle(Paint.muted)
            HStack(spacing: 10) {
                if !choices.isEmpty {
                    Menu { ForEach(choices) { fish in Button("\(fish.name) (còn \(Show.count(fish.left)))") { chosen = (sale, fish) } } } label: {
                        HStack { Text("Trừ vào dòng cá"); Spacer(); Image(systemName: "chevron.up.chevron.down").font(.footnote) }
                            .fontWeight(.semibold).padding(.horizontal, 14).frame(maxWidth: .infinity, minHeight: 46).background(Paint.fill, in: .rect(cornerRadius: 13))
                    }
                }
                if let entry = trade.entries?.first(where: { $0.id == sale.id }) {
                    Button { sheet = .entry(Draft(entry)) } label: {
                        Text("Sửa đơn").fontWeight(.semibold).padding(.horizontal, 14).frame(minHeight: 46).background(Paint.fill, in: .rect(cornerRadius: 13))
                    }
                }
            }.padding(.top, 9)
        }
        .padding(16).overlay { RoundedRectangle(cornerRadius: 18).stroke(Paint.line) }
    }

    private func assign(_ sale: Stock.Sale, _ fish: Stock.Fish) {
        working = true
        Task {
            do { try await trade.fish(mac, ["action": "assign", "id": sale.id, "revision": sale.revision, "name": fish.name]) } catch { problem = words(error) }
            working = false
        }
    }
}
