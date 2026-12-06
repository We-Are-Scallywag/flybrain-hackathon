import Foundation

enum AdvertisingPhase {
    case idle, paused, waitingForBluetooth, addingService, starting, advertising
}

// One radio attempt at a time. The UUID belongs to the phone, not to an attempt: it
// survives pause, end and relaunch, and changes only through `replaceID`.
struct AdvertisingSession<Radio: AnyObject> {
    private(set) var phase: AdvertisingPhase = .idle
    private(set) var sessionID: String
    private(set) var radio: Radio?
    private var previousIdleTimer: Bool?

    init(sessionID: UUID) {
        self.sessionID = sessionID.uuidString.lowercased()
    }

    mutating func activate(foreground: Bool, idleTimerWasDisabled: Bool, makeRadio: () -> Radio) -> Bool {
        guard foreground, phase == .idle || phase == .paused else { return false }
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

    // On return to the foreground the adapter asks for advertising again. The phase goes
    // back to starting, so only a new start callback can report advertising.
    mutating func restart(_ sender: Radio) -> Bool {
        guard sender === radio, phase == .starting || phase == .advertising else { return false }
        phase = .starting
        return true
    }

    // Release the old manager before the adapter cancels pending CoreBluetooth work.
    // A second pause/end must not undo another component's idle-timer setting.
    mutating func retire(paused: Bool) -> Bool? {
        let restore = previousIdleTimer
        radio = nil
        previousIdleTimer = nil
        phase = paused ? .paused : .idle
        return restore
    }

    // Only between radio attempts, so a published service never disagrees with the UUID.
    mutating func replaceID(_ id: UUID) -> Bool {
        guard radio == nil else { return false }
        sessionID = id.uuidString.lowercased()
        return true
    }
}
