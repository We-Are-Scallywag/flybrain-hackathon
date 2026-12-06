import Foundation

enum AdvertisingPhase {
    case idle, paused, waitingForBluetooth, addingService, starting, advertising
}

// One foreground radio attempt at a time. Only the enrollment survives a pause.
struct AdvertisingSession<Radio: AnyObject> {
    private(set) var phase: AdvertisingPhase = .idle
    private(set) var sessionID: String?
    private(set) var radio: Radio?
    private var previousIdleTimer: Bool?

    mutating func activate(foreground: Bool, idleTimerWasDisabled: Bool,
                           newID: () -> UUID = UUID.init, makeRadio: () -> Radio) -> Bool {
        guard foreground, phase == .idle || phase == .paused else { return false }
        if phase == .idle { sessionID = newID().uuidString.lowercased() }
        previousIdleTimer = idleTimerWasDisabled
        phase = .waitingForBluetooth
        radio = makeRadio()
        return true
    }

    mutating func advance(_ sender: Radio, from expected: AdvertisingPhase) -> Bool {
        guard sender === radio, phase == expected else { return false }
        switch expected {
        case .waitingForBluetooth: phase = .addingService
        case .addingService: phase = .starting
        case .starting: phase = .advertising
        default: return false
        }
        return true
    }

    // Release the old manager before the adapter cancels pending CoreBluetooth work.
    // A second pause/end must not undo another component's idle-timer setting.
    mutating func retire(keepEnrollment: Bool) -> Bool? {
        let restore = previousIdleTimer
        radio = nil
        previousIdleTimer = nil
        if !keepEnrollment { sessionID = nil }
        phase = sessionID == nil ? .idle : .paused
        return restore
    }
}
