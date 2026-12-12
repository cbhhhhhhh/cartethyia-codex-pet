import AppKit

extension Host {
  @discardableResult func performClip(_ name: String, speak: Bool, remember: Bool = true) -> Bool {
    sprite.mirrored = !remember && facingRight
    if remember { completedTurn=false; neutralAfterEvent=true }
    guard let spec=sprite.clipLibrary?.clips[name] else {return false}
    if let film=sprite.film {
      let travel=spec.travel != nil && (remember || s.config.roaming == true) && overlay.isVisible && !sprite.held && s.status=="idle"
      // Left and right are separate performances. Flipping a complete shot
      // would also flip the cardigan embroidery at both neutral joins.
      var selected=name
      if travel,let other=spec.film?.opposite,let alternate=film.time.clips.first(where:{$0.value.film?.id==other}),
         let area=overlay.screen?.visibleFrame {
        let region=(s.config.placement=="codex" ? codexBounds : nil) ?? travelArea(on:area,body:overlay.frame,
          displays:NSScreen.screens.map(\.visibleFrame),locked:s.config.lockScreen==true)
        let right=region.maxX-overlay.frame.maxX,left=overlay.frame.minX-region.minX
        let preferred=remember ? spec.film?.facesRight==true : facingRight
        let naturalRight=spec.film?.facesRight==true
        let rightTake=naturalRight ? spec : alternate.value
        let leftTake=naturalRight ? alternate.value : spec
        let fitsRight=right>=(FilmPlayer.rect(overlay.frame).height/1.044)*(rightTake.film?.travelLength ?? 0.66)
        let fitsLeft=left>=(FilmPlayer.rect(overlay.frame).height/1.044)*(leftTake.film?.travelLength ?? 0.66)
        if !remember && !fitsLeft && !fitsRight {return false}
        let direction=fitsRight != fitsLeft ? fitsRight : fitsLeft ? preferred : right>left
        if direction != naturalRight {selected=alternate.key}
      }
      let actualKey=selected
      guard let take=film.time.clips[actualKey],sprite.requestFilm(actualKey,loop:false) else{return false}
      film.onEntry = { [weak self] actual in
        guard let self,actual==actualKey else{return}
        if travel,let path=take.travel {
          self.facingRight=take.film?.facesRight==true
          self.startClipTravel(path,name:actualKey,automatic:!remember,duration:Double(take.frames)/24,directionRight:self.facingRight)
        }
        if speak {self.speakForClip(name)}
      }
    } else if !sprite.playClip(name) {return false}
    if remember {
      routine=[];noticeTouch(name)
      recentPerformances=Array(([name]+recentPerformances.filter{$0 != name}).prefix(3))
      send(["op": "performed", "clip": name])
    }
    if sprite.film != nil {return true}
    if let travel = spec.travel, (remember || s.config.roaming == true), overlay.isVisible, !sprite.held, s.status == "idle" {
      startClipTravel(travel, name:name, automatic:!remember, duration: sprite.activeClip?.duration ?? 2.4)
    }
    if speak {speakForClip(name)}
    return true
  }
  private func speakForClip(_ name:String) {
    if uptime - lastCue >= 6 {
      let start = sprite.activeClip?.start
      DispatchQueue.main.asyncAfter(deadline: .now() + 0.66) { [weak self] in
        guard let self = self, self.sprite.activeClip?.start == start, !self.sleeping,
          !self.s.talking, !self.s.config.muted, self.s.status == "idle",
          self.bubble?.isVisible != true || self.card.mode == .speech else { return }
        self.send(["op":"action-line", "clip":name])
      }
    }
  }

  private func startClipTravel(_ motion: String, name: String, automatic: Bool, duration: Double, directionRight:Bool?=nil) {
    guard let screen = overlay.screen else { return }
    stopFlight()
    let start = overlay.frame.origin, size = overlay.frame.size
    let region = (s.config.placement == "codex" ? codexBounds : nil) ?? travelArea(on: screen.visibleFrame, body: overlay.frame,
                            displays: NSScreen.screens.map(\.visibleFrame), locked: s.config.lockScreen == true)
    let right = region.maxX - size.width - start.x, left = start.x - region.minX
    let direction: CGFloat = directionRight.map{$0 ? 1 : -1} ?? (right < 70 ? -1 : left < 70 ? 1 : (automatic ? facingRight : Bool.random()) ? 1 : -1)
    let cut=sprite.film?.time.clips[name]?.film
    let desired:CGFloat=cut.map{FilmPlayer.rect(overlay.frame).height/1.044*CGFloat($0.travelLength)} ?? (motion=="float" ? 70 : 126)
    let distance = min(desired, max(0, direction > 0 ? right : left))
    let rise = min(44.0, max(0, region.maxY - size.height - start.y))
    let begin = max(uptime,sprite.activeClip?.start ?? uptime)
    // Never turn a skipped recovery span into an instantaneous window jump.
    let segment=sprite.film?.segmentID
    var lastOffset = -1.0
    let timer = Timer(timeInterval:cut==nil ? 1/30 : 1/60, repeats: true) { [weak self] _ in
      guard let self else { return }
      let presenting=cut==nil ? self.sprite.activeClip?.key==name : self.sprite.film?.pose?.request.key==name
      guard presenting,segment==self.sprite.film?.segmentID,!self.sprite.held,!self.sleeping,self.overlay.isVisible,self.s.status=="idle"
        else {self.settle();return}
      let t=cut.map{$0.distance(at:self.sprite.film?.pose?.frame ?? 0)}
        ?? max(0,min(1,(self.uptime-begin)/duration))
      let offset=cut != nil ? t : motion == "return" ? sin(.pi*t) : t*t*(3-2*t)
      if cut != nil && lastOffset==offset {return}
      lastOffset=offset
      self.place(CGPoint(x:start.x + direction*distance*offset,
                         y:start.y + (motion == "float" ? rise * sin(.pi*t) : 0)))
      self.sharePose()
      if t >= 1 { self.settle() }
    }
    flight=timer;RunLoop.main.add(timer,forMode:.common)
  }
}
