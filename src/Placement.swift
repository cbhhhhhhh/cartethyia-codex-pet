import AppKit

// A second presentation of the same event stream. It owns no profile or model.
final class WindowPet: NSImageView {
  weak var host: Host?
  private var lastPose = ""
  func display(_ sprite: Sprite) {
    let key = sprite.activeClip?.key ?? names[sprite.row]
    if key != lastPose, !lastPose.isEmpty, window?.isVisible == true,
       !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {
      wantsLayer = true
      let fade = CATransition()
      fade.type = .fade; fade.duration = 0.18
      layer?.add(fade, forKey:"pose")
    }
    lastPose = key
    image = sprite.currentImage
  }
  override func mouseDown(with event: NSEvent) { host?.useWindowPet = true; host?.tap() }
  override func menu(for event: NSEvent) -> NSMenu? { host?.useWindowPet = true; return host?.petMenu() }
}

extension Sprite {
  var currentImage: NSImage? {
    if let clip = activeClip { return clip.frames[clip.frame] }
    if let gaze, gazeImages.indices.contains(gaze) { return gazeImages[gaze] }
    guard frames.indices.contains(row), frames[row].indices.contains(index) else { return nil }
    return frames[row][index]
  }

  func blendFrom(_ old: NSImage?) {
    guard window?.isVisible == true, let image = old,
          !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion else { return }
    wantsLayer = true
    guard let layer else { return }
    let fading = CALayer()
    fading.frame = bounds
    fading.contents = image.cgImage(forProposedRect: nil, context: nil, hints: nil)
    fading.zPosition = 10
    CATransaction.begin()
    CATransaction.setDisableActions(true)
    layer.addSublayer(fading)
    let fade = CABasicAnimation(keyPath: "opacity")
    fade.fromValue = 1.0; fade.toValue = 0.0; fade.duration = 0.18
    fading.opacity = 0
    fading.add(fade, forKey: "blend")
    CATransaction.commit()
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.19) { fading.removeFromSuperlayer() }
  }
}

extension Host {
  func updatePlacement() {
    let mode = s.config.placement ?? "desktop"
    let needBounds = mode != "desktop" || s.config.hideFullscreen == true
    var codex: CGRect?
    var fullscreen = false
    if needBounds && !surfaceHidden, let front = NSWorkspace.shared.frontmostApplication {
      let app = front.processIdentifier == ProcessInfo.processInfo.processIdentifier ? previousFront : front
      if front.processIdentifier != ProcessInfo.processInfo.processIdentifier { previousFront = front }
      if let app, let screen = NSScreen.screens.first,
         let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements], kCGNullWindowID) as? [[String:Any]] {
        for w in windows where w[kCGWindowOwnerPID as String] as? Int32 == app.processIdentifier
          && w[kCGWindowLayer as String] as? Int == 0 {
          guard let box = w[kCGWindowBounds as String] as? NSDictionary,
                let raw = CGRect(dictionaryRepresentation: box), raw.width > 100, raw.height > 100 else { continue }
          let rect = CGRect(x:raw.minX,y:screen.frame.maxY-raw.maxY,width:raw.width,height:raw.height)
          if app.bundleIdentifier?.lowercased() == "com.openai.codex" { codex = rect }
          else if app.bundleIdentifier != "com.apple.finder" {
            fullscreen = NSScreen.screens.contains { rect.insetBy(dx:-1,dy:-1).contains($0.frame) }
          }
          break
        }
      }
    }
    applyPlacement(mode: mode, codex: codex, fullscreen: fullscreen)
  }

  func applyPlacement(mode: String, codex: CGRect?, fullscreen: Bool) {
    let anchor = codex.map { r in NSPoint(x:max(r.minX,r.maxX-overlay.frame.width-16),y:r.minY+12) }
    let desktop = mode != "codex" && !(s.config.hideFullscreen == true && fullscreen)
    let visible = !surfaceHidden && (desktop || anchor != nil)
    anchored = mode == "codex" ? anchor : nil
    if let anchored { overlay.setFrameOrigin(anchored) }
    if overlay.isVisible != visible {
      if visible { overlay.orderFrontRegardless() } else { stopFlight(); overlay.orderOut(nil); bubble?.orderOut(nil) }
      timers(visible); sendConfig()
    }
    if mode == "both", visible, let anchor {
      let size = overlay.frame.size
      if windowPet.contentView !== windowImage {
        windowPet.isOpaque = false; windowPet.backgroundColor = .clear; windowPet.hasShadow = false
        windowPet.level = .floating; windowPet.hidesOnDeactivate = false
        windowPet.collectionBehavior = [.canJoinAllSpaces,.fullScreenAuxiliary]
        windowImage.host = self; windowImage.imageScaling = .scaleAxesIndependently
        windowPet.contentView = windowImage
      }
      var frame = NSRect(origin:anchor,size:size)
      if frame.intersects(overlay.frame), let r = codex { frame.origin.x = r.minX+12 }
      if windowPet.frame != frame { windowPet.setFrame(frame,display:false) }
      if !windowPet.isVisible { windowPet.orderFrontRegardless() }
      windowImage.display(sprite)
    } else if windowPet.isVisible { windowPet.orderOut(nil); useWindowPet = false }
    if bubble?.isVisible == true { anchorCard() }
  }
}

extension Host: NSMenuDelegate {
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
