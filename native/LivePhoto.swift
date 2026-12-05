// macOS-native Live Photo writer. No Photos library access or third-party services.
import Foundation
import AppKit
import AVFoundation
import CoreGraphics
import CoreVideo
import ImageIO
import UniformTypeIdentifiers
import Photos

struct ExportError: LocalizedError {
    let message: String
    var errorDescription: String? { message }
    init(_ message: String) { self.message = message }
}
func require(_ condition: Bool, _ message: String) throws {
    if !condition { throw ExportError(message) }
}
struct Options {
    var files: [URL] = []
    var output = URL(fileURLWithPath: "output/live-photo", isDirectory: true)
    var duration = 3.0
    var cover = 1
    var width = 1080
    var transition = "cut"
    var verify = true
    init() throws {
        var args = Array(CommandLine.arguments.dropFirst())
        while !args.isEmpty {
            let arg = args.removeFirst()
            func value() throws -> String {
                guard !args.isEmpty else { throw ExportError("Missing value for \(arg)") }
                return args.removeFirst()
            }
            switch arg {
            case "--output": output = URL(fileURLWithPath: try value(), isDirectory: true)
            case "--duration": duration = Double(try value()) ?? 0
            case "--cover": cover = Int(try value()) ?? 0
            case "--width": width = Int(try value()) ?? 0
            case "--transition": transition = try value()
            case "--skip-photokit-check": verify = false
            case "--help", "-h":
                print("Usage: live-photo [--output DIR] [--duration 3] [--cover 1] [--width 1080] [--transition cut|fade] IMAGE ...\nImage order follows command-line order; cover is 1-based. Outputs JPEG + MOV + validation.json. Existing output files are never overwritten.")
                exit(0)
            default:
                if arg.hasPrefix("--") { throw ExportError("Unknown option \(arg)") }
                files.append(URL(fileURLWithPath: arg))
            }
        }
        try require(files.count >= 2 && files.count <= 30, "Provide 2–30 images in playback order")
        try require(duration.isFinite && duration >= 2 && duration <= 6, "Duration must be 2–6 seconds; 3 is recommended")
        try require(cover >= 1 && cover <= files.count, "Cover is a 1-based image index")
        try require(width >= 320 && width <= 2160 && width % 2 == 0, "Width must be even, 320–2160")
        try require(["cut", "fade"].contains(transition), "Transition must be cut or fade")
        for file in files { try require(FileManager.default.fileExists(atPath: file.path), "Missing image: \(file.lastPathComponent)") }
    }
}
func loadImage(_ url: URL, maxSize: Int) throws -> CGImage {
    guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: maxSize
          ] as CFDictionary) else { throw ExportError("Cannot decode image: \(url.lastPathComponent)") }
    return image
}
func makeFrame(_ image: CGImage, width: Int, height: Int) throws -> CVPixelBuffer {
    var buffer: CVPixelBuffer?
    let attributes = [kCVPixelBufferCGImageCompatibilityKey: true,
                      kCVPixelBufferCGBitmapContextCompatibilityKey: true] as CFDictionary
    try require(CVPixelBufferCreate(kCFAllocatorDefault, width, height, kCVPixelFormatType_32ARGB, attributes, &buffer) == kCVReturnSuccess, "Cannot allocate frame")
    guard let pixel = buffer else { throw ExportError("Empty pixel buffer") }
    CVPixelBufferLockBaseAddress(pixel, [])
    defer { CVPixelBufferUnlockBaseAddress(pixel, []) }
    guard let context = CGContext(data: CVPixelBufferGetBaseAddress(pixel), width: width, height: height,
        bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(pixel),
        space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)
    else { throw ExportError("Cannot create drawing context") }
    context.setFillColor(CGColor(gray: 0, alpha: 1))
    context.fill(CGRect(x: 0, y: 0, width: width, height: height))
    let scale = min(Double(width)/Double(image.width), Double(height)/Double(image.height))
    let w = Double(image.width)*scale, h = Double(image.height)*scale
    context.interpolationQuality = .high
    context.draw(image, in: CGRect(x: (Double(width)-w)/2, y: (Double(height)-h)/2, width: w, height: h))
    return pixel
}
func imageFromFrame(_ buffer: CVPixelBuffer) throws -> CGImage {
    CVPixelBufferLockBaseAddress(buffer, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(buffer, .readOnly) }
    guard let context = CGContext(data: CVPixelBufferGetBaseAddress(buffer),
        width: CVPixelBufferGetWidth(buffer), height: CVPixelBufferGetHeight(buffer),
        bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(buffer),
        space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue),
        let image = context.makeImage() else { throw ExportError("Cannot create cover image") }
    return image
}
func blendFrame(_ previous: CGImage, _ current: CGImage, alpha: Double, width: Int, height: Int) throws -> CVPixelBuffer {
    let buffer = try makeFrame(previous, width: width, height: height)
    CVPixelBufferLockBaseAddress(buffer, [])
    defer { CVPixelBufferUnlockBaseAddress(buffer, []) }
    guard let context = CGContext(data: CVPixelBufferGetBaseAddress(buffer), width: width, height: height,
        bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(buffer),
        space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)
    else { throw ExportError("Cannot create transition frame") }
    context.setAlpha(alpha)
    context.draw(current, in: CGRect(x: 0, y: 0, width: width, height: height))
    return buffer
}
func writeJPEG(_ image: CGImage, to url: URL, identifier: String) throws {
    guard let destination = CGImageDestinationCreateWithURL(url as CFURL, UTType.jpeg.identifier as CFString, 1, nil)
    else { throw ExportError("Cannot create JPEG") }
    CGImageDestinationAddImage(destination, image, [
        kCGImageDestinationLossyCompressionQuality: 0.97,
        kCGImagePropertyMakerAppleDictionary: ["17": identifier],
        kCGImagePropertyOrientation: 1
    ] as CFDictionary)
    try require(CGImageDestinationFinalize(destination), "JPEG write failed")
}
func contentIdentifier(_ identifier: String) -> AVMetadataItem {
    let item = AVMutableMetadataItem()
    item.keySpace = .quickTimeMetadata
    item.key = AVMetadataKey.quickTimeMetadataKeyContentIdentifier as NSString
    item.value = identifier as NSString
    item.dataType = kCMMetadataBaseDataType_UTF8 as String
    return item
}
func writeMovie(frames: [CVPixelBuffer], to url: URL, identifier: String, width: Int, height: Int,
                frameCount: Int, fps: Int32, stillFrame: Int, transition: String) throws -> [Int] {
    let writer = try AVAssetWriter(outputURL: url, fileType: .mov)
    writer.metadata = [contentIdentifier(identifier)]
    let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
        AVVideoCodecKey: AVVideoCodecType.h264,
        AVVideoWidthKey: width, AVVideoHeightKey: height,
        AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 12_000_000,
                                         AVVideoExpectedSourceFrameRateKey: fps,
                                         AVVideoMaxKeyFrameIntervalKey: 15],
        AVVideoColorPropertiesKey: [AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2,
                                   AVVideoTransferFunctionKey: AVVideoTransferFunction_ITU_R_709_2,
                                   AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2]
    ])
    input.expectsMediaDataInRealTime = false
    let pixels = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: nil)
    try require(writer.canAdd(input), "Cannot add video input")
    writer.add(input)
    var format: CMFormatDescription?
    let specification = [kCMMetadataFormatDescriptionMetadataSpecificationKey_Identifier as String: "mdta/com.apple.quicktime.still-image-time",
                         kCMMetadataFormatDescriptionMetadataSpecificationKey_DataType as String: kCMMetadataBaseDataType_SInt8 as String]
    try require(CMMetadataFormatDescriptionCreateWithMetadataSpecifications(allocator: kCFAllocatorDefault,
        metadataType: kCMMetadataFormatType_Boxed, metadataSpecifications: [specification] as CFArray,
        formatDescriptionOut: &format) == noErr, "Cannot describe timed metadata")
    let metadataInput = AVAssetWriterInput(mediaType: .metadata, outputSettings: nil, sourceFormatHint: format)
    let metadata = AVAssetWriterInputMetadataAdaptor(assetWriterInput: metadataInput)
    try require(writer.canAdd(metadataInput), "Cannot add Live Photo metadata track")
    writer.add(metadataInput)
    try require(writer.startWriting(), "Cannot start writer: \(String(describing: writer.error))")
    writer.startSession(atSourceTime: .zero)
    let marker = AVMutableMetadataItem()
    marker.keySpace = .quickTimeMetadata
    marker.key = "com.apple.quicktime.still-image-time" as NSString
    marker.value = NSNumber(value: Int8(0))
    marker.dataType = kCMMetadataBaseDataType_SInt8 as String
    let stillTime = CMTime(value: Int64(stillFrame), timescale: fps)
    let group = AVTimedMetadataGroup(items: [marker], timeRange: CMTimeRange(start: stillTime, duration: CMTime(value: 1, timescale: fps)))
    try require(metadata.append(group), "Cannot append still-image-time")
    metadataInput.markAsFinished()
    var indices: [Int] = []
    let renderedImages = try frames.map { try imageFromFrame($0) }
    let fadeFrames = min(3, max(1, frameCount / frames.count / 3))
    // Cover selection controls only the still marker, never playback order.
    for f in 0..<frameCount {
        let index = min(frames.count-1, f * frames.count / frameCount)
        let start = Int(ceil(Double(index * frameCount) / Double(frames.count)))
        let offset = f-start
        let pixel: CVPixelBuffer
        if transition == "fade" && index > 0 && offset < fadeFrames {
            pixel = try blendFrame(renderedImages[index-1], renderedImages[index],
                alpha: Double(offset+1)/Double(fadeFrames+1), width: width, height: height)
        } else {
            pixel = frames[index]
        }
        let deadline = Date().addingTimeInterval(30)
        while !input.isReadyForMoreMediaData {
            try require(writer.status == .writing && Date() < deadline, "Encoder stalled: \(String(describing: writer.error))")
            Thread.sleep(forTimeInterval: 0.002)
        }
        try require(pixels.append(pixel, withPresentationTime: CMTime(value: Int64(f), timescale: fps)),
                    "Frame \(f) failed: \(String(describing: writer.error))")
        indices.append(index)
    }
    input.markAsFinished()
    writer.endSession(atSourceTime: CMTime(value: Int64(frameCount), timescale: fps))
    let finished = DispatchSemaphore(value: 0)
    writer.finishWriting { finished.signal() }
    try require(finished.wait(timeout: .now()+60) == .success, "Movie finalization timed out")
    try require(writer.status == .completed, "Movie write failed: \(String(describing: writer.error))")
    return indices
}
func verifyPair(jpeg: URL, movie: URL, expectedID: String, usePhotoKit: Bool) throws -> [String: Any] {
    guard let source = CGImageSourceCreateWithURL(jpeg as CFURL, nil),
          let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [String: Any],
          let maker = props[kCGImagePropertyMakerAppleDictionary as String] as? [String: Any],
          let jpegID = maker["17"] as? String else { throw ExportError("JPEG pairing identifier missing") }
    let asset = AVURLAsset(url: movie)
    let videoID = asset.metadata.first { $0.identifier == .quickTimeMetadataContentIdentifier }?.stringValue
    try require(jpegID == expectedID && videoID == expectedID, "Photo and video identifiers do not match")
    guard let track = asset.tracks(withMediaType: .metadata).first else { throw ExportError("Timed metadata track missing") }
    let reader = try AVAssetReader(asset: asset)
    let output = AVAssetReaderTrackOutput(track: track, outputSettings: nil)
    reader.add(output)
    let adaptor = AVAssetReaderOutputMetadataAdaptor(assetReaderTrackOutput: output)
    try require(reader.startReading(), "Cannot read metadata")
    var markerTime: Double?
    while let group = adaptor.nextTimedMetadataGroup() {
        if group.items.contains(where: { $0.key as? String == "com.apple.quicktime.still-image-time" }) {
            markerTime = group.timeRange.start.seconds
        }
    }
    try require(markerTime != nil, "still-image-time sample missing")
    var report: [String: Any] = ["pair_identifier": expectedID, "identifier_match": true,
                                "movie_seconds": asset.duration.seconds, "still_time_seconds": markerTime!,
                                "photokit_validated": false]
    if usePhotoKit {
        var completed = false
        var accepted = false
        var diagnostic = ""
        let request = PHLivePhoto.request(withResourceFileURLs: [jpeg, movie], placeholderImage: nil,
            targetSize: CGSize(width: 360, height: 450), contentMode: .aspectFit) { photo, info in
            if (info[PHLivePhotoInfoIsDegradedKey] as? Bool) == true { return }
            accepted = photo != nil
            diagnostic = String(describing: info)
            completed = true
        }
        let deadline = Date().addingTimeInterval(30)
        while !completed && Date() < deadline {
            RunLoop.current.run(until: Date().addingTimeInterval(0.05))
        }
        if !completed { PHLivePhoto.cancelRequest(withRequestID: request) }
        try require(completed && accepted, "PhotoKit did not validate this Live Photo: \(diagnostic)")
        report["photokit_validated"] = true
    }
    return report
}
do {
    let options = try Options()
    try FileManager.default.createDirectory(at: options.output, withIntermediateDirectories: true)
    let jpeg = options.output.appendingPathComponent("LINER-NOTES.JPG")
    let movie = options.output.appendingPathComponent("LINER-NOTES.MOV")
    let reportURL = options.output.appendingPathComponent("validation.json")
    for url in [jpeg, movie, reportURL] {
        try require(!FileManager.default.fileExists(atPath: url.path), "Output already exists: \(url.path). Choose a new --output directory.")
    }
    let images = try options.files.map { try loadImage($0, maxSize: 4320) }
    let height = Int((Double(options.width)*Double(images[options.cover-1].height)/Double(images[options.cover-1].width)/2).rounded())*2
    try require(height >= 320 && height <= 3840, "Resulting height must be 320–3840")
    let frames = try images.map { try makeFrame($0, width: options.width, height: height) }
    let identifier = UUID().uuidString
    let fps: Int32 = 30
    let frameCount = Int((options.duration*Double(fps)).rounded())
    let coverStart = Int(ceil(Double((options.cover-1) * frameCount) / Double(frames.count)))
    let coverEnd = Int(ceil(Double(options.cover * frameCount) / Double(frames.count)))
    let stillFrame = (coverStart+coverEnd)/2
    try writeJPEG(imageFromFrame(frames[options.cover-1]), to: jpeg, identifier: identifier)
    let indices = try writeMovie(frames: frames, to: movie, identifier: identifier,
        width: options.width, height: height, frameCount: frameCount, fps: fps, stillFrame: stillFrame, transition: options.transition)
    var report = try verifyPair(jpeg: jpeg, movie: movie, expectedID: identifier, usePhotoKit: options.verify)
    try require(indices[stillFrame] == options.cover-1, "Key photo differs from the marked movie frame")
    try require(indices == indices.sorted() && Set(indices).count == frames.count, "Playback must follow input order and include every image")
    report["width"] = options.width; report["height"] = height; report["fps"] = fps
    report["frame_count"] = frameCount; report["transition"] = options.transition
    report["playback_order"] = "input_order"
    report["cover_image"] = options.files[options.cover-1].lastPathComponent
    report["input_images"] = options.files.map { $0.lastPathComponent }
    report["frame_image_indices_1_based"] = indices.map { $0+1 }
    let body = try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys])
    try body.write(to: reportURL)
    print("Created \(jpeg.path)\nCreated \(movie.path)\nPhotoKit validated: \(options.verify)\n\(frameCount) frames, \(options.width)×\(height), \(Double(frameCount)/Double(fps)) seconds")
} catch {
    fputs("Live Photo export failed: \(error.localizedDescription)\n", stderr)
    exit(1)
}
