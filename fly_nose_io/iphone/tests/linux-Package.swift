// swift-tools-version: 5.10
import PackageDescription

// The application keeps using Apple's system CryptoKit on iOS.
// The command-line Linux parity test imports the same public SHA-256 API through Crypto.
let package = Package(
    name: "FlyNoseLinuxCheck",
    dependencies: [
        .package(url: "https://github.com/apple/swift-crypto.git",
                 revision: "95ba0316a9b733e92bb6b071255ff46263bbe7dc")
    ],
    targets: [
        .executableTarget(name: "CircuitCheck",
                          dependencies: [.product(name: "Crypto", package: "swift-crypto")])
    ]
)
