import CryptoKit
import Foundation
import Observation
import Security

private struct Refusal: Decodable { let error: String }

/// What the QR code on the Mac holds.
struct Pairing: Codable, Equatable, Identifiable {
    let name: String
    let hosts: [String]
    let port: Int
    let token: String
    let certificate: String
    var id: String { token }

    init?(link: String) {
        guard let parts = URLComponents(string: link.trimmingCharacters(in: .whitespacesAndNewlines)),
              parts.scheme == "aquaintel", parts.host == "pair" else { return nil }
        // Python writes a space as "+", which URLComponents leaves alone.
        let items = (parts.percentEncodedQueryItems ?? []).map {
            ($0.name, ($0.value ?? "").replacingOccurrences(of: "+", with: " ").removingPercentEncoding ?? "")
        }
        let values = Dictionary(items, uniquingKeysWith: { first, _ in first })
        let hosts = (values["h"] ?? "").split(separator: ",").map(String.init)
        guard !hosts.isEmpty, let port = Int(values["p"] ?? ""), (1...65535).contains(port),
              let token = values["t"], token.count >= 32,
              let certificate = values["c"], certificate.count == 64 else { return nil }
        self.name = values["n"].flatMap { $0.isEmpty ? nil : $0 } ?? "Mac"
        self.hosts = hosts
        self.port = port
        self.token = token
        self.certificate = certificate
    }
}

struct Problem: LocalizedError {
    let errorDescription: String?
    init(_ text: String) { errorDescription = text }
}

/// Accepts one certificate only: the one named in the pairing code.
private final class Pin: NSObject, URLSessionDelegate {
    let certificate: String
    init(_ certificate: String) { self.certificate = certificate }

    func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge) async
        -> (URLSession.AuthChallengeDisposition, URLCredential?) {
        guard challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              let trust = challenge.protectionSpace.serverTrust,
              let leaf = (SecTrustCopyCertificateChain(trust) as? [SecCertificate])?.first else { return (.cancelAuthenticationChallenge, nil) }
        let seen = SHA256.hash(data: SecCertificateCopyData(leaf) as Data).map { String(format: "%02x", $0) }.joined()
        return seen == certificate ? (.useCredential, URLCredential(trust: trust)) : (.cancelAuthenticationChallenge, nil)
    }
}

/// The connection to the Mac. All data stays there, the phone keeps only the pairing.
@MainActor @Observable
final class Mac {
    private(set) var pairing: Pairing?
    /// Goes up after every deletion, so that each tab reads again.
    private(set) var changes = 0
    /// The newest known heart of each post, shared by every list that shows it.
    private(set) var hearts = [String: Bool]()
    /// Goes up when a heart is saved, so that the favorites read again.
    private(set) var heartChanges = 0
    @ObservationIgnored private var session: URLSession?
    @ObservationIgnored private var host: String?

    init() { use(Vault.read()) }

    func pair(_ new: Pairing) throws {
        try Vault.write(new)
        use(new)
    }

    func forget() {
        Vault.erase()
        use(nil)
    }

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

    private func use(_ new: Pairing?) {
        session?.invalidateAndCancel()
        pairing = new
        host = nil
        hearts = [:]
        session = new.map {
            let config = URLSessionConfiguration.ephemeral
            config.waitsForConnectivity = false
            return URLSession(configuration: config, delegate: Pin($0.certificate), delegateQueue: nil)
        }
    }

    func call<T: Decodable>(_ path: String, _ body: [String: Any] = [:]) async throws -> T {
        guard let pairing, let session else { throw Problem("Chưa ghép nối với Mac.") }
        let known = host != nil
        let target = try await reach(pairing, session)
        do {
            return try await Self.send(path, body, pairing, session, target, wait: 90)
        } catch let error as URLError where error.code != .cancelled {
            // The phone may have moved to another network. Changes are never sent twice.
            host = nil
            guard known, path == "/posts" || ["/storage", "/cash", "/stock"].contains(path) && body["action"] == nil else {
                throw Problem("Mất kết nối với \(pairing.name). Tải lại xem đã lưu chưa rồi hãy làm lại.")
            }
            return try await Self.send(path, body, pairing, session, try await reach(pairing, session), wait: 90)
        }
    }

    /// Asks every address at once and keeps the first that answers.
    private func reach(_ pairing: Pairing, _ session: URLSession) async throws -> String {
        if let host { return host }
        struct Hello: Decodable { let ok: Bool }
        let found = await withTaskGroup(of: Result<String, Error>.self) { group -> Result<String, Error> in
            for host in pairing.hosts {
                group.addTask {
                    do {
                        let _: Hello = try await Self.send("/hello", [:], pairing, session, host, wait: 8)
                        return .success(host)
                    } catch { return .failure(error) }
                }
            }
            var refusal: Error?
            for await result in group {
                switch result {
                case .success: group.cancelAll(); return result
                case .failure(let error): if error is Problem { refusal = error }
                }
            }
            return .failure(refusal ?? Problem("Không thấy \(pairing.name). Mở AquaIntel trên Mac và cho iPhone vào cùng Wi-Fi hoặc VPN."))
        }
        try Task.checkCancellation()
        let answer = try found.get()
        if self.pairing == pairing { host = answer }
        return answer
    }

    nonisolated private static func send<T: Decodable>(_ path: String, _ body: [String: Any], _ pairing: Pairing, _ session: URLSession,
                                                       _ host: String, wait: TimeInterval) async throws -> T {
        guard let url = URL(string: "https://\(host):\(pairing.port)\(path)") else { throw URLError(.badURL) }
        var request = URLRequest(url: url, timeoutInterval: wait)
        request.httpMethod = "POST"
        request.setValue("Bearer " + pairing.token, forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONSerialization.data(withJSONObject: body)
        let (data, response) = try await session.data(for: request)
        let status = (response as? HTTPURLResponse)?.statusCode
        if status == 404 { throw Problem("AquaIntel trên Mac đang chạy bản cũ. Thoát hẳn rồi mở lại.") }
        guard status == 200 else {
            throw Problem((try? JSONDecoder().decode(Refusal.self, from: data).error) ?? "Mac không xử lý được yêu cầu.")
        }
        do { return try JSONDecoder().decode(T.self, from: data) }
        catch { throw Problem("App trên iPhone và trên Mac khác phiên bản. Cập nhật cả hai.") }
    }
}

/// Task cancellation is not worth telling anyone about.
func words(_ error: Error) -> String? {
    if error is CancellationError || (error as? URLError)?.code == .cancelled { return nil }
    return error.localizedDescription
}

/// The pairing opens the Mac's data, so it lives in the Keychain and never leaves this phone.
private enum Vault {
    static let query: [CFString: Any] = [kSecClass: kSecClassGenericPassword,
                                         kSecAttrService: "com.aquastudio.aquaintel.pairing", kSecAttrAccount: "mac"]

    static func read() -> Pairing? {
        var found: CFTypeRef?
        guard SecItemCopyMatching(query.merging([kSecReturnData: true]) { $1 } as CFDictionary, &found) == errSecSuccess,
              let data = found as? Data else { return nil }
        return try? JSONDecoder().decode(Pairing.self, from: data)
    }

    static func write(_ pairing: Pairing) throws {
        erase()
        let item = query.merging([kSecValueData: try JSONEncoder().encode(pairing),
                                  kSecAttrAccessible: kSecAttrAccessibleWhenUnlockedThisDeviceOnly]) { $1 }
        guard SecItemAdd(item as CFDictionary, nil) == errSecSuccess else { throw Problem("Không lưu được mã ghép nối trên iPhone.") }
    }

    static func erase() { SecItemDelete(query as CFDictionary) }
}
