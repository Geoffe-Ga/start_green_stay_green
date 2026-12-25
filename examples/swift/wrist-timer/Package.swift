// swift-tools-version:6.0
import PackageDescription

let package = Package(
    name: "WristTimer",
    platforms: [
        .watchOS(.v10),
        // `swift test` runs on the Mac, and SwiftUI needs a recent one.
        .macOS(.v14),
    ],
    targets: [
        .target(name: "wrist_timer"),
        .testTarget(
            name: "wrist_timerTests",
            dependencies: ["wrist_timer"]
        ),
    ]
)
