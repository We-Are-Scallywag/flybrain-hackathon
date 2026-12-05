// Bounded model check of the native observation core; no Apple SDK types here.
import Foundation

private enum Event: String, CaseIterable {
    case empty, weakTarget, decoyOnly, validTarget, targetAndDecoy, strongDecoy
    case foreignReports, restart, stalledTeach
}

private struct TestSession {
    let pairIndex: Int
    let enrollment: [Slot: UUID]
    var responder: Responder
    var accumulator = WindowAccumulator()

    init(circuit: Circuit, pair: Vectors.Pair, index: Int, dual: Bool) {
        pairIndex = index
        let target = UUID(uuidString: pair.target)!
        enrollment = dual ? [.target: target, .decoy: UUID(uuidString: pair.decoy)!] : [.target: target]
        responder = Responder(circuit: circuit, enrolled: enrollment)
    }

    mutating func deliver(_ service: UUID, _ samples: [Int]) {
        guard let slot = Enrollment.slot(for: [service], enrolled: enrollment) else { return }
        for value in samples {
            if let rssi = Enrollment.usableRSSI(value) { accumulator.add(rssi, to: slot) }
        }
    }
}

// An independent specification expressed in reading kinds and Python fixture values.
// Every viable teaching event uses the same target samples. All expected bit masks
// and post-teaching decoy scores therefore come from Python, without Swift inference.
private enum ExpectedReading {
    case unknown, empty, teach, repeatedTarget, weakTarget, equalDecoy, strongDecoy

    func matches(_ actual: SlotReading?, window: Int, pair: Vectors.Pair) -> Bool {
        switch (self, actual) {
        case (.unknown, .unknown?): return true
        case (.empty, .empty(let w)?): return w == window
        case (.teach, .teaching(let w, let n, let median, let cells)?):
            return w == window && n == 3 && median == -68 && cells == pair.windows[0].activeKCs
        case (.weakTarget, .response(let w, let n, let median, let cells, let score)?):
            return w == window && n == 2 && median == -109 && cells == 0 && score == 0
        case (_, .response(let w, let n, let median, let cells, let score)?):
            let fixture: Vectors.Window
            let medianExpected: Double
            switch self {
            case .repeatedTarget: fixture = pair.windows[0]; medianExpected = -68
            case .equalDecoy: fixture = pair.windows[2]; medianExpected = -77
            case .strongDecoy: fixture = pair.windows[3]; medianExpected = -55
            default: return false
            }
            return w == window && n == fixture.rssi.count && median == medianExpected &&
                   cells == fixture.activeKCs && abs(score - fixture.score) <= 1e-5
        default: return false
        }
    }
}

private struct Specification {
    var pairIndex = 0
    var taught = false
    var openWindow = 0

    mutating func advance(_ event: Event) -> (target: ExpectedReading, decoy: ExpectedReading)? {
        if event == .restart {
            pairIndex = 1 - pairIndex
            taught = false
            openWindow = 0
            return nil
        }
        let previouslyTaught = taught
        if event == .validTarget || event == .targetAndDecoy || event == .stalledTeach { taught = true }
        openWindow += event == .stalledTeach ? 6 : 1
        guard taught else { return (.unknown, .unknown) }
        switch event {
        case .empty, .foreignReports, .stalledTeach: return (.empty, .empty)
        case .weakTarget: return (.weakTarget, .empty)
        case .decoyOnly: return (.empty, .equalDecoy)
        case .strongDecoy: return (.empty, .strongDecoy)
        case .validTarget: return (previouslyTaught ? .repeatedTarget : .teach, .empty)
        case .targetAndDecoy: return (previouslyTaught ? .repeatedTarget : .teach, .equalDecoy)
        case .restart: preconditionFailure()
        }
    }
}

extension CircuitCheck {
    static func checkObservationHistories(circuit: Circuit, vectors: Vectors) {
        let pairs = Array(vectors.pairs.prefix(2))
        let learnedMasks = pairs.map { pair in
            let packed = Array(Data(base64Encoded: pair.windows[0].kcBits)!)
            return (0..<circuit.kcCount).map { (packed[$0 >> 3] >> ($0 % 8)) & 1 }
        }

        // Compare the implementation with the explicit transition specification at each
        // prefix. Sharing a prefix avoids re-running its inference on every leaf.
        var transitions = 0, histories = 0
        func visit(_ session: TestSession, _ reference: Specification, _ history: [Event], dual: Bool) {
            if history.count == 4 { histories += 1; return }
            for event in Event.allCases {
                var state = session, spec = reference
                let next = history + [event]
                let pair = pairs[state.pairIndex]
                let expected = spec.advance(event)
                let target = UUID(uuidString: pair.target)!, decoy = UUID(uuidString: pair.decoy)!
                let otherTarget = UUID(uuidString: pairs[1 - state.pairIndex].target)!
                let before = state.accumulator.index
                switch event {
                case .empty: break
                case .validTarget, .stalledTeach: state.deliver(target, pair.windows[0].rssi)
                case .weakTarget: state.deliver(target, [-112, -106])
                case .decoyOnly: state.deliver(decoy, pair.windows[2].rssi)
                case .strongDecoy: state.deliver(decoy, pair.windows[3].rssi)
                case .targetAndDecoy:
                    state.deliver(decoy, pair.windows[2].rssi)
                    state.deliver(target, pair.windows[0].rssi)
                case .foreignReports:
                    state.deliver(otherTarget, [-42])
                    state.deliver(target, [127])
                case .restart:
                    state = TestSession(circuit: circuit, pair: pairs[1 - state.pairIndex],
                                        index: 1 - state.pairIndex, dual: dual)
                }

                if let expected {
                    let open = before + (event == .stalledTeach ? 6 : 1)
                    let closed = state.accumulator.close(before: open)
                    check(closed.count <= 2, "at most two completed windows per catch-up")
                    var latest: [Slot: SlotReading] = [:]
                    for w in closed { latest = state.responder.respond(window: w.index, samples: w.samples) }
                    let last = spec.openWindow - 1
                    check(expected.target.matches(latest[.target], window: last, pair: pair), "target \(next)")
                    check(dual ? expected.decoy.matches(latest[.decoy], window: last, pair: pair)
                               : latest[.decoy] == nil, "decoy \(next)")
                }
                check(state.accumulator.index == spec.openWindow && state.pairIndex == spec.pairIndex,
                      "session / window index \(next)")
                check(state.responder.taught == (spec.taught ? learnedMasks[spec.pairIndex] : nil),
                      "stored teaching mask \(next)")
                transitions += 1
                visit(state, spec, next, dual: dual)
            }
        }
        for dual in [false, true] {
            visit(TestSession(circuit: circuit, pair: pairs[0], index: 0, dual: dual),
                  Specification(), [], dual: dual)
        }
        check(histories == 13122 && transitions == 14760, "complete depth-four enumeration")

        // Compare the coalesced window selection with a simple step-by-step timeline,
        // including callbacks in the current or a previous index. No inference is needed here.
        var clockCases = 0
        for old in 0...4 {
            for new in 0...8 {
                for samples in [[Int](), [-61], [-112, -106]] {
                    var acc = WindowAccumulator()
                    _ = acc.close(before: old)
                    for rssi in samples { acc.add(rssi, to: .target) }
                    let output = acc.close(before: new)
                    let expected = (old..<max(old, new)).filter { $0 == new - 1 || ($0 == old && !samples.isEmpty) }
                    check(output.map(\.index) == expected, "coalesced indices \(old) \(new)")
                    for w in output {
                        check((w.samples[.target] ?? []) == (w.index == old ? samples : []), "preserved samples")
                    }
                    check(acc.index == max(old, new), "no rewind")
                    check((acc.samples[.target] ?? []) == (old >= new ? samples : []), "no loss or reuse")
                    clockCases += 1
                }
            }
        }
        var stalled = WindowAccumulator()
        stalled.add(-68, to: .target)
        check(stalled.close(before: 1_000_000).map(\.index) == [0, 999_999], "million-window backlog")
        print("finite slice: \(histories) length-four histories, \(transitions) transitions, " +
              "\(clockCases) clock cases plus one million-window jump")
    }
}
