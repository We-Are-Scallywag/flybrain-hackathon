import SwiftUI

@main
struct FlyNoseApp: App {
    @StateObject private var advertiser = Advertiser()
    @StateObject private var sniffer = Sniffer()
    @State private var confirmingRefresh = false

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
                    Section {
                        Text(advertiser.sessionID)
                            .font(.title2.monospaced().bold())
                            .textSelection(.enabled)
                        ShareLink("Share UUID", item: advertiser.sessionID)
                        Button("Refresh UUID", role: .destructive) { confirmingRefresh = true }
                            .confirmationDialog("Replace this phone's UUID?", isPresented: $confirmingRefresh,
                                                titleVisibility: .visible) {
                                Button("Replace UUID", role: .destructive) { advertiser.refreshUUID() }
                            } message: {
                                Text("This breaks the receiver's enrollment. Every receiver enrolled on the current UUID stops hearing this phone until it is enrolled again with the new one.")
                            }
                    } header: {
                        Text("Service UUID")
                    } footer: {
                        Text("This UUID is saved on the phone. It stays the same across Pause, End session, lock and relaunch, and changes only with Refresh UUID.")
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
                        Text("Keep this app open and the phone unlocked for the robot's receiver. The screen stays awake while advertising or scanning. When the phone is locked or the app is in the background, iOS moves the UUID into Apple's overflow area: only iPhones scanning for this UUID still see it, and a Linux receiver or the XIAO does not. Advertising restarts when you return to the app. After Pause or a Bluetooth fault, tap Resume.")
                    }
                }
                .navigationTitle("Fly Nose")
            }
        }
    }
}
