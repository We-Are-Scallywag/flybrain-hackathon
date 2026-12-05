#if os(Linux)
import Crypto
#else
import CryptoKit
#endif
import Foundation

/// Swift port of docs/research/fly-nose-phone/engine.js. The weights, calibration and
/// Python golden fixtures are read at runtime from that page's embedded JSON payload,
/// which Xcode copies into the bundle by file reference. Nothing is duplicated here.
///
/// Arithmetic mirrors the JavaScript: Float32 storage, Double accumulation, and
/// Math.fround at the same two points of the activation. That keeps every Kenyon-cell
/// bit comparable with the Python reference vectors embedded in the page.
final class Circuit: @unchecked Sendable {
    static let expectedPackSHA256 = "9596f0404a6b78f2d0e4b749bf3c67ecfaa30af256e995c9d850637cc53fdf23"
    static let glomeruliPerToken = 3

    struct Fixture: Decodable {
        let name: String
        let session: String?
        let rssi: [Int]
        let score: Double
        let kcBits: String
    }

    private struct Payload: Decodable {
        let n: Int
        let edges: Int
        let pack_sha256: String
        let offset, pre, weight, gain, theta, kcWeight, ornGlom: String
        let idx: [String: [Int]]
        let pnRef: Double
        let steps: Int
        let leak: Double
        let maxRate: Double
        let maxNorm: Double
        let channels: [String: [Int]]
        let windows: [Fixture]
    }

    enum LoadError: Error, CustomStringConvertible {
        case missingResource, noPayload, badBlob(String), inconsistent(String)
        var description: String {
            switch self {
            case .missingResource: return "fly-nose-phone.html is not in the app bundle."
            case .noPayload: return "The circuit page has no embedded payload."
            case .badBlob(let name): return "The \(name) array is malformed."
            case .inconsistent(let what): return "The circuit payload is inconsistent: \(what)."
            }
        }
    }

    let neuronCount: Int
    let edgeCount: Int
    let packSHA256: String
    /// Count of distinct glomeruli reached by ORNs, as len(model.glomeruli) in Python.
    let glomerulusCount: Int
    let fixtures: [Fixture]
    let fixtureChannels: [String: [Int]]

    private let offset: [UInt32]
    private let pre: [UInt16]
    private let weight: [Float]
    private let gain: [Float]
    private let theta: [Float]
    private let kcWeight: [Float]
    private let ornGlom: [Int16]
    private let kc: [Int]
    private let pn: [Int]
    private let orn: [Int]
    private let pnRef: Double
    private let steps: Int
    private let leak: Double
    private let maxRate: Double
    private let maxNorm: Double

    var kcCount: Int { kc.count }

    static func loadBundled() throws -> Circuit {
        guard let url = Bundle.main.url(forResource: "fly-nose-phone", withExtension: "html") else {
            throw LoadError.missingResource
        }
        let data = try Data(contentsOf: url)
        return try Circuit(html: String(decoding: data, as: UTF8.self))
    }

    init(html: String) throws {
        guard let open = html.range(of: "id=\"pack\">"),
              let close = html.range(of: "</script>", range: open.upperBound..<html.endIndex) else {
            throw LoadError.noPayload
        }
        let p = try JSONDecoder().decode(Payload.self, from: Data(html[open.upperBound..<close.lowerBound].utf8))

        func unpack<T>(_ name: String, _ text: String, zero: T) throws -> [T] {
            guard let data = Data(base64Encoded: text), data.count % MemoryLayout<T>.stride == 0 else {
                throw LoadError.badBlob(name)
            }
            // The export writes little-endian values; every iPhone is little-endian.
            var values = [T](repeating: zero, count: data.count / MemoryLayout<T>.stride)
            data.withUnsafeBytes { source in values.withUnsafeMutableBytes { $0.copyMemory(from: source) } }
            return values
        }
        // Validate locals first; self is assigned only once everything checks out.
        let offset = try unpack("offset", p.offset, zero: UInt32(0))
        let pre = try unpack("pre", p.pre, zero: UInt16(0))
        let weight = try unpack("weight", p.weight, zero: Float(0))
        let gain = try unpack("gain", p.gain, zero: Float(0))
        let theta = try unpack("theta", p.theta, zero: Float(0))
        let kcWeight = try unpack("kcWeight", p.kcWeight, zero: Float(0))
        let ornGlom = try unpack("ornGlom", p.ornGlom, zero: Int16(0))
        guard let kc = p.idx["KC"], let pn = p.idx["PN"], let orn = p.idx["ORN"] else {
            throw LoadError.inconsistent("missing neuron classes")
        }
        let n = p.n
        guard n > 0, offset.count == n + 1, Int(offset[n]) == p.edges, pre.count == p.edges,
              weight.count == p.edges, gain.count == n, theta.count == n,
              kcWeight.count == kc.count, ornGlom.count == orn.count,
              pre.allSatisfy({ Int($0) < n }), (kc + pn + orn).allSatisfy({ (0..<n).contains($0) }),
              zip(offset, offset.dropFirst()).allSatisfy({ $0 <= $1 }) else {
            throw LoadError.inconsistent("array lengths or indices")
        }
        // Python indexes glomeruli densely over the ORN-innervated set; -1 means none.
        let reached = Set(ornGlom.filter { $0 >= 0 })
        let glomerulusCount = reached.count
        guard glomerulusCount >= Self.glomeruliPerToken,
              reached == Set((0..<glomerulusCount).map { Int16($0) }) else {
            throw LoadError.inconsistent("glomerulus indices are not dense")
        }

        self.offset = offset; self.pre = pre; self.weight = weight; self.gain = gain
        self.theta = theta; self.kcWeight = kcWeight; self.ornGlom = ornGlom
        self.kc = kc; self.pn = pn; self.orn = orn
        self.glomerulusCount = glomerulusCount
        neuronCount = n; edgeCount = p.edges; packSHA256 = p.pack_sha256
        pnRef = p.pnRef; steps = p.steps; leak = p.leak; maxRate = p.maxRate; maxNorm = p.maxNorm
        fixtures = p.windows; fixtureChannels = p.channels
    }

    /// fly_nose.encoder.token_glomeruli for the token "uuid:<lowercase hyphenated UUID>".
    func glomeruli(forSession uuid: UUID) -> [Int] {
        glomeruli(forToken: "uuid:" + uuid.uuidString.lowercased())
    }

    func glomeruli(forToken token: String) -> [Int] {
        let digest = Array(SHA256.hash(data: Data(token.utf8)))
        var picked: [Int] = []
        var i = 0
        while i + 1 < digest.count {
            let g = (Int(digest[i]) << 8 | Int(digest[i + 1])) % glomerulusCount
            if !picked.contains(g) { picked.append(g) }
            if picked.count == Self.glomeruliPerToken { return picked }
            i += 2
        }
        preconditionFailure("SHA-256 digest exhausted") // unreachable with >= 3 glomeruli
    }

    /// The median used by engine.js and numpy for a list of integer RSSI samples.
    static func median(_ samples: [Int]) -> Double? {
        guard !samples.isEmpty else { return nil }
        let s = samples.sorted()
        return (Double(s[s.count / 2]) + Double(s[(s.count - 1) / 2])) / 2
    }

    /// One 16-step inference. `median` nil is an empty window: no ORN drive at all.
    /// Returns one activity bit per Kenyon cell.
    func infer(median: Double?, glomeruli: [Int]) -> [UInt8] {
        let n = neuronCount
        var drive = [Float](repeating: 0, count: n)
        if let median {
            let level = Float(min(1, max(0, (median + 100) / 50)))
            for k in 0..<orn.count where glomeruli.contains(Int(ornGlom[k])) {
                drive[orn[k]] = level
            }
        }
        var rates = drive
        var input = [Float](repeating: 0, count: n)
        offset.withUnsafeBufferPointer { offset in
        pre.withUnsafeBufferPointer { pre in
        weight.withUnsafeBufferPointer { weight in
            for _ in 0..<steps {
                var totalPN = 0.0
                for j in pn { totalPN += Double(rates[j]) }
                let norm = min(maxNorm, pnRef / max(totalPN, 1e-6))
                rates.withUnsafeBufferPointer { r in
                    for j in 0..<n {
                        var sum = 0.0
                        for e in Int(offset[j])..<Int(offset[j + 1]) {
                            sum += Double(weight[e]) * Double(r[Int(pre[e])])
                        }
                        input[j] = Float(sum)
                    }
                }
                for k in kc { input[k] = Float(Double(input[k]) * norm) }
                for j in 0..<n {
                    let scaled = Float(Double(input[j]) * Double(gain[j]))
                    let shifted = Float(Double(scaled) - Double(theta[j]))
                    let activation = max(0, min(maxRate, Double(shifted)))
                    rates[j] = Float((1 - leak) * Double(rates[j]) + leak * activation)
                }
                for k in orn { rates[k] = drive[k] } // ORNs stay clamped, as in the original.
            }
        }}}
        return kc.map { rates[$0] > 0 ? 1 : 0 }
    }

    /// Weighted KC overlap with the taught pattern: 0 when either side is silent.
    func similarity(_ active: [UInt8], taught: [UInt8]) -> Double {
        var overlap = 0.0, mass = 0.0, targetMass = 0.0
        for i in 0..<active.count {
            let w = Double(kcWeight[i])
            if active[i] != 0 { mass += w }
            if taught[i] != 0 { targetMass += w }
            if active[i] != 0 && taught[i] != 0 { overlap += w }
        }
        return mass > 0 && targetMass > 0 ? overlap / (mass * targetMass).squareRoot() : 0
    }

    struct ReferenceCheck {
        let fixtures: Int
        let bitMismatches: Int
        let maxScoreError: Double
        let channelsMatch: Bool
        let packMatches: Bool
        var passed: Bool {
            packMatches && channelsMatch && bitMismatches == 0 && maxScoreError <= 1e-5 && fixtures == 6
        }
    }

    /// Replays the six embedded fixtures exactly as engine.js does and compares every KC
    /// bit and score with the Python goldens. Also checks the SHA-256 token mapping
    /// against the two synthetic sessions the export mapped in Python.
    func referenceCheck() -> ReferenceCheck {
        let synthetic = ["target": "uuid:00000000-0000-4000-8000-000000000001",
                         "decoy": "uuid:00000000-0000-4000-8000-000000000002"]
        let channelsMatch = synthetic.allSatisfy { fixtureChannels[$0.key] == glomeruli(forToken: $0.value) }
        var taught: [UInt8] = []
        var mismatches = 0
        var maxError = 0.0
        for (i, fixture) in fixtures.enumerated() {
            let channels = fixture.session.flatMap { fixtureChannels[$0] } ?? []
            let active = infer(median: Self.median(fixture.rssi), glomeruli: channels)
            if i == 0 { taught = active }
            maxError = max(maxError, abs(similarity(active, taught: taught) - fixture.score))
            guard let packed = Data(base64Encoded: fixture.kcBits), packed.count * 8 >= active.count else {
                mismatches += active.count
                continue
            }
            for k in 0..<active.count where active[k] != (packed[k >> 3] >> (k % 8)) & 1 {
                mismatches += 1
            }
        }
        return ReferenceCheck(fixtures: fixtures.count, bitMismatches: mismatches, maxScoreError: maxError,
                              channelsMatch: channelsMatch, packMatches: packSHA256 == Self.expectedPackSHA256)
    }
}
