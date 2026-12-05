import CoreBluetooth
import Combine
import UIKit

// The UI, scene notifications and peripheral delegate all run on the main queue.
@MainActor
final class Advertiser: NSObject, ObservableObject, @preconcurrency CBPeripheralManagerDelegate {
    enum Phase {
        case idle, waitingForBluetooth, addingService, starting, advertising
    }

    /// The only value this app stores. It holds the service UUID text and nothing else.
    private static let storageKey = "serviceUUID"

    @Published private(set) var phase: Phase = .idle
    /// Created once on first launch, then reused by every Start until Refresh UUID is confirmed.
    @Published private(set) var sessionID: String
    @Published private(set) var status = "Ready to start."
    private var manager: CBPeripheralManager?

    override init() {
        sessionID = Self.storedID() ?? Self.storeNewID()
        super.init()
        NotificationCenter.default.addObserver(
            self, selector: #selector(enteredForeground),
            name: UIScene.willEnterForegroundNotification, object: nil
        )
    }

    private static func storedID() -> String? {
        guard let text = UserDefaults.standard.string(forKey: storageKey),
              let parsed = UUID(uuidString: text) else { return nil }
        return parsed.uuidString.lowercased()
    }

    private static func storeNewID() -> String {
        let id = UUID().uuidString.lowercased()
        UserDefaults.standard.set(id, forKey: storageKey)
        return id
    }

    func start() {
        guard phase == .idle, UIApplication.shared.applicationState == .active else { return }
        phase = .waitingForBluetooth
        status = "Waiting for Bluetooth permission and radio state."
        manager = CBPeripheralManager(delegate: self, queue: .main, options: [
            CBPeripheralManagerOptionShowPowerAlertKey: false
        ])
    }

    func stop() {
        endSession("Stopped.")
    }

    /// Replaces the stored UUID. Receivers enrolled on the old one must be enrolled again.
    func refreshUUID() {
        let wasRunning = phase != .idle
        if wasRunning { endSession("Stopped to change the UUID.") }
        sessionID = Self.storeNewID()
        if wasRunning { start() }
    }

    /// In the background iOS advertises the service UUID only in Apple's overflow area.
    /// Ask again on return so the UUID is back in the ordinary advertisement, and let
    /// `peripheralManagerDidStartAdvertising` confirm it before the status says so.
    @objc private func enteredForeground() {
        guard let manager, manager.state == .poweredOn,
              phase == .starting || phase == .advertising else { return }
        manager.stopAdvertising()
        phase = .starting
        status = "Restarting advertising."
        manager.startAdvertising([CBAdvertisementDataServiceUUIDsKey: [CBUUID(string: sessionID)]])
    }

    private func endSession(_ message: String) {
        let retiring = manager
        manager = nil
        retiring?.delegate = nil
        if let retiring, retiring.state == .poweredOn {
            // Cancel even before didStartAdvertising arrives.
            retiring.stopAdvertising()
            retiring.removeAllServices()
        }
        phase = .idle
        status = message
    }

    private func accepts(_ sender: CBPeripheralManager) -> Bool {
        sender === manager
    }

    func peripheralManagerDidUpdateState(_ peripheral: CBPeripheralManager) {
        guard accepts(peripheral) else { return }
        switch peripheral.state {
        case .poweredOn:
            guard phase == .waitingForBluetooth else { return }
            phase = .addingService
            status = "Publishing the session service."
            let service = CBMutableService(type: CBUUID(string: sessionID), primary: true)
            // A static, read-only protocol version. Only the service UUID is advertised.
            service.characteristics = [CBMutableCharacteristic(
                type: CBUUID(string: "06611DC4-68A4-4C99-AAB6-68E5DC24E4C0"),
                properties: .read, value: Data([1]), permissions: .readable
            )]
            peripheral.add(service)
        case .unknown:
            if phase != .waitingForBluetooth {
                endSession("Bluetooth became unavailable. Tap Start when ready.")
            }
        case .resetting:
            endSession("Bluetooth is resetting. Tap Start when ready.")
        case .poweredOff:
            endSession("Bluetooth is off. Turn it on in Settings, then tap Start.")
        case .unauthorized:
            endSession("Bluetooth access is unavailable. Check Settings → Privacy & Security → Bluetooth.")
        case .unsupported:
            endSession("This device does not support Bluetooth peripheral advertising.")
        @unknown default:
            endSession("Bluetooth is unavailable.")
        }
    }

    func peripheralManager(_ peripheral: CBPeripheralManager, didAdd service: CBService,
                           error: Error?) {
        guard accepts(peripheral), phase == .addingService else { return }
        guard error == nil, peripheral.state == .poweredOn,
              service.uuid == CBUUID(string: sessionID) else {
            endSession("Could not publish the service. Check Bluetooth, then tap Start.")
            return
        }
        phase = .starting
        status = "Starting advertising."
        peripheral.startAdvertising([CBAdvertisementDataServiceUUIDsKey: [service.uuid]])
    }

    func peripheralManagerDidStartAdvertising(_ peripheral: CBPeripheralManager, error: Error?) {
        guard accepts(peripheral), phase == .starting else { return }
        guard error == nil, peripheral.state == .poweredOn else {
            endSession("Advertising failed. Check Bluetooth, then tap Start.")
            return
        }
        phase = .advertising
        status = "Advertising"
    }
}
