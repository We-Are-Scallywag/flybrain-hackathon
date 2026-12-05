import Foundation

private final class Radio {}

@main
struct AdvertisingSessionCheck {
    static func main() {
        typealias Session = AdvertisingSession<Radio>
        let first = UUID(uuidString: "c158f796-32a8-4049-b7f9-1412052f028a")!
        let second = UUID(uuidString: "5129601c-7a47-4dc1-8cde-50dbd15fb3d0")!
        let firstText = "c158f796-32a8-4049-b7f9-1412052f028a"
        let secondText = "5129601c-7a47-4dc1-8cde-50dbd15fb3d0"
        let stages: [AdvertisingPhase] = [.waitingForBluetooth, .addingService, .starting, .advertising]
        var runs = 0
        for originalIdleTimer in [false, true] {
            for phase in stages {
                for paused in [false, true] {
                    // A relaunch hands the stored UUID to a new session.
                    var s = Session(sessionID: first)
                    let old = Radio(), current = Radio()
                    func forbiddenRadio() -> Radio { fatalError("unexpected radio construction") }

                    precondition(s.sessionID == firstText && s.phase == .idle && s.radio == nil)
                    precondition(!s.restart(old))
                    precondition(!s.activate(foreground: false, idleTimerWasDisabled: originalIdleTimer,
                                             makeRadio: forbiddenRadio))
                    precondition(s.sessionID == firstText && s.phase == .idle)
                    precondition(s.activate(foreground: true, idleTimerWasDisabled: originalIdleTimer,
                                            makeRadio: { old }))
                    while s.phase != phase { precondition(s.advance(old, from: s.phase)) }
                    precondition(!s.activate(foreground: true, idleTimerWasDisabled: true,
                                             makeRadio: forbiddenRadio))
                    // The UUID cannot change under a live radio.
                    precondition(!s.replaceID(second) && s.sessionID == firstText)

                    // Foreground return: only a pending or confirmed start goes back to starting.
                    let restartable = phase == .starting || phase == .advertising
                    precondition(!s.restart(current))
                    precondition(s.restart(old) == restartable)
                    precondition(s.phase == (restartable ? .starting : phase))
                    if restartable {
                        precondition(!s.advance(old, from: .advertising))
                        precondition(s.advance(old, from: .starting) && s.phase == .advertising)
                    }

                    // Pause and end both keep the UUID and differ only in the phase.
                    precondition(s.retire(paused: paused) == originalIdleTimer)
                    precondition(s.radio == nil && s.phase == (paused ? .paused : .idle))
                    precondition(s.sessionID == firstText)
                    precondition(s.retire(paused: paused) == nil)
                    for expected in stages { precondition(!s.advance(old, from: expected)) }
                    precondition(!s.restart(old))
                    precondition(!s.activate(foreground: false, idleTimerWasDisabled: false,
                                             makeRadio: forbiddenRadio))

                    precondition(s.activate(foreground: true, idleTimerWasDisabled: !originalIdleTimer,
                                            makeRadio: { current }))
                    precondition(s.sessionID == firstText)
                    for expected in stages.dropLast() {
                        precondition(!s.advance(old, from: expected))
                        precondition(!s.advance(current, from: .advertising))
                        precondition(s.advance(current, from: expected))
                        precondition(!s.advance(current, from: expected))
                    }
                    precondition(s.phase == .advertising)
                    precondition(s.retire(paused: true) == !originalIdleTimer)
                    precondition(s.retire(paused: false) == nil)
                    precondition(s.sessionID == firstText && s.phase == .idle && s.radio == nil)

                    // Only an explicit replacement changes the UUID, and the phase stays put.
                    precondition(s.replaceID(second) && s.sessionID == secondText && s.phase == .idle)
                    precondition(s.activate(foreground: true, idleTimerWasDisabled: false, makeRadio: { current }))
                    precondition(s.sessionID == secondText)
                    runs += 1
                }
            }
        }
        print("Advertiser lifecycle passed all \(runs) phase, idle-timer and pause/end combinations.")
    }
}
