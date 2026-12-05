import CoreBluetooth
import Combine
import UIKit

// The UI, scene notifications and peripheral delegate all run on the main queue.
@MainActor
final class Advertiser: NSObject, ObservableObject, @preconcurrency CBPeripheralManagerDelegate {
    /// The only value this app stores. It holds the service UUID text and nothing else.
    private static let storageKey = "serviceUUID"

    @Published private var session: AdvertisingSession<CBPeripheralManager>
    @Published private(set) var status = "Ready to start."
    var phase: AdvertisingPhase { session.phase }
    var sessionID: String { session.sessionID }

    override init() {
        // Created once on first launch, then reused until Refresh UUID is confirmed.
        session = AdvertisingSession(sessionID: Self.storedID() ?? Self.storeNewID())
        super.init()
        NotificationCenter.default.addObserver(
            self, selector: #selector(enteredForeground),
            name: UIScene.willEnterForegroundNotification, object: nil
        )
    }

    private static func storedID() -> UUID? {
        UserDefaults.standard.string(forKey: storageKey).flatMap(UUID.init(uuidString:))
    }

    private static func storeNewID() -> UUID {
        let id = UUID()
        UserDefaults.standard.set(id.uuidString.lowercased(), forKey: storageKey)
        return id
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
        retire(paused: false, message: "Session ended. Start uses the same UUID.")
    }

    func pause(_ message: String = "Paused. Tap Resume to use the same UUID.") {
        guard session.radio != nil else { return }
        retire(paused: true, message: message)
    }

    /// Replaces the stored UUID. Receivers enrolled on the old one must be enrolled again.
    func refreshUUID() {
        let wasRunning = session.radio != nil
        if wasRunning { retire(paused: true, message: "Paused to change the UUID.") }
        guard session.replaceID(Self.storeNewID()) else { return }
        if wasRunning { activate() }
    }

    /// In the background iOS advertises the service UUID only in Apple's overflow area.
    /// Ask again on return so the UUID is back in the ordinary advertisement, and let
    /// `peripheralManagerDidStartAdvertising` confirm it before the status says so.
    @objc private func enteredForeground() {
        guard let radio = session.radio, radio.state == .poweredOn, session.restart(radio) else { return }
        radio.stopAdvertising()
        status = "Restarting advertising."
        radio.startAdvertising([CBAdvertisementDataServiceUUIDsKey: [CBUUID(string: sessionID)]])
    }

    private func retire(paused: Bool, message: String) {
        let retiring = session.radio
        let restoreIdleTimer = session.retire(paused: paused)
        retiring?.delegate = nil
        if let retiring, retiring.state == .poweredOn {
            retiring.stopAdvertising()
            retiring.removeAllServices()
        }
        if let restoreIdleTimer { UIApplication.shared.isIdleTimerDisabled = restoreIdleTimer }
        status = message
    }

    private func accepts(_ sender: CBPeripheralManager) -> Bool {
        sender === session.radio
    }

    func peripheralManagerDidUpdateState(_ peripheral: CBPeripheralManager) {
        guard accepts(peripheral) else { return }
        switch peripheral.state {
        case .poweredOn:
            guard session.advance(peripheral, from: .waitingForBluetooth) else { return }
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
              service.uuid == CBUUID(string: sessionID) else {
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
