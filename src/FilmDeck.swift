import AVFoundation
import AppKit

/// One hardware player and its two synchronized presentations. The portable
/// mask is a row-major, MSB-first 96×96 bit map for each frame. Testing
/// transparency never requires a second decoder or reading back GPU pixels.
final class FilmDeck {
  let start:FilmPosition, count:Int, full:Bool
  let player:AVPlayer
  let primary:AVPlayerLayer
  private var duplicate:AVPlayerLayer?
  private let masks:Data
  private(set) var sought=false
  var end:Int
  var onEnd:(()->Void)?
  private var observation:NSObjectProtocol?
  static func at(_ frame:Int)->CMTime {CMTime(value:Int64(frame),timescale:24)}
  init?(root:URL, spec:ClipSpec, at pos:FilmPosition, full:Bool) {
    guard let cut=spec.film,let file=full ? hdFile(root,cut.master) : localArt(root,cut.native),
          file.pathExtension=="mov",FileManager.default.fileExists(atPath:file.path),
          let mask=localArt(root,cut.mask),let data=try? Data(contentsOf:mask,options:.mappedIfSafe),
          data.count==spec.frames*1152 else{return nil}
    self.full=full;start=pos;count=spec.frames;end=count;masks=data
    player=AVPlayer(url:file)
    player.isMuted=true
    player.actionAtItemEnd = .pause
    player.automaticallyWaitsToMinimizeStalling=false
    primary=AVPlayerLayer(player:player)
    primary.opacity=0
    observation=NotificationCenter.default.addObserver(forName:AVPlayerItem.didPlayToEndTimeNotification,object:player.currentItem,queue:.main) { [weak self] _ in
      self?.onEnd?()
    }
    rewind()
  }
  // A looping deck can seek offscreen while its partner is presenting.
  // Keep at most two players, also when an interaction breaks the loop.
  func rewind() {
    sought=false
    end=count
    player.currentItem?.forwardPlaybackEndTime=Self.at(count)
    player.seek(to:Self.at(start.frame),toleranceBefore:.zero,toleranceAfter:.zero) { [weak self] ok in
      DispatchQueue.main.async {self?.sought=ok}
    }
  }
  var ready:Bool {sought && primary.isReadyForDisplay}
  var seconds:Double {
    let value=player.currentTime().seconds
    return value.isFinite ? max(Double(start.frame)/24,value) : Double(start.frame)/24
  }
  var frame:Int { min(end-1,max(start.frame,Int(floor(seconds*24+0.0001)))) }
  var position:FilmPosition {FilmPosition(request:start.request,frame:frame)}
  func contains(_ u:CGFloat,_ v:CGFloat)->Bool {
    guard (0..<1).contains(u),(0..<1).contains(v) else{return false}
    let x=Int(u*96),y=Int(v*96)
    return masks[frame*1152+y*12+x/8] & (128 >> (x%8)) != 0
  }
  func display(in parent:CALayer,rect:CGRect,copy:Bool,visible:Bool) {
    let layer:AVPlayerLayer
    if copy {
      if duplicate==nil {duplicate=AVPlayerLayer(player:player)}
      layer=duplicate!
    } else {layer=primary}
    if layer.superlayer !== parent {parent.addSublayer(layer)}
    layer.bounds=CGRect(origin:.zero,size:rect.size)
    layer.position=CGPoint(x:rect.midX,y:rect.midY)
    layer.setAffineTransform(CGAffineTransform(scaleX:start.request.flipped ? -1 : 1,y:1))
    layer.videoGravity = .resizeAspect
    layer.backgroundColor=NSColor.clear.cgColor
    layer.opacity=visible ? 1 : 0
  }
  func removeCopy() {duplicate?.removeFromSuperlayer();duplicate?.player=nil;duplicate=nil}
  func park() {
    onEnd=nil;player.pause()
    primary.opacity=0;primary.removeFromSuperlayer();removeCopy()
  }
  func stop() {
    if let observation {NotificationCenter.default.removeObserver(observation);self.observation=nil}
    onEnd=nil;player.pause()
    primary.removeFromSuperlayer();primary.player=nil;removeCopy()
    player.replaceCurrentItem(with:nil)
  }
  deinit {stop()}
}
