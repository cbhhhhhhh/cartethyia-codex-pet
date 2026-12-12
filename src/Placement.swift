import AppKit

// A second presentation of the same event stream. It owns no profile or model.
final class WindowPet: NSImageView {
  weak var host: Host?
  private let framesLayer = CALayer()
  private let motionSurface=MotionSurface()
  private var lastStart = -1.0
  func display(_ sprite: Sprite) {
    if let film=sprite.film {
      motionSurface.stop()
      wantsLayer=true
      if framesLayer.superlayer==nil {layer?.addSublayer(framesLayer)}
      lastStart=0;image=nil
      film.draw(framesLayer,bounds:bounds,copy:true)
      return
    }
    if let motion=sprite.motionBook?.plan {
      wantsLayer=true
      if let backing=layer {
        if framesLayer.superlayer != nil {framesLayer.removeFromSuperlayer();framesLayer.removeAllAnimations()}
        image=nil;lastStart=motion.start;motionSurface.show(motion,in:backing,size:bounds.size)
      };return
    }
    motionSurface.stop()
    if let clip = sprite.displayedClip {
      CATransaction.begin(); CATransaction.setDisableActions(true)
      defer { CATransaction.commit() }
      wantsLayer = true
      if framesLayer.superlayer == nil { layer?.addSublayer(framesLayer) }
      framesLayer.bounds = CGRect(origin:.zero,size:bounds.size)
      framesLayer.position = CGPoint(x:bounds.midX,y:bounds.midY)
      framesLayer.setAffineTransform(CGAffineTransform(scaleX:clip.facingRight ? -1 : 1,y:1))
      if lastStart != clip.start {
        lastStart = clip.start; image = nil
        clip.install(on:framesLayer,scale:window?.backingScaleFactor ?? 2)
      }
    } else {
      stopPlayback()
      image = sprite.currentImage
    }
  }
  func stopPlayback() {
    motionSurface.stop()
    guard lastStart >= 0 else { return }
    framesLayer.removeAllAnimations(); framesLayer.contents=nil
    framesLayer.removeFromSuperlayer(); lastStart = -1
  }
  var origin = CGPoint.zero, start = CGPoint.zero
  var trail = PointerTrail(), dragging = false, held = false, sling = false
  override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
  override func mouseDown(with event: NSEvent) {
    guard let host, let window else { return }
    host.useWindowPet = true
    if event.modifierFlags.contains(.control) { NSMenu.popUpContextMenu(host.petMenu(), with: event, for: self); return }
    host.revokeLease(); host.stopFlight()
    start = window.convertPoint(toScreen: event.locationInWindow)
    origin = window.frame.origin; dragging = false; held = true; sling = event.clickCount >= 2
    trail.reset(start,event.timestamp)
  }
  override func mouseDragged(with event: NSEvent) {
    guard held, let window, let host else { return }
    let point = window.convertPoint(toScreen: event.locationInWindow)
    trail.append(point,event.timestamp)
    if !dragging && hypot(point.x-start.x,point.y-start.y)>3 { dragging=true; host.dragPose() }
    if dragging { host.place(CGPoint(x:origin.x+point.x-start.x,y:origin.y+point.y-start.y),copy:true) }
  }
  override func mouseUp(with event: NSEvent) {
    guard held, let host, let window else { return }
    held = false
    let point = window.convertPoint(toScreen: event.locationInWindow)
    let power = host.s.config.throwForce ?? 1
    if !dragging { host.tap(); return }
    if sling && hypot(start.x-point.x,start.y-point.y)>16 {
      let k = 1200*power/max(1,bounds.width*0.6)
      host.fling(CGVector(dx:(start.x-point.x)*k,dy:(start.y-point.y)*k),copy:true)
    } else if let v = trail.launch(at:point,time:event.timestamp,force:power) { host.fling(v,copy:true) }
    else { host.releaseFilm(landing:true);host.settle(copy:true) }
  }
  override func menu(for event: NSEvent) -> NSMenu? { host?.useWindowPet = true; return host?.petMenu() }
}

extension Sprite {
  var currentImage: NSImage? {
    if let motion=motionBook?.plan {
      return NSImage(size:NSSize(width:288,height:312),flipped:false){rect in
        guard let ctx=NSGraphicsContext.current?.cgContext else{return false}
        motion.draw(in:ctx,rect:rect,at:ProcessInfo.processInfo.systemUptime);return true
      }
    }
    if let clip = displayedClip { return clip.frames[clip.frame] }
    if let gaze, gazeImages.indices.contains(gaze) { return gazeImages[gaze] }
    guard frames.indices.contains(row), frames[row].indices.contains(index) else { return nil }
    return frames[row][index]
  }

}

func confinedOrigin(_ p: CGPoint, size: CGSize, area: CGRect) -> CGPoint {
  CGPoint(x:max(area.minX,min(p.x,area.maxX-size.width)), y:max(area.minY,min(p.y,area.maxY-size.height)))
}
func relativeOrigin(_ p: CGPoint, size: CGSize, area: CGRect) -> CGPoint {
  CGPoint(x:(p.x-area.minX)/max(1,area.width-size.width), y:(p.y-area.minY)/max(1,area.height-size.height))
}
func occupiesDisplay(_ rect: CGRect, screen: CGRect, visible: CGRect, insetTop: CGFloat) -> Bool {
  let t: CGFloat = 3
  guard rect.minX<=screen.minX+t, rect.maxX>=screen.maxX-t, rect.minY<=screen.minY+t else { return false }
  if rect.maxY >= screen.maxY-t { return true }
  // Some notch-aware apps use the safe rectangle in a native fullscreen Space.
  return insetTop>0 && rect.maxY>=screen.maxY-insetTop-t && abs(rect.minY-visible.minY)>t
}
extension Host {
  func updatePlacement() {
    let mode = s.config.placement ?? "desktop"
    var codex: CGRect?, fullscreen = false
    if !surfaceHidden, mode != "off", mode != "desktop" || s.config.hideFullscreen == true,
       let front = NSWorkspace.shared.frontmostApplication, let primary = NSScreen.screens.first {
      let ownPID = ProcessInfo.processInfo.processIdentifier
      let app = front.processIdentifier == ownPID ? previousFront : front
      if front.processIdentifier != ownPID { previousFront = front }
      if let app {
        let rows = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],0) as? [[String:Any]] ?? []
        let isCodex = app.bundleIdentifier?.lowercased() == "com.openai.codex"
        let screens = NSScreen.screens
        for w in rows where w[kCGWindowOwnerPID as String] as? Int32 == app.processIdentifier {
          guard (w[kCGWindowAlpha as String] as? Double ?? 1)>0.01,
                let layer = w[kCGWindowLayer as String] as? Int, layer >= 0,
                let box = w[kCGWindowBounds as String] as? NSDictionary,
                let raw = CGRect(dictionaryRepresentation:box), raw.width>90, raw.height>70 else { continue }
          let rect = CGRect(x:raw.minX,y:primary.frame.maxY-raw.maxY,width:raw.width,height:raw.height)
          if isCodex {
            if codex == nil && layer == 0 { codex = rect }
          } else if screens.contains(where:{ occupiesDisplay(rect,screen:$0.frame,visible:$0.visibleFrame,insetTop:$0.safeAreaInsets.top) }) {
            fullscreen = true
          }
        }
        if !isCodex, !fullscreen, s.config.hideFullscreen == true {
          // Browser video and some games put the fullscreen surface in a separate helper process.
          // Consider the frontmost substantial window on this pet's display. A covered background
          // window cannot qualify. Window titles, screenshots and private Space APIs aren't needed.
          if let screen=overlay.screen {
            for row in rows {
              guard let pid=row[kCGWindowOwnerPID as String] as? Int32, pid != ownPID,
                    let level=row[kCGWindowLayer as String] as? Int, (0...30).contains(level),
                    (row[kCGWindowAlpha as String] as? Double ?? 1) > 0.05,
                    let box=row[kCGWindowBounds as String] as? NSDictionary,
                    let raw=CGRect(dictionaryRepresentation:box) else { continue }
              let rect=CGRect(x:raw.minX,y:primary.frame.maxY-raw.maxY,width:raw.width,height:raw.height)
              let visible=rect.intersection(screen.frame)
              if visible.isNull || visible.width<screen.frame.width*0.4 || visible.height<screen.frame.height*0.4 { continue }
              let owner=row[kCGWindowOwnerName as String] as? String ?? ""
              if ["Dock","Window Server","WindowManager","Control Center","Notification Center","loginwindow"].contains(owner) { continue }
              fullscreen=occupiesDisplay(rect,screen:screen.frame,visible:screen.visibleFrame,insetTop:screen.safeAreaInsets.top)
              break
            }
          }
          fullscreen = fullscreen || NSApp.currentSystemPresentationOptions.contains(.fullScreen)
          if !fullscreen && AXIsProcessTrusted() {
            var window: CFTypeRef?, flag: CFTypeRef?
            let owner = AXUIElementCreateApplication(app.processIdentifier)
            AXUIElementSetMessagingTimeout(owner,0.10)
            if AXUIElementCopyAttributeValue(owner,kAXFocusedWindowAttribute as CFString,&window) == .success,
               let window, CFGetTypeID(window)==AXUIElementGetTypeID(),
               AXUIElementCopyAttributeValue(window as! AXUIElement,"AXFullScreen" as CFString,&flag) == .success {
              fullscreen = flag as? Bool == true
            }
          }
        }
      }
    }
    applyPlacement(mode:mode,codex:codex,fullscreen:fullscreen)
  }

  func applyPlacement(mode: String, codex: CGRect?, fullscreen: Bool) {
    let changed = mode != previousPlacement
    if changed {
      stopFlight()
      if mode == "off" {
        revokeLease(); dismissHover(); dictation.cancel(); pendingNotices.removeAll(); heldSpeech.removeAll()
        if !previousPlacement.isEmpty && previousPlacement != "off" && s.config.previousVisiblePlacement != previousPlacement {
          let old = previousPlacement
          previousPlacement = mode
          s.config.previousVisiblePlacement = old
        }
      }
      previousPlacement = mode
    }
    let h = max(88,min(288,s.config.size))
    let normal = FilmPlayer.windowSize(h,film:sprite.film != nil)
    let area = codex.flatMap { rect -> CGRect? in
      // Clip to the visible monitor if the owner window is partly off-screen.
      let intersections = NSScreen.screens.map { rect.intersection($0.frame) }.filter { !$0.isNull && $0.width>0 && $0.height>0 }
      return intersections.max { $0.width*$0.height < $1.width*$1.height }
    }
    codexBounds = area
    let attachedSize: CGSize = area.map {
      let k=min(1,min($0.width/normal.width,$0.height/normal.height))
      return CGSize(width:normal.width*k,height:normal.height*k)
    } ?? normal
    let desktop = mode != "off" && mode != "codex" && !(s.config.hideFullscreen == true && fullscreen)
    let visible = !desk.meeting && !surfaceHidden && mode != "off" && (desktop || mode == "codex" && area != nil)
    let size = mode == "codex" ? attachedSize : normal
    if overlay.frame.size != size { overlay.setContentSize(size) }
    func attachedPosition(_ rect: CGRect, _ size: CGSize) -> CGPoint {
      let fraction = attachedFraction ?? s.config.codexX.flatMap { x in s.config.codexY.map { CGPoint(x:x,y:$0) } }
      if let fraction {
        return confinedOrigin(CGPoint(x:rect.minX+fraction.x*(rect.width-size.width),y:rect.minY+fraction.y*(rect.height-size.height)),size:size,area:rect)
      }
      var p = confinedOrigin(CGPoint(x:rect.maxX-size.width-16,y:rect.minY+12),size:size,area:rect)
      if mode=="both" && CGRect(origin:p,size:size).intersects(overlay.frame) { p.x=rect.minX }
      return p
    }
    if mode == "codex", let area {
      let p = attachedPosition(area,size)
      if overlay.frame.origin != p { overlay.setFrameOrigin(p) }
    } else if changed && desktop { place(CGPoint(x:s.config.x,y:s.config.y)) }
    if overlay.isVisible != visible {
      if visible { overlay.orderFrontRegardless() } else {
        stopFlight(); overlay.orderOut(nil); bubble?.orderOut(nil); galleryPreview?.orderOut(nil)
      }
      timers(visible); sendConfig()
    }
    if mode == "both", visible, let area {
      if windowPet.contentView !== windowImage {
        windowPet.isOpaque=false; windowPet.backgroundColor = .clear; windowPet.hasShadow=false
        windowPet.level = .floating; windowPet.hidesOnDeactivate=false
        windowPet.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary]
        windowImage.host=self; windowImage.imageScaling = .scaleAxesIndependently
        windowPet.contentView=windowImage
      }
      let frame=NSRect(origin:attachedPosition(area,attachedSize),size:attachedSize)
      if windowPet.frame != frame { windowPet.setFrame(frame,display:false) }
      if !windowPet.isVisible { windowPet.orderFrontRegardless() }
      windowImage.display(sprite)
    } else if windowPet.isVisible {
      if flightIsCopy { stopFlight() }
      windowPet.orderOut(nil); windowImage.stopPlayback(); windowImage.held=false; useWindowPet=false
    }
    if visible, showingWork && bubble?.isVisible != true { showWorkCaption() }
    if bubble?.isVisible == true { anchorCard() }
    if badgePanel?.isVisible==true || deskPanel?.isVisible==true {updateBadge()}
  }
}

extension Host: NSMenuDelegate {
  // Legacy packs have no posters. Decode only the submenu the user
  // actually opens, and keep a tiny thumbnail rather than the wide atlas.
  func menuWillOpen(_ menu:NSMenu) {
    guard sprite.film==nil,let root=sprite.clipRoot else{return}
    for item in menu.items where item.image==nil {
      guard let cmd=item.representedObject as? String,cmd.hasPrefix("clip:"),
            let spec=sprite.clipLibrary?.clips[String(cmd.dropFirst(5))],(1...48).contains(spec.frames),
            let url=localArt(root,spec.file) else{continue}
      if let image=menuPosters.object(forKey:url as NSURL) {item.image=image;continue}
      autoreleasepool {
        guard let src=CGImageSourceCreateWithURL(url as CFURL,nil),
              let sheet=CGImageSourceCreateImageAtIndex(src,0,nil) else{return}
        let width=sheet.width/spec.frames
        let frame=spec.timeline.flatMap{$0.isEmpty ? nil : $0[$0.count/2]} ?? spec.frames/2
        guard let cell=sheet.cropping(to:CGRect(x:width*frame,y:0,width:width,height:sheet.height)),
              let ctx=CGContext(data:nil,width:72,height:78,bitsPerComponent:8,bytesPerRow:0,
                space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue) else{return}
        ctx.interpolationQuality = .high
        ctx.draw(cell,in:CGRect(x:0,y:0,width:72,height:78))
        if let thumb=ctx.makeImage() {
          let image=NSImage(cgImage:thumb,size:NSSize(width:32,height:35))
          menuPosters.setObject(image,forKey:url as NSURL);item.image=image
        }
      }
    }
  }
  func menu(_ menu: NSMenu, willHighlight item: NSMenuItem?) {
    galleryPreview?.orderOut(nil)
    guard let cmd = item?.representedObject as? String, cmd.hasPrefix("picture:"),
          let pic = s.pictures.first(where: { $0.id == String(cmd.dropFirst(8)) }),
          let image = pic.thumbnail(size: 230) else { return }
    let mouse = NSEvent.mouseLocation
    guard let area = NSScreen.screens.first(where: {$0.frame.contains(mouse)})?.visibleFrame else { return }
    let panel = galleryPreview ?? NSPanel(contentRect:.zero, styleMask:[.borderless,.nonactivatingPanel], backing:.buffered,defer:false)
    galleryPreview = panel
    panel.level = .popUpMenu; panel.ignoresMouseEvents = true; panel.hasShadow = true
    let view = NSImageView(image:image); view.imageScaling = .scaleProportionallyUpOrDown
    panel.contentView = view
    let x = mouse.x+menu.size.width+220 < area.maxX ? mouse.x+menu.size.width : mouse.x-menu.size.width-210
    panel.setFrame(NSRect(x:max(area.minX,min(x,area.maxX-208)),y:max(area.minY,min(mouse.y-98,area.maxY-208)),width:208,height:208),display:true)
    panel.orderFrontRegardless()
  }
  func menuDidClose(_ menu: NSMenu) { galleryPreview?.orderOut(nil) }
}
