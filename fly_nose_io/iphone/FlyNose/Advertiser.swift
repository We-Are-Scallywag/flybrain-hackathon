import CoreBluetooth
import Combine
import UIKit

// The UI, scene notifications and peripheral delegate all run on the main queue.
@MainActor
final class Advertiser: NSObject, ObservableObject, @preconcurrency CBPeripheralManagerDelegate {
    enum Phase {
        case idle, waitingForBluetooth, addingService, starting, advertising
    }

    @Published private(set) var phase: Phase = .idle
    @Published private(set) var sessionID: String?
    @Published private(set) var status = "Ready to start."
    private var manager: CBPeripheralManager?

    override init() {
        super.init()
        NotificationCenter.default.addObserver(
            self, selector: #selector(enteredBackground),
            name: UIScene.didEnterBackgroundNotification, object: nil
        )
    }

    func start() {
        guard phase == .idle, UIApplication.shared.applicationState == .active else { return }
        sessionID = UUID().uuidString.lowercased()
        phase = .waitingForBluetooth
        status = "Waiting for Bluetooth permission and radio state."
        manager = CBPeripheralManager(delegate: self, queue: .main, options: [
            CBPeripheralManagerOptionShowPowerAlertKey: false
        ])
    }

    func stop() {
        endSession("Stopped.")
    }

    @objc private func enteredBackground() {
        if phase != .idle {
            endSession("Stopped when the app entered the background.")
        }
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
        sessionID = nil
        status = message
    }

    private func accepts(_ sender: CBPeripheralManager) -> Bool {
        guard sender === manager else { return false }
        guard UIApplication.shared.applicationState != .background else {
            enteredBackground()
            return false
        }
        return true
    }

    func peripheralManagerDidUpdateState(_ peripheral: CBPeripheralManager) {
        guard accepts(peripheral) else { return }
        switch peripheral.state {
        case .poweredOn:
            guard phase == .waitingForBluetooth, let sessionID else { return }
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
                endSession("Bluetooth became unavailable. Start a new session when ready.")
            }
        case .resetting:
            endSession("Bluetooth is resetting. Start a new session when ready.")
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
              let sessionID, service.uuid == CBUUID(string: sessionID) else {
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
