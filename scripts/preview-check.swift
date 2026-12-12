import AVFoundation
import Foundation

// Probe actual standard frames, not just the container header, before an upgrade.
@main struct PreviewCheck {
  static func main() async throws {
    let root = URL(fileURLWithPath: CommandLine.arguments[1])
    let json = try JSONSerialization.jsonObject(
      with: Data(contentsOf: root.appendingPathComponent("pet-plus.json")))
    guard let clips = (json as? [String: Any])?["clips"] as? [String: [String: Any]] else {
      exit(2)
    }
    var picked = Set<String>()
    for key in clips.keys.sorted() {
      guard let spec = clips[key], let film = spec["film"] as? [String: Any],
        let file = film["native"] as? String
      else { exit(2) }
      let category =
        film["gazeIndex"] != nil ? "gaze" : (spec["system"] as? Bool == true ? "state" : "manual")
      if !picked.insert(category).inserted && film["id"] as? String != "idle" { continue }
      let url = root.appendingPathComponent(file).resolvingSymlinksInPath()
      guard url.path.hasPrefix(root.resolvingSymlinksInPath().path + "/films/") else { exit(3) }
      let generator = AVAssetImageGenerator(asset: AVURLAsset(url: url))
      let (image, _) = try await generator.image(at: .zero)
      guard image.width == 512 && image.height == 512 else { exit(4) }
    }
    if picked.isEmpty { exit(5) }
  }
}
