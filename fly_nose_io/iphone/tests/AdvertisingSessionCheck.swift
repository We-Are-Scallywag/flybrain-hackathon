import Foundation

private final class Radio {}

@main
struct AdvertisingSessionCheck {
    static func main() {
        typealias Session = AdvertisingSession<Radio>
        let first = UUID(uuidString: "c158f796-32a8-4049-b7f9-1412052f028a")!
        let second = UUID(uuidString: "5129601c-7a47-4dc1-8cde-50dbd15fb3d0")!
        let stages: [AdvertisingPhase] = [.waitingForBluetooth, .addingService, .starting, .advertising]
        var runs = 0
        for originalIdleTimer in [false, true] {
            for phase in stages {
                for keep in [false, true] {
                    var s = Session()
                    let old = Radio(), current = Radio()
                    var starts = 0
                    func nextID() -> UUID { starts += 1; return starts == 1 ? first : second }
                    func forbiddenRadio() -> Radio { fatalError("unexpected radio construction") }

                    precondition(!s.activate(foreground: false, idleTimerWasDisabled: originalIdleTimer,
                                             newID: nextID, makeRadio: forbiddenRadio))
                    precondition(s.sessionID == nil && s.phase == .idle && starts == 0)
                    precondition(s.activate(foreground: true, idleTimerWasDisabled: originalIdleTimer,
                                            newID: nextID, makeRadio: { old }))
                    while s.phase != phase { precondition(s.advance(old, from: s.phase)) }
                    precondition(!s.activate(foreground: true, idleTimerWasDisabled: true,
                                             newID: nextID, makeRadio: forbiddenRadio))
                    precondition(s.retire(keepEnrollment: keep) == originalIdleTimer)
                    precondition(s.radio == nil && s.phase == (keep ? .paused : .idle))
                    precondition(s.sessionID == (keep ? first.uuidString.lowercased() : nil))
                    precondition(s.retire(keepEnrollment: true) == nil)
                    for expected in stages { precondition(!s.advance(old, from: expected)) }
                    precondition(!s.activate(foreground: false, idleTimerWasDisabled: false,
                                             newID: nextID, makeRadio: forbiddenRadio))

                    precondition(s.activate(foreground: true, idleTimerWasDisabled: !originalIdleTimer,
                                            newID: nextID, makeRadio: { current }))
                    precondition(s.sessionID == (keep ? first : second).uuidString.lowercased())
                    precondition(starts == (keep ? 1 : 2))
                    for expected in stages.dropLast() {
                        precondition(!s.advance(old, from: expected))
                        precondition(!s.advance(current, from: .advertising))
                        precondition(s.advance(current, from: expected))
                        precondition(!s.advance(current, from: expected))
                    }
                    precondition(s.phase == .advertising)
                    precondition(s.retire(keepEnrollment: true) == !originalIdleTimer)
                    precondition(s.retire(keepEnrollment: false) == nil)
                    precondition(s.sessionID == nil && s.phase == .idle && s.radio == nil)
                    precondition(Session().sessionID == nil)
                    runs += 1
                }
            }
        }
        print("Advertiser lifecycle passed all \(runs) phase, idle-timer and pause/end combinations.")
    }
}
