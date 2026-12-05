import CoreBluetooth
import Combine
import UIKit

// The UI, scene notifications and peripheral delegate all run on the main queue.
@MainActor
final class Advertiser: NSObject, ObservableObject, @preconcurrency CBPeripheralManagerDelegate {
    @Published private var session = AdvertisingSession<CBPeripheralManager>()
    @Published private(set) var status = "Ready to start."
    var phase: AdvertisingPhase { session.phase }
    var sessionID: String? { session.sessionID }

    override init() {
        super.init()
        NotificationCenter.default.addObserver(
            self, selector: #selector(enteredBackground),
            name: UIScene.didEnterBackgroundNotification, object: nil
        )
    }

    func activate() {
        let app = UIApplication.shared
        guard session.activate(foreground: app.applicationState == .active,
                               idleTimerWasDisabled: app.isIdleTimerDisabled,
                               makeRadio: {
            CBPeripheralManager(delegate: self, queue: .main, options: [
                CBPeripheralManagerOptionShowPowerAlertKey: false
            ])
        }) else { return }
        app.isIdleTimerDisabled = true
        status = "Waiting for Bluetooth permission and radio state."
    }

    func end() {
        retire(keepEnrollment: false, message: "Session ended.")
    }

    func pause(_ message: String = "Paused. Tap Resume to use the same UUID.") {
        guard session.radio != nil else { return }
        retire(keepEnrollment: true, message: message)
    }

    @objc private func enteredBackground() {
        pause("Paused in the background. Tap Resume to use the same UUID.")
    }

    private func retire(keepEnrollment: Bool, message: String) {
        let retiring = session.radio
        let restoreIdleTimer = session.retire(keepEnrollment: keepEnrollment)
        retiring?.delegate = nil
        if let retiring, retiring.state == .poweredOn {
            retiring.stopAdvertising()
            retiring.removeAllServices()
        }
        if let restoreIdleTimer { UIApplication.shared.isIdleTimerDisabled = restoreIdleTimer }
        status = message
    }

    private func accepts(_ sender: CBPeripheralManager) -> Bool {
        guard sender === session.radio else { return false }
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
            guard session.advance(peripheral, from: .waitingForBluetooth), let sessionID else { return }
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
                pause("Bluetooth became unavailable. Tap Resume when ready.")
            }
        case .resetting:
            pause("Bluetooth is resetting. Tap Resume when ready.")
        case .poweredOff:
            pause("Bluetooth is off. Turn it on in Settings, then tap Resume.")
        case .unauthorized:
            pause("Check Settings → Privacy & Security → Bluetooth, then tap Resume.")
        case .unsupported:
            pause("This device does not support Bluetooth peripheral advertising.")
        @unknown default:
            pause("Bluetooth is unavailable. Tap Resume when ready.")
        }
    }

    func peripheralManager(_ peripheral: CBPeripheralManager, didAdd service: CBService,
                           error: Error?) {
        guard accepts(peripheral), phase == .addingService else { return }
        guard error == nil, peripheral.state == .poweredOn,
              let sessionID, service.uuid == CBUUID(string: sessionID) else {
            pause("Could not publish the service. Check Bluetooth, then tap Resume.")
            return
        }
        guard session.advance(peripheral, from: .addingService) else { return }
        status = "Starting advertising."
        peripheral.startAdvertising([CBAdvertisementDataServiceUUIDsKey: [service.uuid]])
    }

    func peripheralManagerDidStartAdvertising(_ peripheral: CBPeripheralManager, error: Error?) {
        guard accepts(peripheral), phase == .starting else { return }
        guard error == nil, peripheral.state == .poweredOn else {
            pause("Advertising failed. Check Bluetooth, then tap Resume.")
            return
        }
        guard session.advance(peripheral, from: .starting) else { return }
        status = "Advertising"
    }
}
