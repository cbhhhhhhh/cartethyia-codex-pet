import AppKit
import ImageIO
import QuartzCore

func localArt(_ root:URL, _ path:String) -> URL? {
  let url=root.appendingPathComponent(path).resolvingSymlinksInPath().standardizedFileURL
  return url.path.hasPrefix(root.resolvingSymlinksInPath().standardizedFileURL.path+"/") ? url : nil
}

// Optional per-pack image sequences. Resolve every file under the selected pet's directory.
struct ClipSpec: Decodable {
  let file: String, frames: Int
  let poster:String?, system:Bool?
  let film: FilmCut?
  let fps: Double?
  let weight: Int?
  let group: String?
  let travel: String?
  let timeline: [Int]?
  let drawnCels: [Int]?
}
struct ClipLibrary: Decodable {
  let clips: [String: ClipSpec]
  let states: [String:String]?
  let replacements: [String:String]?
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
  let loops: Bool, facingRight: Bool
  let wallStartMilliseconds: Int64
  let drawnCels: [Int]
  lazy var mask = SpriteAlpha(atlas)
  init(key:String,frames:[NSImage],atlas:CGImage,fps:Double,start:Double,timeline:[Int],loops:Bool,
       drawnCels:[Int] = [], facingRight:Bool = false) {
    self.key=key; self.frames=frames; self.atlas=atlas; self.fps=fps; self.start=start; self.timeline=timeline
    self.loops = loops
    self.drawnCels = drawnCels
    self.facingRight = facingRight
    self.wallStartMilliseconds = Int64(((Date().timeIntervalSince1970 + (start-ProcessInfo.processInfo.systemUptime))*1000).rounded())
  }
  var motionDuration: Double?
  var duration: Double { motionDuration ?? Double(timeline.count)/fps }
  private func phase(at elapsed: Double) -> Double {
    let time = max(0, elapsed)
    return loops ? time.truncatingRemainder(dividingBy: duration) : min(time, duration)
  }
  func frame(atElapsed elapsed: Double) -> Int {
    timeline[min(Int(phase(at: elapsed) * fps), timeline.count - 1)]
  }
  var frame: Int { frame(atElapsed: ProcessInfo.processInfo.systemUptime - start) }
  private static func thumbnail(_ image:NSImage) -> [UInt8]? {
    guard let cg=image.cgImage(forProposedRect:nil,context:nil,hints:nil) else {return nil}
    var pixels=[UInt8](repeating:224,count:144)
    let ok=pixels.withUnsafeMutableBytes { bytes -> Bool in
      guard let ctx=CGContext(data:bytes.baseAddress,width:12,height:12,bitsPerComponent:8,
                              bytesPerRow:12,space:CGColorSpaceCreateDeviceGray(),bitmapInfo:CGImageAlphaInfo.none.rawValue) else {return false}
      ctx.interpolationQuality = .medium
      ctx.draw(cg,in:CGRect(x:0,y:0,width:12,height:12))
      return true
    }
    return ok ? pixels : nil
  }
  func compatibleEntry(in incoming:[NSImage],anchors:[Int],timeline:[Int],mirrored:Bool) -> Int? {
    guard !drawnCels.isEmpty, anchors.count>=4, facingRight==mirrored else {return nil}
    let current=frame
    // Remove a duplicate neutral hold when consecutive performances share exactly the same rest cel.
    if current==0 || current==frames.count-1 {return max(0,timeline.prefix(while:{$0==0}).count-1)}
    guard let from=Self.thumbnail(frames[current]), let neutral=Self.thumbnail(incoming[0]) else {return nil}
    func difference(_ to:[UInt8])->Int {zip(from,to).reduce(0){$0+abs(Int($1.0)-Int($1.1))}}
    let viaRest=difference(neutral)
    var best=(score:viaRest,index:0)
    for i in anchors.dropFirst().prefix(2) {
      guard let sample=Self.thumbnail(incoming[i]) else {continue}
      let score=difference(sample)
      if score<best.score {best=(score,i)}
    }
    // Only bypass the recovery when the two actual paintings are already closer than via neutral.
    guard best.index>0, best.score<8*from.count, best.score*3<viaRest*2 else {return nil}
    return timeline.firstIndex(of:best.index)
  }
  func recovery(at now:Double) -> ClipPlayer? {
    let current = frame(atElapsed:now-start)
    guard drawnCels.count >= 3, current > 0, current < frames.count-1 else {return nil}
    // Both ends are the same resting drawing. Retrace the shorter drawn route to it.
    let entering = drawnCels.filter { $0 < current }.reversed()
    let leaving = drawnCels.filter { $0 > current }
    let path = [current] + (entering.count < leaving.count ? Array(entering) : leaving)
    let count = min(5,path.count)
    guard count >= 2 else {return nil}
    let sequence = (0..<count).map { path[Int((Double($0*(path.count-1))/Double(count-1)).rounded())] }
    return ClipPlayer(key:key,frames:frames,atlas:atlas,fps:15,start:now,timeline:sequence,
                      loops:false,facingRight:facingRight)
  }
  func install(on clipLayer: CALayer, scale: CGFloat) {
    clipLayer.contents = self.atlas
    clipLayer.contentsGravity = .resize
    clipLayer.contentsScale = scale
    clipLayer.minificationFilter = .trilinear
    clipLayer.magnificationFilter = .linear
    let count = self.frames.count
    let cells = (0..<count).map { NSValue(rect:NSRect(x:Double($0)/Double(count), y:0, width:1/Double(count), height:1)) }
    let elapsed = ProcessInfo.processInfo.systemUptime - start
    clipLayer.removeAnimation(forKey: "frames")
    // Keep the same last cel in the model layer, hit mask, and detached window until the next cue.
    clipLayer.contentsRect = cells[loops ? frame(atElapsed: elapsed) : self.timeline[self.timeline.count - 1]].rectValue
    guard loops || elapsed < duration else { return }
    let timeline = CAKeyframeAnimation(keyPath: "contentsRect")
    timeline.values = (self.timeline + self.timeline.suffix(1)).map { cells[$0] }
    let ticks = self.timeline.count
    timeline.keyTimes = (0...ticks).map { NSNumber(value:Double($0)/Double(ticks)) }
    timeline.calculationMode = .discrete
    timeline.duration = self.duration
    timeline.beginTime = clipLayer.convertTime(CACurrentMediaTime(), from: nil) - phase(at: elapsed)
    timeline.repeatCount = loops ? .infinity : 1
    clipLayer.add(timeline, forKey: "frames")
  }
}
extension Sprite {
  var displayedClip: ClipPlayer? {
    if let exit = departingClip, ProcessInfo.processInfo.systemUptime < exit.start+exit.duration { return exit }
    return activeClip
  }
  func effectiveMapping(_ value:String?,state:String) -> String {
    let fallback=standardMap[state] ?? "idle"
    guard let value else{return fallback}
    guard value.hasPrefix("clip:") else{return names.contains(value) ? value : fallback}
    let key=String(value.dropFirst(5))
    if clipLibrary?.clips[key] != nil {return value}
    if let replacement=clipLibrary?.replacements?[key],clipLibrary?.clips[replacement] != nil {return "clip:"+replacement}
    return fallback
  }
  func cancelDeparture() {
    finishDeparture?.cancel()
    finishDeparture = nil
    departingClip = nil
  }
  func closeCurrentPose(at now:Double) -> Double {
    if let exit=departingClip, now < exit.start+exit.duration {return exit.start+exit.duration}
    cancelDeparture()
    guard window?.isVisible == true || host?.windowPet.isVisible == true,
          !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion,
          let exit=activeClip?.recovery(at:now) else {return now}
    departingClip=exit
    let finish=DispatchWorkItem { [weak self, weak exit] in
      guard let self, let exit, self.departingClip === exit else {return}
      self.cancelDeparture()
      self.refreshClipLayer(visible:self.window?.isVisible==true)
      if let host=self.host, host.windowPet.isVisible {host.windowImage.display(self)}
    }
    finishDeparture=finish
    DispatchQueue.main.asyncAfter(deadline:.now()+exit.duration,execute:finish)
    return now+exit.duration
  }
  func refreshClipLayer(visible: Bool) {
    if let film {
      film.setVisible(host?.browserActive==true || (visible && (host != nil || window?.occlusionState.contains(.visible)==true)))
      showFilm();return
    }
    CATransaction.begin()
    CATransaction.setDisableActions(true)
    defer { CATransaction.commit() }
    clipLayer.removeAnimation(forKey:"frames")
    if let motion=motionBook?.plan, visible {
      wantsLayer=true
      if let backing=layer {
        if clipLayer.superlayer !== backing {backing.addSublayer(clipLayer)}
        clipLayer.contents=nil;clipLayer.contentsRect=CGRect(x:0,y:0,width:1,height:1)
        clipLayer.bounds=CGRect(origin:.zero,size:bounds.size);clipLayer.position=CGPoint(x:bounds.midX,y:bounds.midY)
        clipLayer.setAffineTransform(.identity);motionSurface.show(motion,in:clipLayer,size:bounds.size)
        lastPoseRect=bounds;lastPoseTransform = .identity;needsDisplay=true
      };return
    }
    motionSurface.stop()
    guard visible, let clip = displayedClip else {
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
    clipLayer.setAffineTransform(CGAffineTransform(scaleX:clip.facingRight ? -1 : 1,y:1))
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
    film?.setVisible(false);film=nil
    clipLayer.removeAllAnimations();clipLayer.removeFromSuperlayer();clipLayer.contents=nil
    behavior = PetBehavior.load(assets)
    clipRoot = assets
    motionBook?.reset();motionSurface.stop();motionBook=MotionBook(assets);motionGaze=nil
    motionBook?.cue("@idle",loop:true,at:ProcessInfo.processInfo.systemUptime)
    cancelDeparture()
    activeClip = nil
    guard let d = try? Data(contentsOf: assets.appendingPathComponent("pet-plus.json")),
      d.count < 512 * 1024
    else {
      clipLibrary = nil
      return
    }
    clipLibrary = try? JSONDecoder().decode(ClipLibrary.self, from: d)
    if let clipLibrary {
      film=FilmPlayer(self,root:assets,library:clipLibrary)
      film?.setVisible(window?.isVisible==true)
    }
  }
  @discardableResult func playMotion(_ key:String,loop:Bool=false,at clock:Double=ProcessInfo.processInfo.systemUptime)->Bool {
    if let book=motionBook,book.has(key),let motion=book.cue(key,loop:loop,at:clock),
       let neutral=book.textures["body"]?.image {
      cancelDeparture();motionGaze=nil;gaze=nil
      let marker=ClipPlayer(key:key,frames:[NSImage(cgImage:neutral,size:.zero)],atlas:neutral,
                            fps:60,start:clock,timeline:[0],loops:loop)
      marker.motionDuration=motion.first.seconds;activeClip=marker
      effect=nil;activeScene=nil;effectEnd=0
      host?.overrideUntil=loop ? .greatestFiniteMagnitude : clock+motion.first.seconds
      if let host,host.windowPet.isVisible{host.windowImage.display(self)}
      return true
    }
    return false
  }
  @discardableResult func playClip(_ key: String, loop: Bool = false) -> Bool {
    if film != nil {return requestFilm(key,loop:loop)}
    guard let root = clipRoot, let spec = clipLibrary?.clips[key], (1...48).contains(spec.frames)
    else { return false }
    let clock=ProcessInfo.processInfo.systemUptime
    if playMotion(key,loop:loop,at:clock) {return true}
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
    let steps = spec.timeline ?? Array(images.indices)
    guard !steps.isEmpty, steps.count <= 1800, steps.allSatisfy(images.indices.contains) else { return false }
    let anchors = spec.drawnCels ?? []
    guard anchors.isEmpty || (anchors.first == 0 && anchors.last == images.count-1 &&
                              anchors == Array(Set(anchors)).sorted() && anchors.allSatisfy(images.indices.contains)) else {return false}
    let now:Double
    if let skip=displayedClip?.compatibleEntry(in:images,anchors:anchors,timeline:steps,mirrored:mirrored) {
      cancelDeparture()
      now=clock-Double(skip)/fps
    } else {
      now=closeCurrentPose(at:clock)
    }
    activeClip = ClipPlayer(key:key,frames:images,atlas:cg,fps:fps,start:now,timeline:steps,loops:loop,
                            drawnCels:anchors,facingRight:mirrored)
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
