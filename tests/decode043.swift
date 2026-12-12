import AVFoundation
import Foundation

// Decode every sample, counting actual output buffers rather than reading metadata.
@main struct Decode {
  static func read(_ file: URL, frames: Int) async throws -> Int {
    let asset = AVURLAsset(url: file)
    let tracks = try await asset.loadTracks(withMediaType: .video)
    guard tracks.count == 1 else { exit(2) }
    let reader = try AVAssetReader(asset: asset)
    let output = AVAssetReaderTrackOutput(
      track: tracks[0],
      outputSettings: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA
      ])
    output.alwaysCopiesSampleData = false
    reader.add(output)
    guard reader.startReading() else { exit(3) }
    var decoded = 0
    while autoreleasepool(invoking: {
      guard let sample = output.copyNextSampleBuffer() else { return false }
      guard let buffer = CMSampleBufferGetImageBuffer(sample) else { exit(4) }
      let w = CVPixelBufferGetWidth(buffer)
      let h = CVPixelBufferGetHeight(buffer)
      precondition(w > 0 && h > 0)
      let pts = CMSampleBufferGetPresentationTimeStamp(sample).seconds
      precondition(abs(pts * 24 - Double(decoded)) < 0.05, "PTS \(file.lastPathComponent)")
      decoded += 1
      return true
    }) {}
    guard reader.status == .completed, decoded == frames else {
      print(file.lastPathComponent, decoded, frames, reader.error as Any)
      exit(5)
    }
    return decoded
  }
  static func main() async throws {
    let root = URL(fileURLWithPath: CommandLine.arguments[1])
    let doc =
      try JSONSerialization.jsonObject(
        with: Data(contentsOf: root.appendingPathComponent("standard/pet-plus.json")))
      as! [String: Any]
    let clips = doc["clips"] as! [String: [String: Any]]
    var counts = [String: Int]()
    for key in clips.keys.sorted() {
      let spec = clips[key]!
      let film = spec["film"] as! [String: Any]
      let tracks = [
        "standard": film["native"] as! String, "hd": film["master"] as! String,
        "web": spec["file"] as! String,
      ]
      for (k, path) in tracks {
        let file = root.appendingPathComponent(k).appendingPathComponent(path)
        let n = try await read(file, frames: spec["frames"] as! Int)
        counts[k, default: 0] += n
      }
    }
    print(String(data: try JSONEncoder().encode(counts), encoding: .utf8)!)
  }
}
