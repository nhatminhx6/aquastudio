import SwiftUI

struct Storage: Decodable {
    struct Day: Decodable, Identifiable, Hashable {
        let day: String
        let parts, bytes, posts, new, comments, buying, selling, priced: Int
        let categories: [String: Int]
        var id: String { day }
    }
    /// One run on one day.
    struct Part: Decodable, Identifiable {
        let key, day, group, kind, since, until: String
        let posts, comments, bytes: Int
        let busy: Bool
        var id: String { key + "|" + day }
    }
    struct Extra: Decodable, Identifiable {
        let id, name: String
        let count, bytes: Int
        let removable: Bool
    }
    let total, posts, mirrored: Int
    let paired: Bool
    let days: [Day]
    let parts: [Part]
    let extras: [Extra]
    let groupNames: [String: String]

    func name(_ group: String) -> String { groupNames[group] ?? "Nhóm " + group }
}

struct Check: Decodable { let parts, posts, gone, bytes, rows: Int }
struct Done: Decodable { let ok: Bool }

struct Post: Decodable, Identifiable, Hashable {
    /// One thing the AI on the Mac found in the text.
    struct Item: Decodable, Hashable { let name, note, price: String }

    let id, url, text, group, kind: String
    let categories, comments: [String]
    let favorite: Bool
    let published, seen: String?
    let approximate: Bool
    let reactions, commentCount: Int?
    // Older Macs do not send these.
    let pictures, priceByAI, priceHidden: Bool?
    let prices, sizes, places, phones: [String]?
    let items: [Item]?

    /// Stands in for the text of a post that has none.
    var wordless: String { pictures == true ? "Chỉ có ảnh" : "Bài không có chữ" }

    var when: String {
        if let date = Show.date(published) { return (approximate ? "Khoảng " : "") + Show.moment(date) }
        if let date = Show.date(seen) { return "Thấy " + Show.moment(date) }
        return "Chưa rõ ngày"
    }
    private var date: Date? { Show.date(published) ?? Show.date(seen) }
    /// For lists that already show the day.
    var time: String { date.map(Show.time) ?? "" }
    var day: String { date.map { Show.title(Show.key($0)) } ?? "Chưa rõ ngày" }
    /// The text comes from Facebook pages, so only a plain Facebook link may be opened.
    var link: URL? {
        guard let url = URL(string: url), url.scheme == "https", let host = url.host(),
              host == "facebook.com" || host.hasSuffix(".facebook.com") else { return nil }
        return url
    }
}

struct Page: Decodable {
    struct Group: Decodable, Identifiable, Hashable {
        let id, name: String
        let count: Int
    }
    /// One province with its districts, or places that have none.
    struct Region: Decodable, Identifiable, Hashable {
        let name: String
        let options: [Group]
        var id: String { name }
    }
    let total: Int
    /// Posts left out because nothing of them was saved.
    let blank: Int?
    let counts: [String: Int]
    /// Posts of each product. Older Macs do not send it.
    let categories: [String: Int]?
    /// Where the posts say they are. Older Macs do not send it.
    let areas: [Region]?
    let groups: [Group]
    let rows: [Post]
}

/// One line of the cashbook. Money in đồng, the quantity in thousandths.
struct Entry: Decodable, Identifiable {
    static let categories = ["Cá", "Phụ kiện", "Thức ăn"]
    static let kinds = ["in": "Bán hàng", "out": "Nhập hàng", "fee": "Chi phí"]

    let id, milli, price, total, revision: Int
    let day, kind, category, name, unit, note: String
    var incoming: Bool { kind == "in" }
}
struct Cashbook: Decodable { let rows: [Entry] }

/// The fish the Mac works out from the cashbook. Money in đồng, amounts in thousandths.
struct Stock: Decodable {
    struct Loss: Decodable, Identifiable { let id, revision, qty: Int; let day, note: String }
    struct Lot: Decodable, Identifiable {
        let id, revision, qty, cost, lost, sold, left: Int
        let uid, day, kind, note: String
        /// The real cost of one, or none when the whole lot died.
        let each: Int?
        let losses: [Loss]
        var title: String { (kind == "have" ? "Cá có sẵn " : "Lô nhập ") + Show.short(day) }
    }
    struct Result: Decodable { let day: String; let revenue, cost: Int }
    struct Fish: Decodable, Identifiable {
        let name, unit: String
        let qty, lost, sold, left, value: Int
        let lots: [Lot]
        let results: [Result]
        var id: String { unit + "|" + name }
        var each: Int? { left > 0 ? Int((Double(value) * 1000 / Double(left)).rounded()) : nil }
        /// Newest lot first, so the last one with fish is the oldest.
        var about: String {
            guard let each, let oldest = lots.last(where: { $0.left > 0 }) else { return "Đã bán \(Show.count(sold)) \(unit)" }
            return "Vốn \(Show.money(each)) mỗi \(unit), nuôi \(Show.age(oldest.day)) ngày"
        }
        func gain(_ month: String) -> Int { results.filter { $0.day.hasPrefix(month) }.reduce(0) { $0 + $1.revenue - $1.cost } }
    }
    struct Sale: Decodable, Identifiable {
        let id, revision, qty, missing, total: Int
        let day, name, unit: String
        /// The stock has this fish, only not enough of it at the time.
        let known: Bool
    }
    struct Fee: Decodable { let day: String; let total: Int }
    let products: [Fish]
    let unmatched: [Sale]
    let fees: [Fee]
}

enum Names {
    static let categories: [(id: String, name: String)] = [
        ("fish", "Cá cảnh"), ("tanks", "Hồ cá"), ("equipment", "Thiết bị"), ("mixed", "Cá & mặt hàng khác"), ("plants", "Cây thủy sinh"),
        ("invertebrates", "Tôm, tép, ốc"), ("materials", "Vật liệu"), ("consumables", "Vật tư tiêu hao"),
        ("other", "Khác"), ("unknown", "Chưa xác định")]
    static func category(_ id: String) -> String { categories.first { $0.id == id }?.name ?? id }

    /// "TP.HCM/Quận 12", "-" for posts that name no place, or "~TP.HCM" for those of them in a group there.
    static func area(_ id: String) -> String {
        switch id.first {
        case nil: "Mọi khu vực"
        case "-": "Không ghi khu vực"
        case "~": "Nhóm " + id.dropFirst()
        default: String(id.split(separator: "/").last ?? "")
        }
    }

    static let kinds: [(id: String, name: String)] = [
        ("want", "Cần mua"), ("offer", "Rao bán"), ("question", "Hỏi đáp"), ("talk", "Chuyện trò"), ("unsure", "Chưa phân loại")]
    static func kind(_ id: String) -> String { kinds.first { $0.id == id }?.name ?? id }
    static func color(_ kind: String) -> Color {
        switch kind {
        case "want": Paint.want
        case "offer": .accentColor
        case "question": Paint.question
        case "talk": Paint.talk
        default: Paint.muted
        }
    }
    static func run(_ kind: String) -> String { ["scan": "Lượt quét", "hunt": "Săn tin mới", "import": "Bản nhập"][kind] ?? kind }
}

enum Show {
    static let vietnam = Locale(identifier: "vi_VN")

    static func number(_ n: Int) -> String { n.formatted(.number.locale(vietnam)) }

    /// In thousands, the same as the Mac app.
    static func money(_ dong: Int) -> String {
        (Double(dong) / 1000).formatted(.number.precision(.fractionLength(0...3)).locale(vietnam)) + "k"
    }

    /// An amount kept in thousandths.
    static func count(_ milli: Int, grouped: Bool = true) -> String {
        (Double(milli) / 1000).formatted(.number.precision(.fractionLength(0...3)).grouping(grouped ? .automatic : .never).locale(vietnam))
    }

    /// A month as in "2026-12". Empty means all time.
    static func month(_ month: String) -> String {
        if month.isEmpty { return "Tất cả" }
        if key(.now).hasPrefix(month) { return "Tháng này" }
        return "Tháng " + month.split(separator: "-").reversed().map { String(Int($0) ?? 0) }.joined(separator: "/")
    }

    /// Decimal units, the same as the Mac app.
    static func size(_ bytes: Int) -> String {
        func short(_ value: Double) -> String { value.formatted(.number.precision(.fractionLength(0...1)).locale(vietnam)) }
        let value = Double(bytes)
        if value >= 1e9 { return short(value / 1e9) + " GB" }
        if value >= 1e6 { return short(value / 1e6) + " MB" }
        return number(max(bytes > 0 ? 1 : 0, Int((value / 1000).rounded()))) + " KB"
    }

    /// Python writes six decimals of a second, which the system parser does not expect.
    static func date(_ text: String?) -> Date? {
        guard let text else { return nil }
        return try? Date(text.replacing(/\.\d+/, with: ""), strategy: .iso8601)
    }

    static func time(_ date: Date) -> String {
        date.formatted(.dateTime.hour(.twoDigits(amPM: .omitted)).minute(.twoDigits).locale(vietnam))
    }

    static func moment(_ date: Date) -> String {
        let time = time(date)
        if Calendar.current.isDateInToday(date) { return time + " hôm nay" }
        if Calendar.current.isDateInYesterday(date) { return time + " hôm qua" }
        return time + " " + short(key(date))
    }

    static func clock(_ part: Storage.Part) -> String {
        let times = [part.since, part.until].compactMap { date($0).map(time) }
        return NSOrderedSet(array: times).array.compactMap { $0 as? String }.joined(separator: "–")
    }

    static func day(_ text: String) -> Date? {
        let parts = text.split(separator: "-").compactMap { Int($0) }
        guard parts.count == 3 else { return nil }
        return Calendar(identifier: .gregorian).date(from: DateComponents(year: parts[0], month: parts[1], day: parts[2]))
    }

    /// The Mac's name for a day, as in "2026-12-26".
    static func key(_ date: Date) -> String {
        let parts = Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: date)
        return String(format: "%04d-%02d-%02d", parts.year ?? 0, parts.month ?? 0, parts.day ?? 0)
    }

    static func short(_ day: String) -> String { day.split(separator: "-").dropFirst().reversed().joined(separator: "/") }

    static func age(_ day: String) -> Int {
        guard let date = self.day(day) else { return 0 }
        return Calendar.current.dateComponents([.day], from: date, to: Calendar.current.startOfDay(for: .now)).day ?? 0
    }

    static func title(_ day: String) -> String {
        switch age(day) {
        case 0: "Hôm nay"
        case 1: "Hôm qua"
        case 2..<300: short(day)
        default: day.split(separator: "-").reversed().joined(separator: "/")
        }
    }
}
