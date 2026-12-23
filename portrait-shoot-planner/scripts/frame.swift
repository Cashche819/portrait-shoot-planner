import AVFoundation
import AppKit
import Foundation

func fail(_ text: String) -> Never {
    FileHandle.standardError.write(Data((text + "\n").utf8))
    exit(1)
}
let args = CommandLine.arguments
guard args.count == 4, let seconds = Double(args[3]), seconds.isFinite, seconds >= 0 else {
    fail("Usage: swift frame.swift video output.jpg seconds")
}
let asset = AVURLAsset(url: URL(fileURLWithPath: args[1]))
let generator = AVAssetImageGenerator(asset: asset)
generator.appliesPreferredTrackTransform = true
generator.maximumSize = CGSize(width: 1800, height: 1800)
generator.requestedTimeToleranceBefore = .zero
generator.requestedTimeToleranceAfter = .zero
do {
    let (image, actual) = try await generator.image(at: CMTime(seconds: seconds, preferredTimescale: 600))
    let bitmap = NSBitmapImageRep(cgImage: image)
    guard let data = bitmap.representation(using: .jpeg, properties: [.compressionFactor:0.91]) else { fail("Cannot encode JPEG") }
    try data.write(to: URL(fileURLWithPath: args[2]),options: .withoutOverwriting)
    print(String(format: "%.3f s",actual.seconds))
} catch { fail(error.localizedDescription) }
