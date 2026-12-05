import SwiftUI

@main
struct FlyNoseApp: App {
    @StateObject private var advertiser = Advertiser()

    var body: some Scene {
        WindowGroup {
            NavigationStack {
                Form {
                    Section("Session") {
                        Text(advertiser.status)
                        if advertiser.phase == .idle {
                            Button("Start") { advertiser.start() }
                        } else {
                            Button("Stop", role: .destructive) { advertiser.stop() }
                        }
                    }
                    if let id = advertiser.sessionID {
                        Section("Service UUID") {
                            Text(id)
                                .font(.body.monospaced())
                                .textSelection(.enabled)
                            ShareLink("Share UUID", item: id)
                        }
                    }
                    Section {
                        Text("Keep this app open and the phone unlocked during the trial. Each start creates a new UUID for scanner enrollment.")
                    }
                }
                .navigationTitle("Fly Nose")
            }
        }
    }
}
