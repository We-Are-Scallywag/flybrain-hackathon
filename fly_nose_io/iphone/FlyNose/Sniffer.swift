import CoreBluetooth
import Combine
import UIKit

/// Opt-in scanner. No central manager exists until Start, and none survives Stop or
/// Bluetooth loss. A session and its taught pattern are kept through lock and background,
/// where iOS delivers fewer reports. Reports for sessions that were not enrolled are
/// filtered by CoreBluetooth and, if any arrive anyway, dropped without being stored.
/// Nothing is written to disk, logged or sent over a network.
@MainActor
final class Sniffer: NSObject, ObservableObject, @preconcurrency CBCentralManagerDelegate {
    static let windowLength: TimeInterval = 0.5
    /// Display-only cue level for the optional haptic. It is not a detection threshold.
    static let cueLevel = 0.5

    enum Phase { case idle, waitingForBluetooth, scanning }

    enum CircuitState {
        case notLoaded, loading
        case ready(Circuit, Circuit.ReferenceCheck)
        case failed(String)
    }

    @Published private(set) var phase: Phase = .idle
    @Published private(set) var status = "Enroll at least the target session, then tap Start."
    @Published private(set) var circuit: CircuitState = .notLoaded
    @Published private(set) var readings: [Slot: SlotReading] = [:]
    @Published private(set) var windowsClosed = 0
    @Published private(set) var lastInferenceMilliseconds: Double?
    @Published var hapticsEnabled = false

    private var manager: CBCentralManager?
    private var enrolled: [Slot: UUID] = [:]
    private var responder: Responder?
    private var clock: WindowClock?
    private var accumulator = WindowAccumulator()
    private var timer: Timer?
    private var lastCue: TimeInterval = 0
    /// The idle-timer setting found at Start, restored when the session ends.
    private var previousIdleTimer: Bool?
    private let haptic = UIImpactFeedbackGenerator(style: .medium)

    override init() {
        super.init()
        NotificationCenter.default.addObserver(
            self, selector: #selector(enteredForeground),
            name: UIScene.willEnterForegroundNotification, object: nil
        )
    }

    /// Loads the bundled circuit and replays the six Python fixtures once.
    func loadCircuit() {
        guard case .notLoaded = circuit else { return }
        circuit = .loading
        Task {
            circuit = await Task.detached(priority: .userInitiated) { () -> CircuitState in
                do {
                    let loaded = try Circuit.loadBundled()
                    return .ready(loaded, loaded.referenceCheck())
                } catch {
                    return .failed(String(describing: error))
                }
            }.value
        }
    }

    /// `decoy` may be nil: a single transmitter is enough for teaching and response.
    func start(target: UUID, decoy: UUID?) {
        guard phase == .idle, UIApplication.shared.applicationState == .active else { return }
        guard case .ready(let loaded, let check) = circuit, check.passed else {
            status = "The circuit reference check has not passed; scanning stays off."
            return
        }
        guard decoy != target else {
            status = "Target and decoy must be different sessions."
            return
        }
        enrolled = [.target: target]
        if let decoy { enrolled[.decoy] = decoy }
        responder = Responder(circuit: loaded, enrolled: enrolled)
        readings = enrolled.mapValues { _ in .unknown("Waiting for Bluetooth.") }
        windowsClosed = 0
        lastInferenceMilliseconds = nil
        // Keep the screen awake while scanning, as the advertiser does while advertising.
        previousIdleTimer = UIApplication.shared.isIdleTimerDisabled
        UIApplication.shared.isIdleTimerDisabled = true
        phase = .waitingForBluetooth
        status = "Waiting for Bluetooth permission and radio state."
        manager = CBCentralManager(delegate: self, queue: .main, options: [
            CBCentralManagerOptionShowPowerAlertKey: false
        ])
    }

    func stop() {
        endSession("Stopped. The taught pattern was discarded.")
    }

    /// A background scan ignores the duplicates option and reports each phone rarely.
    /// Ask again on return for the foreground duplicate stream and catch up the windows.
    @objc private func enteredForeground() {
        guard phase == .scanning, let manager, manager.state == .poweredOn else { return }
        scan(manager)
        closeWindows(at: ProcessInfo.processInfo.systemUptime)
    }

    private func endSession(_ message: String) {
        timer?.invalidate()
        timer = nil
        let retiring = manager
        manager = nil
        retiring?.delegate = nil
        if let retiring, retiring.state == .poweredOn { retiring.stopScan() }
        if let previousIdleTimer { UIApplication.shared.isIdleTimerDisabled = previousIdleTimer }
        previousIdleTimer = nil
        // A partially filled window is discarded, never reported as empty.
        responder = nil
        clock = nil
        accumulator = WindowAccumulator()
        enrolled = [:]
        readings = readings.mapValues { _ in .unknown("Session ended.") }
        phase = .idle
        status = message
    }

    private func beginScanning(_ central: CBCentralManager) {
        let now = ProcessInfo.processInfo.systemUptime
        let windows = WindowClock(start: now, length: Self.windowLength)
        clock = windows
        accumulator = WindowAccumulator()
        readings = enrolled.mapValues { _ in .unknown("First window is open.") }
        phase = .scanning
        status = "Scanning in \(Int(Self.windowLength * 1000)) ms windows."
        scan(central)
        scheduleClose(after: windows.end(of: 0) - now)
    }

    private func scan(_ central: CBCentralManager) {
        // Duplicates are needed for a per-window RSSI series; Apple allows them in the foreground.
        central.scanForPeripherals(withServices: enrolled.values.map { CBUUID(nsuuid: $0) },
                                   options: [CBCentralManagerScanOptionAllowDuplicatesKey: true])
    }

    private func scheduleClose(after delay: TimeInterval) {
        timer?.invalidate()
        timer = Timer.scheduledTimer(timeInterval: max(0, delay), target: self,
                                     selector: #selector(timerFired(_:)), userInfo: nil, repeats: false)
    }

    @objc private func timerFired(_ sender: Timer) {
        guard sender === timer, let manager, accepts(manager) else { return }
        timer = nil
        closeWindows(at: ProcessInfo.processInfo.systemUptime)
    }

    /// Packet timestamps are main-queue callback times. When the queue stalls, preserve
    /// buffered reports and advance directly across the intervening empty windows.
    private func closeWindows(at now: TimeInterval) {
        guard phase == .scanning, let clock, var responder else { return }
        let current = clock.index(at: now)
        for closed in accumulator.close(before: current) {
            let started = ProcessInfo.processInfo.systemUptime
            let result = responder.respond(window: closed.index, samples: closed.samples)
            if closed.index == current - 1 {
                lastInferenceMilliseconds = (ProcessInfo.processInfo.systemUptime - started) * 1000
                readings = result
                windowsClosed = current
                if UIApplication.shared.applicationState == .active,
                   clock.index(at: ProcessInfo.processInfo.systemUptime) == current {
                    cueIfNeeded(result[.target], at: now)
                }
            }
        }
        self.responder = responder
        scheduleClose(after: clock.end(of: accumulator.index) - ProcessInfo.processInfo.systemUptime)
    }

    private func cueIfNeeded(_ reading: SlotReading?, at now: TimeInterval) {
        guard hapticsEnabled, case .response(_, _, _, _, let s)? = reading,
              s >= Self.cueLevel, now - lastCue >= 2 else { return }
        lastCue = now
        haptic.impactOccurred(intensity: CGFloat(min(1, max(0, s))))
    }

    private func accepts(_ sender: CBCentralManager) -> Bool {
        sender === manager
    }

    func centralManagerDidUpdateState(_ central: CBCentralManager) {
        guard accepts(central) else { return }
        switch central.state {
        case .poweredOn:
            if phase == .waitingForBluetooth { beginScanning(central) }
        case .unknown:
            if phase != .waitingForBluetooth {
                endSession("Bluetooth became unavailable. Start a new session when ready.")
            }
        case .resetting:
            endSession("Bluetooth is resetting. Start a new session when ready.")
        case .poweredOff:
            endSession("Bluetooth is off. Turn it on in Settings, then tap Start.")
        case .unauthorized:
            endSession("Bluetooth access is unavailable. Check Settings → Privacy & Security → Bluetooth.")
        case .unsupported:
            endSession("This device does not support Bluetooth scanning.")
        @unknown default:
            endSession("Bluetooth is unavailable.")
        }
    }

    func centralManager(_ central: CBCentralManager, didDiscover peripheral: CBPeripheral,
                        advertisementData: [String: Any], rssi RSSI: NSNumber) {
        guard accepts(central), phase == .scanning, let clock else { return }
        // Only the primary advertised service list counts, as on the XIAO scanner.
        let services = (advertisementData[CBAdvertisementDataServiceUUIDsKey] as? [CBUUID]) ?? []
        let uuids = services.compactMap { UUID(uuidString: $0.uuidString) }
        guard let slot = Enrollment.slot(for: uuids, enrolled: enrolled),
              let rssi = Enrollment.usableRSSI(RSSI.intValue) else { return }
        // A report processed after its window's end but before the timer fired belongs to
        // the window that is now open; close overdue windows first.
        let received = ProcessInfo.processInfo.systemUptime
        if clock.index(at: received) > accumulator.index {
            closeWindows(at: received)
        }
        accumulator.add(rssi, to: slot)
    }
}
