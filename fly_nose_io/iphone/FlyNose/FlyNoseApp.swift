import SwiftUI

@main
struct FlyNoseApp: App {
    @StateObject private var advertiser = Advertiser()
    @StateObject private var sniffer = Sniffer()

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
                        NavigationLink("Circuit scanner") { ScannerView(sniffer: sniffer) }
                    } footer: {
                        Text("Optional. Run this on a second phone to listen for enrolled sessions and compute the fly circuit's response on-device.")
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
