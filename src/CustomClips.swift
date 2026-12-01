import AppKit
import ImageIO
import QuartzCore

// Optional per-pack image sequences. Resolve every file under the selected pet's directory.
struct ClipSpec: Decodable {
  let file: String, frames: Int
  let fps: Double?
  let weight: Int?
  let group: String?
  let travel: String?
  let timeline: [Int]?
}
struct ClipLibrary: Decodable {
  let clips: [String: ClipSpec]
  let idle: [String]?
  let sleep: [String]?
  let waking: [String]?
  let bedtime: [String]?
}
// One alpha byte per atlas pixel, kept independently of the decoded color textures.
struct SpriteAlpha {
  let width: Int
  private let pixels: [UInt8]
  init?(_ image:CGImage) {
    width=image.width
    var data=[UInt8](repeating:0,count:image.width*image.height)
    let drawn=data.withUnsafeMutableBytes { bytes -> Bool in
      guard let ctx=CGContext(data:bytes.baseAddress,width:image.width,height:image.height,
                              bitsPerComponent:8,bytesPerRow:image.width,space:CGColorSpaceCreateDeviceGray(),
                              bitmapInfo:CGImageAlphaInfo.none.rawValue) else { return false }
      ctx.setFillColor(gray:1,alpha:1)
      let bounds=CGRect(x:0,y:0,width:image.width,height:image.height)
      ctx.clip(to:bounds,mask:image); ctx.fill(bounds)
      return true
    }
    guard drawn else { return nil }
    pixels=data
  }
  func contains(x:Int,y:Int) -> Bool { pixels[y*width+x]>30 }
}
final class ClipPlayer {
  let key:String, frames:[NSImage], atlas:CGImage, fps:Double, start:Double, timeline:[Int]
  lazy var mask = SpriteAlpha(atlas)
  init(key:String,frames:[NSImage],atlas:CGImage,fps:Double,start:Double,timeline:[Int]) {
    self.key=key; self.frames=frames; self.atlas=atlas; self.fps=fps; self.start=start; self.timeline=timeline
  }
  var duration: Double { Double(timeline.count)/fps }
  var frame: Int { timeline[Int(max(0, ProcessInfo.processInfo.systemUptime - start)*fps) % timeline.count] }
  func install(on clipLayer: CALayer, scale: CGFloat) {
    clipLayer.contents = self.atlas
    clipLayer.contentsGravity = .resize
    clipLayer.contentsScale = scale
    clipLayer.minificationFilter = .trilinear
    clipLayer.magnificationFilter = .linear
    let count = self.frames.count
    let cells = (0..<count).map { NSValue(rect:NSRect(x:Double($0)/Double(count), y:0, width:1/Double(count), height:1)) }
    clipLayer.contentsRect = cells[self.frame].rectValue
    let timeline = CAKeyframeAnimation(keyPath: "contentsRect")
    timeline.values = self.timeline.map { cells[$0] }
    let ticks = self.timeline.count
    timeline.keyTimes = (0..<ticks).map { NSNumber(value:Double($0)/Double(ticks)) }
    timeline.calculationMode = .discrete
    timeline.duration = self.duration
    timeline.timeOffset = (ProcessInfo.processInfo.systemUptime-self.start).truncatingRemainder(dividingBy: timeline.duration)
    timeline.repeatCount = .infinity
    clipLayer.add(timeline, forKey: "frames")
  }
}
extension Sprite {
  func refreshClipLayer(visible: Bool) {
    CATransaction.begin()
    CATransaction.setDisableActions(true)
    defer { CATransaction.commit() }
    clipLayer.removeAnimation(forKey: "frames")
    guard visible, let clip = activeClip else {
      clipLayer.contents = nil
      clipLayer.removeFromSuperlayer()
      needsDisplay = true
      return
    }
    wantsLayer = true
    guard let backing = layer else { return }
    if clipLayer.superlayer !== backing { backing.addSublayer(clipLayer) }
    clipLayer.bounds = CGRect(origin:.zero,size:bounds.size)
    clipLayer.position = CGPoint(x:bounds.midX,y:bounds.midY)
    clipLayer.setAffineTransform(CGAffineTransform(scaleX:mirrored ? -1 : 1,y:1))
    clip.install(on:clipLayer, scale:window?.backingScaleFactor ?? 2)
    lastPoseRect = bounds
    lastPoseTransform = .identity
    needsDisplay = true
  }
  func loadClipLibrary(_ root: URL) {
    let privateArt = support.appendingPathComponent(
      "appearance/" + root.lastPathComponent + "/current"
    ).resolvingSymlinksInPath()
    let assets = [root, shippedPacks.appendingPathComponent(root.lastPathComponent), privateArt]
      .first { FileManager.default.fileExists(atPath: $0.appendingPathComponent("pet-plus.json").path) } ?? root
    behavior = PetBehavior.load(assets)
    clipRoot = assets
    activeClip = nil
    guard let d = try? Data(contentsOf: assets.appendingPathComponent("pet-plus.json")),
      d.count < 512 * 1024
    else {
      clipLibrary = nil
      return
    }
    clipLibrary = try? JSONDecoder().decode(ClipLibrary.self, from: d)
  }
  @discardableResult func playClip(_ key: String, loop: Bool = false) -> Bool {
    guard let root = clipRoot, let spec = clipLibrary?.clips[key], (1...48).contains(spec.frames)
    else { return false }
    let path = root.appendingPathComponent(spec.file).resolvingSymlinksInPath()
    guard path.path.hasPrefix(root.resolvingSymlinksInPath().path + "/"),
      let source = CGImageSourceCreateWithURL(path as CFURL, nil),
      let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
      let w = props[kCGImagePropertyPixelWidth] as? Int,
      let h = props[kCGImagePropertyPixelHeight] as? Int,
      h > 0, h <= 512, w > 0, w % spec.frames == 0, w / spec.frames <= 512, w * h <= 8_388_608,
      let cg = CGImageSourceCreateImageAtIndex(source, 0, [kCGImageSourceShouldCacheImmediately: true] as CFDictionary)
    else { return false }
    var images = [NSImage]()
    for i in 0..<spec.frames {
      guard
        let c = cg.cropping(
          to: CGRect(x: i * w / spec.frames, y: 0, width: w / spec.frames, height: h))
      else { return false }
      images.append(NSImage(cgImage: c, size: .zero))
    }
    let fps = max(1, min(30, spec.fps ?? 8))
    let now = ProcessInfo.processInfo.systemUptime
    blendFrom(currentImage)
    let steps = spec.timeline ?? Array(images.indices)
    guard !steps.isEmpty, steps.count <= 1800, steps.allSatisfy(images.indices.contains) else { return false }
    activeClip = ClipPlayer(key:key,frames:images,atlas:cg,fps:fps,start:now,timeline:steps)
    effect = nil
    activeScene = nil
    effectEnd = 0
    host?.overrideUntil = loop ? .greatestFiniteMagnitude : now + Double(steps.count)/fps
    needsDisplay = true
    return true
  }
  func pickClip(_ pool: [String]?, excluding: String? = nil) -> String? {
    let candidates = (pool ?? []).prefix(256).filter { clipLibrary?.clips[$0] != nil }
    let alternatives = candidates.filter { $0 != excluding }
    let weighted = (alternatives.isEmpty ? Array(candidates) : alternatives).flatMap { k in
      Array(repeating: k, count: min(16, max(1, clipLibrary?.clips[k]?.weight ?? 1)))
    }
    return weighted.randomElement()
  }
}
