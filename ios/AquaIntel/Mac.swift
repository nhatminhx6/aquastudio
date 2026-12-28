import Foundation
import Observation

private struct Refusal: Decodable { let error: String }

/// Where the Mac mini answers. Built into the app from Server.xcconfig, so there is nothing to set up on the phone.
struct Server: Equatable {
    let host, key: String

    init?(_ info: [String: Any]?) {
        guard let host = info?["AquaHost"] as? String, let key = info?["AquaKey"] as? String,
              !host.isEmpty, key.count >= 32, URL(string: "https://" + host)?.host != nil else { return nil }
        (self.host, self.key) = (host, key)
    }

    var address: String {
        #if DEBUG
        if host.hasPrefix("localhost:") { return "http://" + host }  // A test server on this computer.
        #endif
        return "https://" + host
    }
}

struct Problem: LocalizedError {
    let errorDescription: String?
    init(_ text: String) { errorDescription = text }
}

/// The connection to the Mac mini. All data stays there.
@MainActor @Observable
final class Mac {
    static let name = "Mac mini"
    let server = Server(Bundle.main.infoDictionary)
    /// Goes up after every deletion and every return to the app, so that each tab reads again.
    private(set) var changes = 0
    /// The newest known heart of each post, shared by every list that shows it.
    private(set) var hearts = [String: Bool]()
    /// Goes up when a heart is saved, so that the favorites read again.
    private(set) var heartChanges = 0
    @ObservationIgnored private let session: URLSession = {
        let config = URLSessionConfiguration.ephemeral
        config.waitsForConnectivity = false
        return URLSession(configuration: config)
    }()

    func changed() { changes += 1 }

    func loves(_ post: Post) -> Bool { hearts[post.id] ?? post.favorite }

    func learn(_ posts: [Post]) { for post in posts { hearts[post.id] = post.favorite } }

    func love(_ post: Post, _ on: Bool) async throws {
        let old = loves(post)
        hearts[post.id] = on
        do { let _: Done = try await call("/favorite", ["id": post.id, "on": on]) }
        catch { hearts[post.id] = old; throw error }
        heartChanges += 1
    }

    func call<T: Decodable>(_ path: String, _ body: [String: Any] = [:]) async throws -> T {
        do { return try await send(path, body) }
        catch let error as URLError where error.code != .cancelled {
            // Coming back to the app or changing networks leaves dead connections behind, so reading gets a second try.
            // Changes are never sent twice.
            let reads = ["/hello", "/posts"].contains(path) || ["/storage", "/cash", "/stock"].contains(path) && body["action"] == nil
            guard reads else { throw Problem("Mất kết nối với \(Self.name). Tải lại xem đã lưu chưa rồi hãy làm lại.") }
            if error.code == .notConnectedToInternet { throw Problem("iPhone chưa có mạng.") }
            do { return try await send(path, body) }
            catch let error as URLError where error.code != .cancelled {
                throw Problem("Không gọi được \(Self.name). Kiểm tra mạng trên iPhone, và Mac mini đang bật, có mạng.")
            }
        }
    }

    private func send<T: Decodable>(_ path: String, _ body: [String: Any]) async throws -> T {
        guard let server, let url = URL(string: server.address + path) else { throw Problem("App chưa có địa chỉ Mac mini.") }
        var request = URLRequest(url: url, timeoutInterval: path == "/hello" ? 15 : 90)
        request.httpMethod = "POST"
        request.setValue("Bearer " + server.key, forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONSerialization.data(withJSONObject: body)
        let (data, response) = try await session.data(for: request)
        switch (response as? HTTPURLResponse)?.statusCode ?? 0 {
        case 200: break
        case 401: throw Problem("Khóa trong app không còn đúng. Build lại app với file Server.xcconfig mới.")
        case 404: throw Problem("Máy chủ trên Mac mini đang chạy bản cũ. Cập nhật rồi mở lại iphone_server.command.")
        case 502...504: throw Problem("Mac mini có mạng nhưng máy chủ AquaIntel chưa chạy.")
        default: throw Problem((try? JSONDecoder().decode(Refusal.self, from: data).error) ?? "Mac mini không xử lý được yêu cầu.")
        }
        do { return try JSONDecoder().decode(T.self, from: data) }
        catch { throw Problem("App trên iPhone và máy chủ trên Mac mini khác phiên bản. Cập nhật cả hai.") }
    }
}

/// Task cancellation is not worth telling anyone about.
func words(_ error: Error) -> String? {
    if error is CancellationError || (error as? URLError)?.code == .cancelled { return nil }
    return error.localizedDescription
}
