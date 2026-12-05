import SwiftUI

/// Opt-in scanner screen. Leaving it ends the scanning session; lock and background do not.
struct ScannerView: View {
    @ObservedObject var sniffer: Sniffer
    @State private var targetText = ""
    @State private var decoyText = ""

    private var target: UUID? { Enrollment.parse(targetText) }
    private var decoy: UUID? { Enrollment.parse(decoyText) }
    private var decoyValid: Bool { decoyText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || decoy != nil }

    var body: some View {
        Form {
            Section("Circuit") { circuitStatus }

            Section {
                uuidField("Target session UUID", text: $targetText, valid: target != nil || targetText.isEmpty)
                uuidField("Decoy session UUID (optional)", text: $decoyText, valid: decoyValid)
            } header: {
                Text("Enrollment")
            } footer: {
                Text("Paste the UUIDs shown by the advertising phones. Only these sessions are counted; every other broadcast is ignored and not stored. A UUID selects a broadcast but proves nothing about who sent it.")
            }
            .disabled(sniffer.phase != .idle)

            if let preview { previewSection(preview) }

            Section("Session") {
                Text(sniffer.status)
                if sniffer.phase == .idle {
                    Button("Start") {
                        if let target { sniffer.start(target: target, decoy: decoy) }
                    }
                    .disabled(!canStart)
                } else {
                    Button("Stop", role: .destructive) { sniffer.stop() }
                }
                Toggle("Haptic cue at similarity ≥ \(Sniffer.cueLevel, specifier: "%.1f")", isOn: $sniffer.hapticsEnabled)
            }

            if !sniffer.readings.isEmpty {
                Section {
                    ForEach(Slot.allCases) { slot in
                        if let reading = sniffer.readings[slot] {
                            ReadingRow(slot: slot, reading: reading)
                        }
                    }
                } header: {
                    Text("Response · window \(sniffer.windowsClosed)")
                } footer: {
                    Text(footer)
                }
            }
        }
        .navigationTitle("Circuit scanner")
        .onAppear { sniffer.loadCircuit() }
        .onDisappear { if sniffer.phase != .idle { sniffer.stop() } }
    }

    private var preview: PairPreview? {
        // Shown only before Start, so it never competes with live windows for the main queue.
        guard sniffer.phase == .idle, case .ready(let circuit, let check) = sniffer.circuit, check.passed, let target,
              decoyValid, decoy != target else { return nil }
        return PairPreview(circuit: circuit, target: target, decoy: decoy)
    }

    private func previewSection(_ p: PairPreview) -> some View {
        Section {
            Text(String(format: "Target taught at %.0f, heard at %.0f dBm: %.3f", PairPreview.teachRSSI, PairPreview.testRSSI, p.heldOutTarget))
            if let d = p.decoy {
                Text(String(format: "Decoy at %.0f dBm: %.3f · shared glomeruli: %d", PairPreview.testRSSI, d, p.sharedGlomeruli))
            }
            if p.weak {
                Text("This pair separates poorly in the preview. Keep this enrollment for the trial and record the observed response.")
                    .foregroundStyle(.orange)
            }
        } header: {
            Text("Pair preview (synthetic)")
        } footer: {
            Text("Computed from fixed RSSI levels before scanning, without radio data. The live response below is what the circuit computes from received reports.")
        }
        .font(.footnote.monospacedDigit())
    }

    private var canStart: Bool {
        guard case .ready(_, let check) = sniffer.circuit, check.passed, let target, decoyValid else { return false }
        return decoy != target
    }

    private var footer: String {
        var text = "Each \(Int(Sniffer.windowLength * 1000)) ms window presents each enrolled session to the circuit separately. The first target window with active Kenyon cells teaches the pattern. Similarity is the weighted overlap with that pattern."
        if let ms = sniffer.lastInferenceMilliseconds {
            text += String(format: " Last window's inference took %.1f ms on this phone.", ms)
        }
        return text
    }

    @ViewBuilder private var circuitStatus: some View {
        switch sniffer.circuit {
        case .notLoaded, .loading:
            HStack { ProgressView(); Text("Loading weights and replaying the reference fixtures…") }
        case .failed(let message):
            Text("Circuit unavailable: \(message)").foregroundStyle(.red)
        case .ready(let circuit, let check):
            VStack(alignment: .leading, spacing: 4) {
                Text("\(circuit.neuronCount.formatted()) neurons · \(circuit.edgeCount.formatted()) connections · \(circuit.kcCount.formatted()) KCs")
                if check.passed {
                    Text("Reference check passed: all KC bits of \(check.fixtures) Python fixtures matched; max score error \(check.maxScoreError, format: .number.notation(.scientific).precision(.significantDigits(2))).")
                        .font(.footnote).foregroundStyle(.secondary)
                } else {
                    Text("Reference check failed (\(check.bitMismatches) KC mismatches, pack \(check.packMatches ? "ok" : "changed"), token map \(check.channelsMatch ? "ok" : "wrong")). Scanning is disabled.")
                        .font(.footnote).foregroundStyle(.red)
                }
            }
        }
    }

    private func uuidField(_ title: String, text: Binding<String>, valid: Bool) -> some View {
        TextField(title, text: text)
            .font(.body.monospaced())
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
            .foregroundStyle(valid ? Color.primary : Color.red)
    }
}

private struct ReadingRow: View {
    let slot: Slot
    let reading: SlotReading

    var body: some View {
        HStack(spacing: 14) {
            // Bounded visual feedback: opacity and fill track similarity in [0, 1].
            let level = min(1, max(0, reading.similarity ?? 0))
            ZStack {
                Circle().stroke(Color.secondary.opacity(0.4), lineWidth: 2)
                Circle().fill(Color.green.opacity(0.15 + 0.85 * level)).scaleEffect(0.25 + 0.75 * level)
            }
            .frame(width: 56, height: 56)
            .animation(.easeOut(duration: 0.2), value: level)
            .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: 2) {
                Text(slot.label).font(.headline)
                Text(headline).font(.title3.monospacedDigit())
                Text(detail).font(.footnote).foregroundStyle(.secondary)
            }
        }
        .padding(.vertical, 4)
    }

    private var headline: String {
        switch reading {
        case .unknown: return "Unknown"
        case .empty: return "Empty · 0.000"
        case .teaching: return "Taught · 1.000"
        case .response(_, _, _, _, let s): return String(format: "Similarity %.3f", s)
        }
    }

    private var detail: String {
        switch reading {
        case .unknown(let why): return why
        case .empty(let w): return "Window \(w + 1): no reports. The circuit ran on an empty input."
        case .teaching(let w, let n, let m, let k):
            return String(format: "Window %d: %d reports, median %.1f dBm, %d active KCs. In-sample.", w + 1, n, m, k)
        case .response(let w, let n, let m, let k, _):
            return String(format: "Window %d: %d reports, median %.1f dBm, %d active KCs.", w + 1, n, m, k)
        }
    }
}
