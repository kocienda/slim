// swift-tools-version: 6.0
//
// Slim as a Swift package: `Slim` draws, and `Slak` makes what it draws behave
// as AppKit's own controls do. Everything is compiled from the sources in
// place, and the shaders and fonts are embedded from their files, so nothing
// is generated and nothing is needed but Xcode.
//
// An app sees the headers in include/ and no others. Each is a link to the
// header where it lies, and is a promise to every app that uses it.
//
// The gallery, demo, tests and lab programs are scripts/build.sh's, which
// compiles all of it with warnings as errors. A package cannot ask for that.

import PackageDescription

let package = Package(
    name: "slim",
    // The oldest macOS slim runs on, stated here and nowhere else.
    // scripts/build.sh reads it from this line.
    platforms: [.macOS("15.0")],
    products: [
        .library(name: "Slim", targets: ["Slim"]),
        .library(name: "Slak", targets: ["Slak"]),
    ],
    targets: [
        .target(
            name: "Slim",
            path: ".",
            // SlimShaderCode.m embeds the shaders. Left in the target, Xcode
            // would compile them too, and ask for the Metal toolchain.
            exclude: ["metal/SlimShaders.metal"],
            sources: ["core", "metal", "appkit"],
            publicHeadersPath: "include/Slim",
            cSettings: [
                .headerSearchPath("core"),
                .headerSearchPath("metal"),
            ]
        ),
        .target(
            name: "Slak",
            dependencies: ["Slim"],
            path: ".",
            exclude: ["metal/SlimShaders.metal"],
            sources: ["slak"],
            publicHeadersPath: "include/Slak",
            // The backend shares its shadows and vectors with Slim's, through
            // headers no app sees.
            cSettings: [
                .headerSearchPath("core"),
                .headerSearchPath("metal"),
            ]
        ),
    ],
    cLanguageStandard: .c11
)
