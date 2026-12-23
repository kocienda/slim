// An app that uses slim as any other would: by importing the package.
//
// It draws the deck's ground offscreen with each of slim's backends and writes
// the two pictures, for scripts/check-package.sh to compare with the same
// program's linked to libslim.a. It opens no window.
//
//   use-slim <dir>     writes <dir>/slim.png and <dir>/slak.png

import Metal
import Slak
import Slim

struct Failure: Error, CustomStringConvertible {
    let description: String
}

let width = 800, height = 600, scale: Float = 2
let canvas = slim_rgba(0.13, 0.16, 0.2, 1)
let grid = slim_rgba(0.24, 0.28, 0.34, 1)

/// Two empty pictures would match, so each is looked at too: a grid line runs
/// down its left edge and the canvas shows beside it.
func check(_ pixels: SlimPixels, _ name: String) throws {
    var line = [UInt8](repeating: 0, count: 4)
    var ground = line
    pixels.rgbaAt(x: 0, y: 20, into: &line)
    pixels.rgbaAt(x: 20, y: 20, into: &ground)
    guard pixels.width == UInt(Float(width) * scale), pixels.height == UInt(Float(height) * scale) else {
        throw Failure(description: "\(name) drew \(pixels.width) by \(pixels.height) pixels")
    }
    guard ground == [33, 41, 51, 255], line == [61, 71, 87, 255] else {
        throw Failure(description: "\(name) drew no ground: \(ground) with a line of \(line)")
    }
}

func run(into folder: String) throws {
    guard let device = MTLCreateSystemDefaultDevice() else {
        throw Failure(description: "this Mac has no Metal device")
    }
    guard SlimRegisterFonts() else {
        throw Failure(description: "slim's fonts did not register")
    }
    var list = slim_display_list()
    slim_dl_init(&list)
    defer { slim_dl_free(&list) }
    var ground = slim_canvas(width: Float(width), height: Float(height), zoom: 0.8, canvas: canvas, grid: grid)
    guard slim_canvas_draw(&list, slim_id_root(), &ground) else {
        throw Failure(description: "the ground's list could not be made")
    }
    let clear = slim_rgba(0, 0, 0, 1)
    let renderer = try SlimRenderer(device: device)
    var error: NSError?
    let slim = SlimDrawOffscreen(renderer, &list, UInt(width), UInt(height), scale, clear, &error)
    let slak = SlakDrawOffscreen(&list, UInt(width), UInt(height), scale, clear, &error)
    for (name, pixels) in [("slim", slim), ("slak", slak)] {
        guard let pixels else {
            throw Failure(description: "\(name) did not draw: \(error?.localizedDescription ?? "no reason given")")
        }
        try check(pixels, name)
        try pixels.writePNG("\(folder)/\(name).png")
    }
}

guard CommandLine.arguments.count == 2 else {
    fatalError("usage: use-slim <dir>")
}
do {
    try run(into: CommandLine.arguments[1])
} catch {
    print("use-slim: \(error)")
    exit(1)
}
