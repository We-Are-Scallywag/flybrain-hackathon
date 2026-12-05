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
                            Button("Start") { advertiser.activate() }
                        } else {
                            if advertiser.phase == .paused {
                                Button("Resume") { advertiser.activate() }
                            } else {
                                Button("Pause") { advertiser.pause() }
                            }
                            Button("End session", role: .destructive) { advertiser.end() }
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
                        NavigationLink("Circuit scanner") {
                            ScannerView(sniffer: sniffer)
                                .onAppear { advertiser.pause("Paused while using the scanner. Tap Resume to advertise again.") }
                        }
                    } footer: {
                        Text("Optional. Run this on a second phone to listen for enrolled sessions and compute the fly circuit's response on-device.")
                    }
                    Section {
                        Text("The screen stays awake while advertising. After locking or switching apps, tap Resume to keep your enrolled UUID. End session retires it.")
                    }
                }
                .navigationTitle("Fly Nose")
            }
        }
    }
}
