// swift-tools-version: 5.10
import PackageDescription

let package = Package(
    name: "ManicMiner",
    platforms: [
        .macOS(.v14)
    ],
    products: [
        .library(name: "ManicMinerCore", targets: ["ManicMinerCore"]),
        .executable(name: "ManicMinerApp", targets: ["ManicMinerApp"]),
        .executable(name: "manic-miner-trace", targets: ["ManicMinerTrace"])
    ],
    dependencies: [
        .package(url: "https://github.com/Redbreva/BBCGameKit.git", from: "1.2.0"),
    ],
    targets: [
        .target(
            name: "ManicMinerCore",
            path: "Sources/ManicMinerCore",
            linkerSettings: [.linkedLibrary("compression")]
        ),
        .executableTarget(
            name: "ManicMinerApp",
            dependencies: [
                "ManicMinerCore",
                .product(name: "BBCAppShell", package: "BBCGameKit"),
                .product(name: "BBCController", package: "BBCGameKit"),
            ],
            path: "Sources/ManicMinerApp",
            linkerSettings: [
                .linkedFramework("AppKit"),
                .linkedFramework("AVFoundation"),
                .linkedFramework("GameController")
            ]
        ),
        .executableTarget(
            name: "ManicMinerTrace",
            dependencies: ["ManicMinerCore"],
            path: "Sources/ManicMinerTrace"
        ),
        .testTarget(
            name: "ManicMinerCoreTests",
            dependencies: ["ManicMinerCore"],
            path: "Tests/ManicMinerCoreTests"
        )
    ]
)
