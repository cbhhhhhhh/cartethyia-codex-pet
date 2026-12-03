import AppKit
import AVFoundation

/// Only the timeline chooses cuts. AVFoundation plays each continuous span
/// on its media clock. The next layer becomes visible in a single transaction
/// after its first frame is ready. A slow seek leaves the old drawing in place.
final class FilmPlayer {
  weak var owner:Sprite?
  let root:URL, states:[String:String]
  private(set) var time:FilmTimeline
  private(set) var stamp:Int64=0
  private(set) var segmentID:UInt64=0
  private(set) var looking:Int?
  private var wantedLook:Int?
  private var current:FilmDeck?, incoming:FilmDeck?, parked:FilmDeck?
  private var timer:Timer?
  private var restingUntil=0.0
  private var visible=false, stoppedAtEnd=false, waitSince=0.0
  private var failed=Set<String>()
  private var lastClock=0.0, lastFrame = -1
  private var clock:Double {ProcessInfo.processInfo.systemUptime}
  private var full:Bool {owner?.host?.s.config.fullResolution==true}
  var pose:FilmPosition? {current?.position ?? time.shown}
  var speed:Double {time.rate}
  var resting:Bool {restingUntil>0}
  var onEntry: ((String)->Void)?
  var visibleOrStaged:Bool {visible}
  func canPlay(_ key:String) -> Bool {!failed.contains(key) && !failed.contains(time.idle.key)}
  var playingMaster:Bool {current?.full==true}
  var active:Bool {visible && (current != nil || incoming != nil)}
  var hasFrame:Bool {current != nil}
  init?(_ owner:Sprite,root:URL,library:ClipLibrary) {
    guard let states=library.states,let idle=states["idle"],library.clips[idle]?.film != nil,
          library.clips.values.allSatisfy({$0.film != nil && $0.fps==24 && (2...720).contains($0.frames)})
    else {return nil}
    self.owner=owner;self.root=root;self.states=states
    time=FilmTimeline(clips:library.clips,idle:idle)
  }
  deinit {timer?.invalidate()}
  func setVisible(_ show:Bool) {
    guard visible != show else{return}
    visible=show
    timer?.invalidate();timer=nil
    if !show {
      if let current {time.observe(current.position)}
      current?.stop();current=nil;discardIncoming();parked?.stop();parked=nil
      looking=nil;wantedLook=nil;lastFrame = -1;restingUntil=0
      return
    }
    guard canPlay(time.wanted.key) else{return}
    prepare(time.shown ?? time.next)
    service()
  }
  func request(_ req:FilmRequest) {
    guard !failed.contains(req.key) else{return}
    wantedLook=nil;looking=nil;restingUntil=0
    if let current {time.observe(current.position)}
    time.request(req)
    if time.shown==nil || !visible {
      if !visible {time.resumeAtRequestedEntry();return}
      prepare(time.next)
    }
    if current != nil {planSpan()}
    service()
  }
  func look(_ direction:Int?) {
    guard wantedLook != direction else{return}
    wantedLook=direction
    if looking != nil {
      looking=direction;paint()
      if direction==nil {restingUntil=0;planSpan();service()}
    } else if visible {service()}
  }
  private func later(_ seconds:Double) {
    timer?.invalidate()
    let t=Timer(timeInterval:max(0.003,seconds),repeats:false){[weak self] _ in self?.service()}
    timer=t;RunLoop.main.add(t,forMode:.common)
  }
  private func discardIncoming() {
    incoming?.stop();incoming=nil;waitSince=0
  }
  private func prepare(_ pos:FilmPosition) {
    guard incoming?.start != pos || incoming?.full != full else{return}
    discardIncoming()
    let deck:FilmDeck
    if let spare=parked,spare.start==pos,spare.full==full {
      parked=nil;deck=spare;deck.rewind()
    } else {
      parked?.stop();parked=nil
      guard let spec=time.clips[pos.request.key],let next=FilmDeck(root:root,spec:spec,at:pos,full:full) else {
        fail(pos.request.key);return
      }
      deck=next
    }
    incoming=deck
    deck.onEnd={ [weak self,weak deck] in
      guard let self,let deck,self.current===deck,deck.seconds*24>=Double(deck.end)-0.15 else{return}
      self.stoppedAtEnd=true;self.service()
    }
    paint()
  }
  private func planSpan() {
    guard let current else{return}
    time.observe(current.position)
    let limit=time.segmentEnd()
    current.end=limit
    current.player.currentItem?.forwardPlaybackEndTime=FilmDeck.at(limit)
    stoppedAtEnd=current.seconds*24>=Double(limit)-0.01
    if !stoppedAtEnd && looking==nil {current.player.playImmediately(atRate:Float(speed))}
    lastClock=clock;lastFrame=current.frame
    syncStamp()
    // A new request may supersede a prefetched loop.
    if let incoming,incoming.start != following(current) {discardIncoming()}
    paint()
  }
  private func following(_ deck:FilmDeck)->FilmPosition {
    var t=time
    t.observe(FilmPosition(request:deck.start.request,frame:deck.end-1))
    return t.next
  }
  private func syncStamp() {
    guard let current else{return}
    stamp=Int64(((Date().timeIntervalSince1970-current.seconds/speed)*1000).rounded())
  }
  private func activate(_ deck:FilmDeck) {
    let previous=current
    let ending=previous != nil && !time.leaving && previous?.start.request.mode == .once && deck.start.frame==0
    if previous==nil, time.shown==deck.start {time.observe(deck.start)}
    else {time.present(deck.start)}
    segmentID &+= 1
    current=deck;incoming=nil;waitSince=0
    CATransaction.begin();CATransaction.setDisableActions(true)
    if let previous,previous.start==deck.start,previous.full==deck.full,!time.leaving {
      previous.park();parked=previous
    } else {previous?.stop()}
    if owner?.host != nil && deck.start.request==time.idle && deck.start.frame==0 && !time.leaving {
      // Let the character settle between breaths. A click can leave this
      // neutral pose immediately. No decoder or timer runs at frame rate.
      restingUntil=clock+Double.random(in:4.5...7.5)
      stoppedAtEnd=false;syncStamp();paint()
    } else if previous==nil && deck.start.frame==0 {
      // A cold layer may take a display refresh to appear. Commit its
      // neutral first image before starting the media clock, even when the
      // first window layout is expensive. Warm handoffs have no extra hold.
      restingUntil=clock+0.016
      stoppedAtEnd=false;syncStamp();paint()
    } else {restingUntil=0;planSpan()}
    CATransaction.commit()
    owner?.needsDisplay=true
    if ending {owner?.filmFinished()}
    if deck.start.frame==0 && deck.start.request==time.wanted {
      let callback=onEntry;onEntry=nil;callback?(deck.start.request.key)
    }
  }
  private func service() {
    timer?.invalidate();timer=nil
    guard visible,looking==nil else{return}
    if let deck=current {
      let pos=deck.position
      time.observe(pos)
      if deck.player.status == .failed || deck.player.currentItem?.status == .failed {fail(pos.request.key);return}
      let rests=time.clips[time.idle.key]?.film?.restFrames ?? [0]
      if let wantedLook,time.wanted==time.idle,pos.request==time.idle,rests.contains(pos.frame) {
        deck.player.pause();looking=wantedLook;paint();return
      }
      if resting {
        if clock<restingUntil {later(restingUntil-clock);return}
        restingUntil=0;planSpan()
      }
      if pos.frame != lastFrame {lastFrame=pos.frame;lastClock=clock}
      let remaining=(Double(deck.end)/24-deck.seconds)/speed
      if !stoppedAtEnd && remaining>0.0005 {
        if clock-lastClock>3 {fail(pos.request.key);return}
        if remaining<0.6 {prepare(following(deck))}
        // Wake at the next relevant pose. No frame-rate UI timer in idle.
        var wait=remaining>0.6 ? min(1.0,remaining-0.5) : remaining+0.008
        if wantedLook != nil && pos.request==time.idle {
          let next=rests.first(where:{$0>pos.frame}) ?? deck.end
          wait=min(wait,max(0.01,Double(next)/24-deck.seconds+0.004))
        }
        later(wait);return
      }
      stoppedAtEnd=true
      prepare(following(deck))
    }
    guard let next=incoming else{return}
    if next.ready {
      activate(next)
      if visible {later(0.035)}
    } else {
      if waitSince==0 {waitSince=clock}
      if clock-waitSince>4 || next.player.status == .failed || next.player.currentItem?.status == .failed {
        fail(next.start.request.key)
      } else {later(0.008)}
    }
  }
  private func fail(_ key:String) {
    failed.insert(key)
    owner?.host?.s.health="动画「"+key+"」读取失败，请在角色库检查角色包或切回经典版。"
    timer?.invalidate();current?.stop();current=nil;discardIncoming();parked?.stop();parked=nil
    time.request(time.idle);time.resumeAtRequestedEntry();onEntry=nil
    if !failed.contains(time.idle.key) {prepare(time.next);later(0.016)}
    owner?.filmFinished();owner?.needsDisplay=true
  }
  func paint() {
    guard let owner else{return}
    owner.showFilm()
    if let host=owner.host,host.windowPet.isVisible {host.windowImage.display(owner)}
    else {current?.removeCopy();incoming?.removeCopy()}
  }
  // Preserve the same apparent height as the classic sprite, but reserve
  // the complete square for the edges of props, flowers and landing effects.
  static func windowSize(_ height:CGFloat,film:Bool)->CGSize {
    let side=height*1.044
    return film ? CGSize(width:side,height:side) : CGSize(width:height*192/208,height:height)
  }
  static func rect(_ bounds:CGRect) -> CGRect {
    let side=min(bounds.width,bounds.height)
    return CGRect(x:bounds.midX-side/2,y:bounds.minY,width:side,height:side)
  }
  static func gazeRect(_ bounds:CGRect) -> CGRect {
    let box=rect(bounds),h=box.height/1.044,w=h*192/208
    return CGRect(x:box.midX-w/2,y:box.minY+h*0.068,width:w,height:h)
  }
  func draw(_ layer:CALayer,bounds:CGRect,copy:Bool=false) {
    CATransaction.begin();CATransaction.setDisableActions(true);defer{CATransaction.commit()}
    layer.removeAnimation(forKey:"frames");layer.setAffineTransform(.identity)
    layer.frame=bounds;layer.contentsRect=CGRect(x:0,y:0,width:1,height:1)
    layer.contentsGravity = .resize
    if let looking,let owner,owner.gazeImages.indices.contains(looking) {
      layer.frame=Self.gazeRect(bounds)
      layer.contents=owner.gazeImages[looking].cgImage(forProposedRect:nil,context:nil,hints:nil)
    } else {layer.contents=nil}
    current?.display(in:layer,rect:Self.rect(bounds),copy:copy,visible:looking==nil)
    incoming?.display(in:layer,rect:Self.rect(bounds),copy:copy,visible:false)
  }
  func hit(_ p:CGPoint,in bounds:CGRect) -> Bool {
    if let looking,let mask=owner?.baseMask {
      let gaze=Self.gazeRect(bounds)
      guard gaze.contains(p) else{return false}
      let x=min(191,max(0,Int((p.x-gaze.minX)/gaze.width*192)))
      let y=min(207,max(0,Int((gaze.maxY-p.y)/gaze.height*208)))
      return mask.contains(x:(looking%8)*192+x,y:(9+looking/8)*208+y)
    }
    let rect=Self.rect(bounds)
    let u=(p.x-rect.minX)/rect.width
    return current?.contains(pose?.request.flipped==true ? 1-u : u,(rect.maxY-p.y)/rect.height) ?? false
  }
}


extension Sprite {
  func showFilm() {
    guard let film else{return}
    wantsLayer=true
    if let backing=layer,clipLayer.superlayer !== backing {
      backing.addSublayer(clipLayer);needsDisplay=true
    }
    film.draw(clipLayer,bounds:bounds)
    lastPoseRect=bounds;lastPoseTransform = .identity
  }
  func filmFinished() {
    guard let film,film.time.wanted==film.time.idle else{return}
    guard let host else{return}
    activeClip=nil;row=0;index=0
    host.overrideUntil=0
    host.nextIdleAction=host.uptime+2.7
    host.neutralAfterEvent=false
    if !host.sleeping && !host.leased && !["idle","success","error"].contains(host.presentedWork) {
      host.workPose()
    }
  }
  @discardableResult func requestFilm(_ key:String,loop:Bool,base:Bool=false,flip:Bool=false) -> Bool {
    guard let film,film.canPlay(key),let spec=clipLibrary?.clips[key],spec.film != nil,
          let atlas=frames.first?.first?.cgImage(forProposedRect:nil,context:nil,hints:nil) else{return false}
    let mode:FilmRequest.Mode = host==nil ? .preview : loop ? .hold : .once
    let target=FilmRequest(key:key,mode:mode,flipped:flip)
    film.onEntry=nil;gaze=nil;motionGaze=nil
    film.request(target)
    effect=nil;activeScene=nil;effectEnd=0
    if base && key==film.time.idle.key {
      activeClip=nil;host?.overrideUntil=0
    } else {
      let marker=ClipPlayer(key:key,frames:[frames[0][0]],atlas:atlas,fps:24,
                            start:ProcessInfo.processInfo.systemUptime,timeline:[0],loops:loop)
      marker.motionDuration=Double(spec.frames)/24
      activeClip=marker
      // Let the real playhead release a one-shot, including time spent
      // finishing its predecessor. The finite deadline is a watchdog.
      if let host {host.overrideUntil=loop ? .greatestFiniteMagnitude : host.uptime+65}
    }
    return true
  }
}
