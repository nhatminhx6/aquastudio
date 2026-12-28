import SwiftUI

/// Every saved post, or only the favorites.
struct PostsView: View {
    struct Filter: Equatable {
        var query = "", kind = "", category = "", area = "", group = ""
        var days = 0
        /// The kinds, the products and the search field are always in view. The rest hides in the menu.
        var hidden: Bool { !group.isEmpty || days > 0 }
        var body: [String: Any] {
            var body: [String: Any] = ["query": query, "kind": kind, "category": category, "area": area, "group": group]
            if days > 0 { body["days"] = days }
            return body
        }
    }
    private struct Request: Equatable { let filter: Filter; let changes, hearts: Int }

    var favorites = false
    var openPosts: () -> Void = {}

    @Environment(Mac.self) private var mac
    @State private var filter = Filter()
    @State private var page: Page?
    @State private var rows = [Post]()
    @State private var failure: String?
    @State private var loaded = Date.now
    @State private var problem: String?
    @State private var doomed: Post?
    @State private var path = [Post]()
    /// What the list on screen answers, so that coming back to the tab keeps the place.
    @State private var shown: Request?
    /// Answers to an older question are dropped.
    @State private var turn = 0

    var body: some View {
        NavigationStack(path: $path) {
            list
                .plainTop()
                .navigationDestination(for: Post.self) { post in
                    PostView(post: post, star: { Task { await star(post) } }, delete: { doomed = post })
                }
        }
        .task(id: request) {
            guard shown != request else { return }
            if page != nil { try? await Task.sleep(for: .milliseconds(300)) }  // Typing.
            if !Task.isCancelled { await load() }
        }
        .alert("Xóa bài này?", isPresented: Binding { doomed != nil } set: { if !$0 { doomed = nil } }, presenting: doomed) { post in
            Button("Hủy", role: .cancel) {}
            Button("Xóa vĩnh viễn", role: .destructive) { Task { await delete(post) } }
        } message: { _ in Text("Xóa hẳn khỏi Mac, trong mọi lượt quét. Không lấy lại được, và quét lại nhóm cũng không lưu lại bài này. Bài gốc trên Facebook vẫn còn.") }
        .notice($problem)
    }

    private var request: Request { Request(filter: filter, changes: mac.changes, hearts: favorites ? mac.heartChanges : 0) }

    /// Rows come newest first, so each day is one run of them.
    private var days: [(day: String, posts: [Post])] {
        rows.reduce(into: []) { days, post in
            let day = post.day
            if days.last?.day == day { days[days.count - 1].posts.append(post) } else { days.append((day, [post])) }
        }
    }

    private var list: some View {
        let nothing = favorites && page != nil && rows.isEmpty && filter == Filter()
        return List {
            ScreenTitle(text: favorites ? "Yêu thích" : "Bài viết", note: nothing || page == nil ? "" : "\(Show.number(everything)) bài").bare(8, page == nil ? 12 : 0)
            if page != nil { Updated(at: loaded, failed: failure != nil).bare(0, 12) }
            if nothing {
                empty.bare(110)
            } else {
                HStack(spacing: 10) {
                    search
                    if !favorites { menu }
                }.bare(0, 16)
                if let page {
                    VStack(spacing: 0) {
                        Mix(counts: page.counts, chosen: $filter.kind)
                        Shelf(counts: page.categories, chosen: $filter.category, areas: page.areas, area: $filter.area)
                        Rule()
                    }
                    .listRowInsets(EdgeInsets()).listRowSeparator(.hidden).listRowBackground(Paint.ground)
                    posts(page)
                } else if let failure {
                    Unreachable(text: failure) { await load() }.bare(60)
                } else {
                    ProgressView().frame(maxWidth: .infinity).bare(120)
                }
            }
        }
        .plainList()
        .scrollDismissesKeyboard(.immediately)
        .refreshable { await load() }
    }

    private var everything: Int { page?.counts.values.reduce(0, +) ?? 0 }

    @ViewBuilder private func posts(_ page: Page) -> some View {
        if rows.isEmpty {
            ContentUnavailableView("Không có bài nào khớp", systemImage: "magnifyingglass", description: Text("Thử từ khác hoặc bỏ bớt bộ lọc.")).bare(50)
        }
        ForEach(days, id: \.day) { group in
            HStack {
                Text(filter.kind.isEmpty ? group.day : "\(Names.kind(filter.kind)), \(group.day.prefix(1).lowercased() + group.day.dropFirst())").foregroundStyle(Paint.muted)
                Spacer()
                if !filter.kind.isEmpty, group.day == days.first?.day { Button("Xem tất cả") { filter.kind = "" }.buttonStyle(.borderless) }
            }
            .font(.subheadline.weight(.semibold)).bare(20, 4)
            ForEach(group.posts) { post in
                PostRow(post: post, loved: mac.loves(post))
                    // The system arrow would sit beside the text, so the link hides behind the row.
                    .background { NavigationLink(value: post) { EmptyView() }.opacity(0) }
                    .bare()
                    .swipeActions { Button("Xóa", role: .destructive) { doomed = post }.tint(.red) }
                    .swipeActions(edge: .leading) {
                        Button { Task { await star(post) } } label: { Label(mac.loves(post) ? "Bỏ yêu thích" : "Yêu thích", systemImage: mac.loves(post) ? "heart.slash" : "heart") }.tint(.pink)
                    }
                    .onAppear { if post.id == rows.last?.id, rows.count < page.total { Task { await load(more: true) } } }
            }
        }
        if rows.count < page.total {
            ProgressView().frame(maxWidth: .infinity).bare(16, 16)
        } else if !favorites, let blank = page.blank, blank > 0 {
            Text("Đã ẩn \(Show.number(blank)) bài trống, không có chữ, ảnh hay bình luận.").font(.footnote).foregroundStyle(Paint.muted).bare(16, 24)
        }
    }

    private var search: some View {
        HStack(spacing: 9) {
            Image(systemName: "magnifyingglass").foregroundStyle(Paint.muted).accessibilityHidden(true)
            TextField("Tìm", text: $filter.query, prompt: Text(favorites ? "Tìm trong bài yêu thích" : "Ví dụ: congo, betta, đèn hồ").foregroundStyle(Paint.muted))
                .submitLabel(.search).autocorrectionDisabled().textInputAutocapitalization(.never)
            if !filter.query.isEmpty {
                Button("Xóa chữ", systemImage: "xmark.circle.fill") { filter.query = "" }.labelStyle(.iconOnly).buttonStyle(.borderless).tint(Paint.muted)
            }
        }
        .padding(.horizontal, 13).frame(minHeight: 46).background(Paint.fill, in: .rect(cornerRadius: 14))
    }

    private var empty: some View {
        VStack(spacing: 10) {
            Image(systemName: "heart").font(.system(size: 48, weight: .light)).foregroundStyle(Paint.heart).padding(.bottom, 8).accessibilityHidden(true)
            Heading(text: "Chưa có bài yêu thích")
            Text("Vuốt phải một bài, hoặc bấm tim trong chi tiết bài để lưu vào đây.").foregroundStyle(Paint.muted).multilineTextAlignment(.center)
            Button("Xem bài viết", action: openPosts).buttonStyle(Soft()).padding(.top, 14)
        }
        .padding(.horizontal, 26).frame(maxWidth: .infinity)
    }

    private var menu: some View {
        Menu {
            Picker("Nhóm Facebook", selection: $filter.group) {
                Text("Mọi nhóm").tag("")
                ForEach(page?.groups ?? []) { Text("\($0.name) (\($0.count))").tag($0.id) }
            }.pickerStyle(.menu)
            Picker("Thời gian", selection: $filter.days) {
                Text("Mọi thời gian").tag(0)
                Text("24 giờ qua").tag(1)
                Text("7 ngày qua").tag(7)
                Text("30 ngày qua").tag(30)
            }.pickerStyle(.menu)
            if filter.hidden {
                Button("Bỏ lọc", systemImage: "xmark") { filter = Filter(query: filter.query, kind: filter.kind, category: filter.category, area: filter.area) }
            }
        } label: {
            Image(systemName: "line.3.horizontal.decrease").foregroundStyle(filter.hidden ? Paint.ground : Paint.muted).frame(width: 46, height: 46)
                .background(filter.hidden ? Color.accentColor : Paint.fill, in: .rect(cornerRadius: 14))
                .accessibilityLabel(filter.hidden ? "Lọc, đang bật" : "Lọc")
        }
    }

    private func load(more: Bool = false) async {
        turn += 1
        // Reading the same list again keeps its length, so the place on screen stays.
        let mine = turn, asked = request
        do {
            let answer: Page = try await mac.call("/posts", filter.body.merging(["offset": more ? rows.count : 0, "favorite": favorites,
                                                                                             "limit": more ? 30 : min(100, max(30, asked.filter == shown?.filter ? rows.count : 0))]) { $1 })
            guard mine == turn else { return }
            page = answer
            shown = asked
            mac.learn(answer.rows)
            // New posts can shift the pages, so one may come twice.
            let known = Set(more ? rows.map(\.id) : [])
            rows = (more ? rows : []) + answer.rows.filter { !known.contains($0.id) }
            failure = nil
            if !more { loaded = .now }
        } catch {
            guard mine == turn, let text = words(error) else { return }
            failure = text
            if page != nil { problem = text }
        }
    }

    private func star(_ post: Post) async {
        do { try await mac.love(post, !mac.loves(post)) } catch { problem = words(error) }
    }

    private func delete(_ post: Post) async {
        do {
            let _: Done = try await mac.call("/delete", ["ids": [post.id]])
            path = []
            rows.removeAll { $0.id == post.id }
            mac.changed()
        } catch { problem = words(error) }
    }
}

/// How the posts split into kinds. Every post is in exactly one, and a tap shows only that kind.
private struct Mix: View {
    let counts: [String: Int]
    @Binding var chosen: String

    var body: some View {
        let kinds = Names.kinds.map { ($0.id, $0.name, counts[$0.id] ?? 0) }, sum = max(1, kinds.reduce(0) { $0 + $1.2 })
        VStack(spacing: 8) {
            GeometryReader { space in
                let some = kinds.filter { $0.2 > 0 }, room = space.size.width - 3 * Double(max(0, some.count - 1)) - 5 * Double(some.count)
                HStack(spacing: 3) {
                    ForEach(some, id: \.0) { id, _, count in
                        RoundedRectangle(cornerRadius: 3).fill(Names.color(id)).frame(width: 5 + max(0, room) * Double(count) / Double(sum))
                            .opacity(chosen.isEmpty || chosen == id ? 1 : 0.22)
                    }
                }
            }
            .frame(height: 8).padding(.horizontal, 20).accessibilityHidden(true)
            HStack(spacing: 0) {
                ForEach(kinds, id: \.0) { id, name, count in
                    if id != kinds.first?.0 { Spacer(minLength: 0) }
                    Button { chosen = chosen == id ? "" : id } label: {
                        VStack(spacing: 1) {
                            Text(Show.number(count)).font(.headline.bold()).monospacedDigit().foregroundStyle(Names.color(id))
                            Text(name).font(.footnote.weight(chosen == id ? .semibold : .regular)).foregroundStyle(chosen == id ? Paint.ink : Paint.muted)
                        }
                        .lineLimit(1).fixedSize()
                        .padding(.horizontal, 7).frame(minHeight: 54)
                        .background(chosen == id ? Paint.fill : .clear, in: .rect(cornerRadius: 12))
                        .contentShape(.rect)
                        .opacity(count > 0 || chosen == id ? 1 : 0.5)
                    }
                    .buttonStyle(.borderless)
                    .accessibilityLabel("\(name), \(count) bài").accessibilityAddTraits(chosen == id ? .isSelected : [])
                }
            }
            .padding(.horizontal, 11)
        }
        .dynamicTypeSize(...DynamicTypeSize.large)  // Five columns have to fit.
    }
}

/// The area and the products, in one row that scrolls sideways. A tap shows only that product.
private struct Shelf: View {
    let counts: [String: Int]?
    @Binding var chosen: String
    let areas: [Page.Region]?
    @Binding var area: String

    var body: some View {
        ScrollView(.horizontal) {
            HStack(spacing: 8) {
                if let areas { places(areas) }
                chip("", "Mọi sản phẩm", nil)
                ForEach(Names.categories.filter { counts == nil || counts?[$0.id] != nil || chosen == $0.id }, id: \.id) { id, name in
                    chip(id, name, counts.map { $0[id] ?? 0 })
                }
            }
            .padding(.horizontal, 20).padding(.top, 8).padding(.bottom, 14)
        }
        .scrollIndicators(.hidden)
    }

    /// Each province opens its districts.
    private func places(_ areas: [Page.Region]) -> some View {
        let on = !area.isEmpty
        return Menu {
            Button { area = "" } label: { pick("Mọi khu vực", !on) }
            ForEach(areas) { region in
                Menu(region.name) {
                    ForEach(region.options) { option in
                        Button { area = option.id } label: { pick("\(option.name) (\(option.count))", area == option.id) }
                    }
                }
            }
        } label: {
            HStack(spacing: 6) {
                Image(systemName: "mappin.and.ellipse")
                Text(Names.area(area)).fontWeight(.medium)
                Image(systemName: "chevron.down").font(.caption2.weight(.semibold))
            }
            .foregroundStyle(on ? Paint.ground : Paint.ink)
            .font(.subheadline).lineLimit(1).fixedSize()
            .padding(.horizontal, 14).frame(minHeight: 40)
            .background(on ? Color.accentColor : Paint.fill, in: .capsule)
            .contentShape(.capsule)
        }
        .accessibilityLabel("Khu vực: " + Names.area(area))
    }

    @ViewBuilder private func pick(_ name: String, _ on: Bool) -> some View {
        if on { Label(name, systemImage: "checkmark") } else { Text(name) }
    }

    private func chip(_ id: String, _ name: String, _ count: Int?) -> some View {
        let on = chosen == id
        return Button { chosen = on ? "" : id } label: {
            HStack(spacing: 6) {
                Text(name).fontWeight(.medium).foregroundStyle(on ? Paint.ground : Paint.ink)
                if let count { Text(Show.number(count)).monospacedDigit().foregroundStyle(on ? Paint.ground.opacity(0.8) : Paint.muted) }
            }
            .font(.subheadline).lineLimit(1).fixedSize()
            .padding(.horizontal, 14).frame(minHeight: 40)
            .background(on ? Color.accentColor : Paint.fill, in: .capsule)
            .contentShape(.capsule)
        }
        .buttonStyle(.borderless)
        .accessibilityLabel(count.map { "\(name), \($0) bài" } ?? name).accessibilityAddTraits(on ? .isSelected : [])
    }
}

private struct PostRow: View {
    let post: Post
    let loved: Bool
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 6) {
                Text(Names.kind(post.kind)).fontWeight(.semibold).foregroundStyle(Names.color(post.kind)).layoutPriority(1)
                price
                Spacer(minLength: 4)
                if loved { Image(systemName: "heart.fill").foregroundStyle(Paint.heart).accessibilityLabel("Yêu thích") }
                Text(post.time).layoutPriority(1)
            }.font(.subheadline)
            Group {
                if post.text.isEmpty {
                    // The first comment often says what the picture is about.
                    Text(post.comments.first.map { "\(post.wordless). Bình luận: \($0)" } ?? post.wordless)
                } else {
                    // Empty lines would use up the three that show.
                    Text(post.text.replacing(/\s*\n\s*/, with: "\n")).foregroundStyle(Paint.ink)
                }
            }.lineSpacing(2).lineLimit(3).padding(.top, 5).padding(.bottom, 8)
            if let places = post.places, !places.isEmpty {
                HStack(spacing: 5) {
                    Image(systemName: "mappin.and.ellipse").font(.caption).accessibilityHidden(true)
                    Text(places.joined(separator: " · ")).fontWeight(.medium).lineLimit(1)
                }
                .font(.subheadline).foregroundStyle(Paint.ink)
                .padding(.horizontal, 9).padding(.vertical, 4).background(Paint.fill, in: .rect(cornerRadius: 8))
                .accessibilityElement(children: .combine).accessibilityLabel("Khu vực: " + places.joined(separator: ", "))
                .padding(.bottom, 8)
            }
            HStack(spacing: 14) {
                Text(post.group).lineLimit(1)
                Spacer(minLength: 0)
                HStack(spacing: 5) { Image(systemName: "bubble.right"); Text(Show.number(post.commentCount ?? post.comments.count)) }
                    .accessibilityElement(children: .ignore).accessibilityLabel("\(post.commentCount ?? post.comments.count) bình luận")
            }.font(.subheadline)
            Rule().padding(.top, 14)
        }
        .foregroundStyle(Paint.muted).monospacedDigit()
        .padding(.top, 14)
        .contentShape(.rect)
    }

    @ViewBuilder private var price: some View {
        if let prices = post.prices, let first = prices.first {
            HStack(spacing: 4) {
                if post.priceByAI == true { Image(systemName: "sparkles").font(.caption).accessibilityLabel("AI đọc") }
                Text(prices.count > 1 ? "\(first) và \(prices.count - 1) giá khác" : first).fontWeight(.semibold).foregroundStyle(Paint.ink).lineLimit(1)
            }
        } else if post.priceHidden == true {
            Text("Giấu giá")
        }
    }
}

private struct PostView: View {
    @Environment(Mac.self) private var mac
    let post: Post
    let star: () -> Void
    let delete: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                Text(Names.kind(post.kind)).font(.callout.weight(.semibold)).foregroundStyle(Names.color(post.kind))
                Text(post.text.isEmpty ? post.wordless : post.text).foregroundStyle(post.text.isEmpty ? Paint.muted : Paint.ink).font(.title3).lineSpacing(4).textSelection(.enabled).padding(.top, 10).padding(.bottom, 20)
                Rule()
                Grid(alignment: .topLeading, horizontalSpacing: 20, verticalSpacing: 16) {
                    if let prices = post.prices, !prices.isEmpty {
                        fact(post.priceByAI == true ? "Giá, AI đọc" : "Giá", prices.joined(separator: ", ")).gridCellColumns(2)
                    }
                    let facts = facts
                    ForEach(Array(stride(from: 0, to: facts.count, by: 2)), id: \.self) { i in
                        GridRow {
                            fact(facts[i].0, facts[i].1)
                            if i + 1 < facts.count { fact(facts[i + 1].0, facts[i + 1].1) }
                        }
                    }
                }.padding(.vertical, 18)
                Rule()
                if let phones = post.phones, !phones.isEmpty {
                    ForEach(phones, id: \.self) { phone in
                        if let link = URL(string: "tel:" + phone.filter { $0.isNumber || $0 == "+" }) {
                            Link(destination: link) { Line(title: phone, note: "Số trong bài") { Icon(name: "phone") } trail: { Chevron() } }
                            Rule()
                        }
                    }
                }
                if let items = post.items, !items.isEmpty {
                    Heading(text: "AI đọc được").padding(.top, 24)
                    Text("Nên đối chiếu lại với bài gốc.").font(.subheadline).foregroundStyle(Paint.muted).padding(.top, 2)
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        Line(title: item.name, note: item.note) { EmptyView() } trail: { Text(item.price).fontWeight(.semibold).monospacedDigit() }
                        Rule()
                    }
                }
                HStack(spacing: 6) {
                    Heading(text: "Bình luận đã lưu")
                    Text(Show.number(post.comments.count)).font(.title3).foregroundStyle(Paint.muted)
                }.padding(.top, 24).padding(.bottom, 4)
                if post.comments.isEmpty { Text("Chưa lưu bình luận nào.").foregroundStyle(Paint.muted).padding(.top, 4) }
                ForEach(Array(post.comments.enumerated()), id: \.offset) { _, text in
                    Text(text).textSelection(.enabled).padding(.horizontal, 15).padding(.vertical, 11)
                        .background(Paint.fill, in: .rect(topLeadingRadius: 6, bottomLeadingRadius: 18, bottomTrailingRadius: 18, topTrailingRadius: 18))
                        .padding(.top, 9).padding(.trailing, 36)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 22).padding(.top, 8).padding(.bottom, 28)
        }
        .background(Paint.ground)
        .safeAreaInset(edge: .bottom, spacing: 0) {
            VStack(spacing: 0) {
                Rule()
                HStack(spacing: 12) {
                    if let link = post.link { Link(destination: link) { Label("Mở trên Facebook", systemImage: "arrow.up.right.square") }.buttonStyle(Strong()) }
                    Button("Xóa bài này", systemImage: "trash", action: delete).labelStyle(.iconOnly).buttonStyle(Soft(color: Paint.red))
                        .frame(maxWidth: post.link == nil ? .infinity : 56)
                }.padding(.horizontal, 20).padding(.vertical, 12)
            }.background(Paint.ground)
        }
        .toolbar(.hidden, for: .tabBar)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            let loved = mac.loves(post)
            Button(loved ? "Bỏ yêu thích" : "Yêu thích", systemImage: loved ? "heart.fill" : "heart", action: star).tint(Paint.heart)
        }
    }

    private var facts: [(String, String)] {
        var facts = [("Đăng lúc", post.when), ("Sản phẩm", post.categories.map(Names.category).joined(separator: ", "))]
        if let sizes = post.sizes, !sizes.isEmpty { facts.append(("Kích thước", sizes.joined(separator: "\n"))) }
        if let places = post.places, !places.isEmpty { facts.append(("Khu vực", places.joined(separator: ", "))) }
        if post.priceHidden == true { facts.append(("Giá", "Người bán giấu giá")) }
        facts.append(("Nhóm", post.group))
        if let count = post.reactions { facts.append(("Cảm xúc", Show.number(count))) }
        return facts
    }

    private func fact(_ name: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(name).font(.subheadline).foregroundStyle(Paint.muted)
            Text(value).fontWeight(.semibold)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
    }
}
