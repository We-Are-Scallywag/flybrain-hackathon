import Foundation

/// One of at most two explicitly enrolled sessions. Packets carry only a slot and an RSSI;
/// nothing about the sender (address, name, peripheral identifier) is kept.
enum Slot: Int, CaseIterable, Identifiable {
    case target, decoy
    var id: Int { rawValue }
    var label: String { self == .target ? "Target" : "Decoy" }
}

enum Enrollment {
    /// Accepts the advertiser's lowercase, hyphenated text (any case, surrounding space
    /// trimmed). Rejects the nil UUID. A UUID only selects broadcasts; it authenticates nothing.
    static func parse(_ text: String) -> UUID? {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard trimmed.count == 36, let uuid = UUID(uuidString: trimmed),
              uuid != UUID(uuid: (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)) else { return nil }
        return uuid
    }

    /// Maps the service UUIDs in one advertisement to an enrolled slot. A report naming no
    /// enrolled session, or naming both, yields nil and must be dropped unrecorded.
    static func slot(for services: [UUID], enrolled: [Slot: UUID]) -> Slot? {
        let hits = Set(services.compactMap { uuid in enrolled.first(where: { $0.value == uuid })?.key })
        return hits.count == 1 ? hits.first : nil
    }

    /// RSSI 127 is CoreBluetooth's "unavailable". Anything outside a radio-plausible range
    /// is dropped rather than clamped.
    static func usableRSSI(_ value: Int) -> Int? {
        (-127...20).contains(value) ? value : nil
    }
}

/// Fixed-length observation windows on a monotonic clock, starting when scanning starts.
/// Window k covers [start + k·length, start + (k+1)·length). Packets are stamped when the
/// delegate callback runs, not when the radio received them.
struct WindowClock {
    let start: TimeInterval
    let length: TimeInterval

    func index(at time: TimeInterval) -> Int {
        Int(((time - start) / length).rounded(.down))
    }

    func end(of index: Int) -> TimeInterval {
        start + Double(index + 1) * length
    }
}

/// Collects RSSI samples for the currently open window only.
struct WindowAccumulator {
    private(set) var index = 0
    private(set) var samples: [Slot: [Int]] = [:]

    mutating func add(_ rssi: Int, to slot: Slot) {
        samples[slot, default: []].append(rssi)
    }

    /// Before a callback can add any new samples, every intervening window is empty.
    /// Only the buffered window can teach, and only the latest completed window is displayed.
    mutating func close(before openIndex: Int) -> [(index: Int, samples: [Slot: [Int]])] {
        guard openIndex > index else { return [] }
        let buffered = (index: index, samples: samples)
        index = openIndex
        samples = [:]
        let latest = openIndex - 1
        if latest == buffered.index { return [buffered] }
        if buffered.samples.isEmpty { return [(latest, [:])] }
        return [buffered, (latest, [:])]
    }
}

/// What the scanner can say about one slot after a window closes.
enum SlotReading: Equatable {
    /// No completed window, scanning interrupted, or no taught pattern to compare with.
    case unknown(String)
    /// The window completed with zero accepted reports. The circuit still ran on an empty
    /// input, which yields no KC activity and similarity 0, as in the "Missing packets" fixture.
    case empty(window: Int)
    /// The first target window with active Kenyon cells. Its similarity is 1 in-sample.
    case teaching(window: Int, packets: Int, medianRSSI: Double, activeKCs: Int)
    /// A computed circuit response compared with the taught pattern.
    case response(window: Int, packets: Int, medianRSSI: Double, activeKCs: Int, similarity: Double)

    var similarity: Double? {
        switch self {
        case .unknown: return nil
        case .empty: return 0
        case .teaching: return 1
        case .response(_, _, _, _, let s): return s
        }
    }
}

/// One circuit session: one taught target pattern, discarded when the session ends.
struct Responder {
    let circuit: Circuit
    let channels: [Slot: [Int]]
    private(set) var taught: [UInt8]?

    init(circuit: Circuit, enrolled: [Slot: UUID]) {
        self.circuit = circuit
        channels = enrolled.mapValues { circuit.glomeruli(forSession: $0) }
    }

    /// Presents each enrolled session to the circuit separately, target first. The first
    /// target window with active Kenyon cells teaches the pattern.
    mutating func respond(window: Int, samples: [Slot: [Int]]) -> [Slot: SlotReading] {
        var out: [Slot: SlotReading] = [:]
        for slot in Slot.allCases {
            guard let glomeruli = channels[slot] else { continue }
            let rssi = samples[slot] ?? []
            let median = Circuit.median(rssi)
            let active = circuit.infer(median: median, glomeruli: glomeruli)
            let count = active.reduce(0) { $0 + Int($1) }
            if slot == .target, taught == nil, let median {
                guard count > 0 else {
                    out[slot] = .unknown("Target heard. Waiting for active Kenyon cells to teach.")
                    continue
                }
                taught = active
                out[slot] = .teaching(window: window, packets: rssi.count, medianRSSI: median, activeKCs: count)
            } else if let taught {
                let similarity = circuit.similarity(active, taught: taught)
                if let median {
                    out[slot] = .response(window: window, packets: rssi.count, medianRSSI: median,
                                          activeKCs: count, similarity: similarity)
                } else {
                    out[slot] = .empty(window: window)
                }
            } else {
                out[slot] = .unknown(median == nil
                    ? "No target reports yet; waiting to teach."
                    : "Reports seen, but the target is not taught yet.")
            }
        }
        return out
    }
}

/// A synthetic, pre-start preview of how the circuit separates the enrolled sessions. It
/// replays the export's fixed RSSI levels (teach at -68 dBm, test at -77 dBm) through the
/// same inference. Keep the assigned pair and report its live result, including poor separation.
struct PairPreview: Equatable {
    static let teachRSSI = -68.0
    static let testRSSI = -77.0

    let heldOutTarget: Double
    let decoy: Double?
    let sharedGlomeruli: Int

    init(circuit: Circuit, target: UUID, decoy: UUID?) {
        let t = circuit.glomeruli(forSession: target)
        let taught = circuit.infer(median: Self.teachRSSI, glomeruli: t)
        heldOutTarget = circuit.similarity(circuit.infer(median: Self.testRSSI, glomeruli: t), taught: taught)
        if let decoy {
            let d = circuit.glomeruli(forSession: decoy)
            self.decoy = circuit.similarity(circuit.infer(median: Self.testRSSI, glomeruli: d), taught: taught)
            sharedGlomeruli = Set(t).intersection(d).count
        } else {
            self.decoy = nil
            sharedGlomeruli = 0
        }
    }

    /// True when the assigned pair separates poorly at these fixed synthetic levels.
    var weak: Bool {
        heldOutTarget < 0.3 || sharedGlomeruli > 0 || (decoy.map { $0 >= heldOutTarget - 0.2 } ?? false)
    }
}
