// Command-line check of the app's pure Swift (no UIKit or CoreBluetooth) against the Python
// goldens. On a Mac, from fly_nose_io/iphone:
//
//   swiftc -O -parse-as-library FlyNose/Circuit.swift FlyNose/Observation.swift \
//     tests/CircuitCheck.swift tests/ObservationCheck.swift -o "$TMPDIR/circuit-check"
//   "$TMPDIR/circuit-check" ../../docs/research/fly-nose-phone/fly-nose-phone.html tests/live_vectors.json
import Foundation

struct Vectors: Decodable {
    struct Window: Decodable {
        let name: String
        let slot: String?
        let rssi: [Int]
        let score: Double
        let activeKCs: Int
        let kcBits: String
    }
    struct Pair: Decodable {
        let target: String
        let decoy: String
        let channels: [String: [Int]]
        let windows: [Window]
    }
    let pack_sha256: String
    let glomeruli: Int
    let pairs: [Pair]
}

@main
struct CircuitCheck {
    static var failures = 0

    static func check(_ ok: Bool, _ what: @autoclosure () -> String) {
        if !ok { failures += 1; print("FAIL", what()) }
    }

    static func main() throws {
        let args = CommandLine.arguments
        guard args.count == 3 else {
            print("usage: circuit-check fly-nose-phone.html live_vectors.json")
            exit(2)
        }
        let html = String(decoding: try Data(contentsOf: URL(fileURLWithPath: args[1])), as: UTF8.self)
        let vectors = try JSONDecoder().decode(Vectors.self, from: Data(contentsOf: URL(fileURLWithPath: args[2])))

        let clock = Date()
        let circuit = try Circuit(html: html)
        let reference = circuit.referenceCheck()
        print("embedded fixtures: \(reference.fixtures), KC mismatches \(reference.bitMismatches), max score error \(reference.maxScoreError), token map \(reference.channelsMatch), pack \(reference.packMatches)")
        check(reference.passed, "embedded reference check")
        check(circuit.glomerulusCount == vectors.glomeruli, "glomerulus count")
        check(circuit.packSHA256 == vectors.pack_sha256, "vector pack")

        // Enrollment and packet selection.
        let a = vectors.pairs[0].target, b = vectors.pairs[0].decoy
        check(Enrollment.parse("  \(a.uppercased())\n")?.uuidString.lowercased() == a, "parse normalizes")
        check(Enrollment.parse("00000000-0000-0000-0000-000000000000") == nil, "parse rejects nil UUID")
        check(Enrollment.parse(a.replacingOccurrences(of: "-", with: "")) == nil, "parse rejects unhyphenated")
        let ua = UUID(uuidString: a)!, ub = UUID(uuidString: b)!, other = UUID()
        let enrolled: [Slot: UUID] = [.target: ua, .decoy: ub]
        check(Enrollment.slot(for: [other, ua], enrolled: enrolled) == .target, "target selected")
        check(Enrollment.slot(for: [ub], enrolled: enrolled) == .decoy, "decoy selected")
        check(Enrollment.slot(for: [other], enrolled: enrolled) == nil, "unenrolled dropped")
        check(Enrollment.slot(for: [ua, ub], enrolled: enrolled) == nil, "ambiguous dropped")
        check(Enrollment.slot(for: [ub], enrolled: [.target: ua]) == nil, "unenrolled decoy dropped")
        check(Enrollment.usableRSSI(127) == nil && Enrollment.usableRSSI(-70) == -70, "RSSI 127 dropped")

        // Window arithmetic.
        let windows = WindowClock(start: 100, length: 0.5)
        check(windows.index(at: 100) == 0 && windows.index(at: 100.499) == 0 && windows.index(at: 100.5) == 1, "half-open windows")
        check(windows.end(of: 2) == 101.5, "window end")
        var acc = WindowAccumulator()
        acc.add(-60, to: .target)
        let first = acc.close(before: 1)
        let second = acc.close(before: 2)
        check(first.count == 1 && first.first?.index == 0, "first closed index: \(first)")
        check(first.first?.samples[.target] == [-60], "first window retains reports: \(first)")
        check(second.count == 1 && second.first?.index == 1, "next closed index: \(second)")
        check(second.first?.samples.isEmpty == true, "next window has no reports: \(second)")
        check(Circuit.median([-78, -76, -77]) == -77 && Circuit.median([-60, -61, -59, -58]) == -59.5 && Circuit.median([]) == nil, "median")

        checkObservationHistories(circuit: circuit, vectors: vectors)

        // Real-format session UUIDs against Python, through the app's Responder.
        var count = 0
        var liveBitMismatches = 0
        var maxLiveScoreError = 0.0
        for (p, pair) in vectors.pairs.enumerated() {
            let t = UUID(uuidString: pair.target)!, d = UUID(uuidString: pair.decoy)!
            check(circuit.glomeruli(forSession: t) == pair.channels["target"], "pair \(p) target map")
            check(circuit.glomeruli(forSession: d) == pair.channels["decoy"], "pair \(p) decoy map")
            var early = Responder(circuit: circuit, enrolled: [.target: t, .decoy: d])
            let pre = early.respond(window: 0, samples: [.decoy: [-60]])
            if case .unknown = pre[.target], case .unknown = pre[.decoy] {} else { check(false, "pair \(p) unknown before teaching") }

            var responder = Responder(circuit: circuit, enrolled: [.target: t, .decoy: d])
            let weak = responder.respond(window: 0, samples: [.target: [-112, -106], .decoy: [-60]])
            if case .unknown = weak[.target], case .unknown = weak[.decoy] {} else {
                check(false, "pair \(p) silent target cannot teach or score a decoy")
            }
            check(responder.taught == nil, "pair \(p) still waiting after weak target")
            for (i, w) in pair.windows.enumerated() {
                var samples: [Slot: [Int]] = [:]
                if w.slot == "target" { samples[.target] = w.rssi }
                if w.slot == "decoy" { samples[.decoy] = w.rssi }
                let out = responder.respond(window: i + 1, samples: samples)
                let slot: Slot = w.slot == "decoy" ? .decoy : .target
                let reading = out[slot]
                let scoreError = abs((reading?.similarity ?? -1) - w.score)
                maxLiveScoreError = max(maxLiveScoreError, scoreError)
                check(scoreError <= 1e-5, "pair \(p) \(w.name) score \(String(describing: reading)) vs \(w.score)")
                switch (i, w.slot, reading) {
                case (0, _, .teaching(_, _, _, let k)?): check(k == w.activeKCs, "pair \(p) teach KCs")
                case (_, nil, .empty?): break
                case (_, _?, .response(_, let n, _, let k, _)?): check(n == w.rssi.count && k == w.activeKCs, "pair \(p) \(w.name) KCs")
                default: check(false, "pair \(p) \(w.name) reading kind \(String(describing: reading))")
                }
                // Bit-level comparison with the same inference.
                let bits = circuit.infer(median: Circuit.median(w.rssi), glomeruli: circuit.glomeruli(forSession: slot == .target ? t : d))
                let packed = [UInt8](Data(base64Encoded: w.kcBits)!)
                let mismatches = bits.indices.filter { bits[$0] != (packed[$0 >> 3] >> ($0 % 8)) & 1 }.count
                liveBitMismatches += mismatches
                check(mismatches == 0, "pair \(p) \(w.name) \(mismatches) KC mismatches")
                count += 1
            }
            let preview = PairPreview(circuit: circuit, target: t, decoy: d)
            check(abs(preview.heldOutTarget - pair.windows[1].score) <= 1e-5, "pair \(p) preview held-out")
            check(abs((preview.decoy ?? -1) - pair.windows[2].score) <= 1e-5, "pair \(p) preview decoy")
        }
        print("live KC mismatches \(liveBitMismatches) / \(count * circuit.kcCount); max score error \(maxLiveScoreError)")
        print("\(vectors.pairs.count) pairs, \(count) windows; failures \(failures); \(String(format: "%.2f", Date().timeIntervalSince(clock))) s")
        exit(failures == 0 ? 0 : 1)
    }
}
