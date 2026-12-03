import AppKit
import QuartzCore

func exercise022() {
  host.s.config.notifications=false
  host.s.config.randomActions=false
  host.placementTimer?.invalidate(); host.placementTimer=nil
  let screen=NSScreen.main!.visibleFrame
  let owner=screen.insetBy(dx:floor(screen.width*0.17),dy:floor(screen.height*0.16)).integral
  host.s.config.placement="codex"
  host.applyPlacement(mode:"codex",codex:owner,fullscreen:false)
  // Use real WindowServer bounds for both window shapes even when the login screen owns the active Space.
  let display=NSScreen.main!
  let probe=NSWindow(contentRect:owner,styleMask:.borderless,backing:.buffered,defer:false)
  probe.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary]
  probe.orderFrontRegardless()
  func realCover(_ rect:CGRect) -> Bool? {
    probe.setFrame(rect,display:true); probe.displayIfNeeded(); CATransaction.flush()
    let deadline=host.uptime+0.7
    while host.uptime<deadline {
      spin(0.025)
      let rows=CGWindowListCopyWindowInfo(.optionIncludingWindow,CGWindowID(probe.windowNumber)) as? [[String:Any]]
      guard let data=rows?.first?[kCGWindowBounds as String] as? NSDictionary,
            let raw=CGRect(dictionaryRepresentation:data) else { continue }
      let frame=CGRect(x:raw.minX,y:NSScreen.screens.first!.frame.maxY-raw.maxY,width:raw.width,height:raw.height)
      // WindowServer reports the previous commit while a frame transaction is in flight.
      guard abs(frame.width-rect.width)<4 && abs(frame.height-rect.height)<4 else { continue }
      return occupiesDisplay(frame,screen:display.frame,visible:display.visibleFrame,insetTop:display.safeAreaInsets.top)
    }
    return nil
  }
  check(realCover(owner)==false && realCover(display.frame)==true && realCover(owner)==false,"windowserver_real_borderless_geometry_normal_full_normal")
  probe.orderOut(nil)
  let stored=CGPoint(x:host.s.config.x,y:host.s.config.y)
  let size=host.overlay.frame.size
  for x in [owner.minX-400,owner.maxX+400] {
    for y in [owner.minY-400,owner.maxY+400] {
      host.place(CGPoint(x:x,y:y))
      check(owner.insetBy(dx:-0.51,dy:-0.51).contains(host.overlay.frame),"window_clamps_corner_\(x>owner.minX)_\(y>owner.minY)")
    }
  }
  let start=CGPoint(x:owner.minX+45,y:owner.midY-size.height/2)
  host.place(start)
  host.applyPlacement(mode:"codex",codex:owner,fullscreen:false)
  check(abs(start.x-host.overlay.frame.minX)<1.1 && abs(start.y-host.overlay.frame.minY)<1.1,"placement_poll_keeps_drag_position")
  let mouseStart=CGPoint(x:host.overlay.frame.midX,y:host.overlay.frame.midY)
  host.sprite.mouseDown(with:mouse(.leftMouseDown,mouseStart))
  let to=CGPoint(x:mouseStart.x+65,y:mouseStart.y+12)
  host.sprite.mouseDragged(with:mouse(.leftMouseDragged,to))
  spin(0.23)
  host.sprite.mouseUp(with:mouse(.leftMouseUp,to)); host.applyPlacement(mode:"codex",codex:owner,fullscreen:false)
  check(host.flight==nil && abs(host.overlay.frame.midX-to.x)<2,"slow_drag_parks_inside_codex")
  check(abs((host.s.config.codexX ?? -1)-(host.attachedFraction?.x ?? -2))<0.001 && stored.x==host.s.config.x,"independent_saved_positions")
  let near=CGPoint(x:owner.maxX-size.width-19,y:owner.midY-size.height/2)
  host.place(near); host.fling(CGVector(dx:1200,dy:80))
  var reversed=false, escaped=false
  let deadline=host.uptime+0.55
  while host.uptime<deadline {
    spin(0.02)
    if host.overlay.frame.minX < near.x-3 { reversed=true }
    if !owner.insetBy(dx:-1,dy:-1).contains(host.overlay.frame) { escaped=true }
  }
  host.stopFlight()
  check(reversed && !escaped,"fling_rebounds_inside_owner")
  let fraction=host.attachedFraction!
  let resized=owner.insetBy(dx:20,dy:20).offsetBy(dx:7,dy:6)
  host.applyPlacement(mode:"codex",codex:resized,fullscreen:false)
  let actual=relativeOrigin(host.overlay.frame.origin,size:size,area:resized)
  check(abs(actual.x-fraction.x)<0.02 && abs(actual.y-fraction.y)<0.02,"resized_owner_keeps_relative_position")
  host.s.config.placement="both"; host.applyPlacement(mode:"both",codex:owner,fullscreen:false)
  let desk=host.overlay.frame
  host.place(CGPoint(x:owner.minX+22,y:owner.minY+36),copy:true)
  check(host.overlay.frame==desk && abs(host.windowPet.frame.minX-owner.minX-22)<2,"second_pet_drags_independently")

  let plan=host.sprite.behavior!
  host.sprite.pose("idle"); host.impact(450)
  check(host.sprite.activeClip == nil,"gentle_contact_keeps_pose")
  host.impact(1800)
  check(plan.impacts!.contains(host.sprite.activeClip!.key),"fast_wall_collision_plays_reaction")
  let onImpact=host.sprite.activeClip!.start
  host.impact(1500)
  check(host.sprite.activeClip!.start==onImpact,"second_contact_keeps_current_impact")
  let spec=try! JSONSerialization.jsonObject(with:Data(contentsOf:Bundle.main.resourceURL!.appendingPathComponent("behavior-fixture.json"))) as! [String:Any]
  for values in spec["rolls"] as! [[Any]] {
    let expected=values[2] as! String
    check(plan.next(roll:values[0] as! Double,categoryRoll:0.63,fixed:values[1] as! Bool,right:false).0==expected,"roll_\(values[0])_\(values[1])")
  }
  for values in spec["categoryRolls"] as! [[Any]] {
    let roll=values[0] as! Double, right=values[1] as! Bool, group=values[2] as! String
    let (_,pool)=plan.next(roll:0.9,categoryRoll:roll,fixed:false,right:right)
    check(pool==plan.categories.first(where:{$0.group==group})?.actions,"category_\(roll)_\(right)")
  }
  let right=plan.next(roll:0.9,categoryRoll:0.999,fixed:false,right:true).1
  check(!right.isEmpty && right != plan.categories.last!.actions,"direction_skips_text_category")
  _=host.sprite.playClip("拉一段小提琴")
  let playing=host.sprite.activeClip!
  _ = wait { host.sprite.displayedClip === playing }
  host.windowImage.display(host.sprite)
  let primary=qaLayer(host.sprite.clipLayer,"head")?.animation(forKey:"position.entry") as? CAKeyframeAnimation
  let secondary=qaLayer(host.windowImage.layer,"head")?.animation(forKey:"position.entry") as? CAKeyframeAnimation
  check(playing.duration >= 5.5 && playing.duration <= 8.5 && (primary?.values?.count ?? 0)>10 &&
        primary?.keyTimes==secondary?.keyTimes && primary?.keyTimes?.last==1,"two_windows_share_long_timeline")
  check(primary?.repeatCount==0 && secondary?.repeatCount==0,"one_shot_runs_once_in_both_windows")
  let legacy=Sprite(frame:host.sprite.bounds)
  check(legacy.load("cartethyia"),"legacy_source_available")
  legacy.motionBook=nil
  check(legacy.playClip("拉一段小提琴"),"legacy_clip_without_rig")
  let clip=legacy.activeClip!
  let last = clip.frames.count-1
  let middle = last/2
  func probeClip(loops: Bool) -> ClipPlayer {
    ClipPlayer(key:"phase-test",frames:clip.frames,atlas:clip.atlas,fps:4,
               start:ProcessInfo.processInfo.systemUptime-1.3,timeline:[0,1,middle,last],loops:loops,drawnCels:[0,1,middle,last])
  }
  let once = probeClip(loops:false), repeating = probeClip(loops:true)
  check(once.frame(atElapsed:-0.5)==0 && once.frame(atElapsed:0.5)==middle &&
        once.frame(atElapsed:1)==last && once.frame(atElapsed:5.3)==last,"single_action_holds_final_cel")
  check(repeating.frame(atElapsed:1)==0 && repeating.frame(atElapsed:1.3)==1,"continuous_action_wraps")
  let exiting = once.recovery(at:once.start+0.5)
  check(exiting != nil && exiting?.timeline.first==middle &&
        [0,last].contains(exiting!.timeline.last!) && exiting!.duration <= 1.0/3 &&
        exiting!.atlas === once.atlas,"interrupt_uses_only_original_cels_to_reach_rest")
  let restored = CALayer()
  repeating.install(on:restored,scale:2)
  check(restored.animation(forKey:"frames")?.repeatCount == .infinity,"cyclic_layer_repeats")
  once.install(on:restored,scale:2)
  check(restored.animation(forKey:"frames")==nil && abs(restored.contentsRect.minX-Double(last)/Double(clip.frames.count))<0.0001,
        "reopened_layer_holds_expired_action")
  for (pack, first, second) in [("cartethyia","提裙行骑士礼","侧耳听风"),("lily","轻闻指间的百合","害羞藏进花束")] {
    let sample = Sprite(frame: NSRect(x:0,y:0,width:192,height:208))
    check(sample.load(pack) && sample.playClip(first), "\(pack)_loads_sample_one_shot")
    let performance = sample.activeClip!
    check(!performance.loops && performance.frame(atElapsed: performance.duration + 0.3)==performance.timeline.last &&
          sample.playClip(second) && sample.activeClip?.key==second, "\(pack)_finishes_and_joins_following_action")
    sample.pose("idle")
    check(sample.activeClip == nil && sample.row==0 && sample.currentImage != nil, "\(pack)_returns_to_visible_idle")
  }
  let petDir=Bundle.main.resourceURL!.appendingPathComponent("pets/cartethyia")
  let frame=NSBitmapImageRep(data:try! Data(contentsOf:petDir.appendingPathComponent("display/0-0.webp")))!
  check(frame.pixelsWide==384 && frame.pixelsHigh==416 && clip.atlas.height==312,"retina_and_action_dimensions")
  host.toggle()
  check(host.s.config.placement=="off" && !host.overlay.isVisible && !host.windowPet.isVisible && host.anim?.isValid != true,"shortcut_hides_both_and_pauses")
  host.toggle(); host.applyPlacement(mode:"both",codex:owner,fullscreen:false)
  check(host.s.config.placement=="both" && host.windowPet.isVisible,"shortcut_restores_previous_mode")
  host.s.config.placement="off"; host.toggle(); host.applyPlacement(mode:"both",codex:owner,fullscreen:false)
  check(host.s.config.placement=="both","picker_off_and_hotkey_share_state")

  host.s.config.placement="desktop"; host.applyPlacement(mode:"desktop",codex:nil,fullscreen:false)
  host.s.config.notifications=true; host.s.config.muted=false
  let status: (String,String)->Void = { state, message in host.handle(["type":"status","state":state,"thread":thread,"turn":turn,"caption":message]) }
  status("working","整理行李")
  check(host.card.message=="整理行李" && host.card.picture.isEmpty && host.showingWork,"work_caption_without_illustration")
  let startTime=host.sprite.activeClip!.start
  status("working","下一件行李")
  check(host.sprite.activeClip?.start==startTime && host.card.message=="下一件行李","task_text_changes_without_animation_restart")
  host.receiveWork("review",caption:"核对结果",key:thread+"/"+turn)
  check(host.presentedWork=="working" && host.pendingReview?.isValid==true,"result_deferred")
  spin(5.12)
  check(host.presentedWork=="review","result_delivered_after_five_seconds")
  status("waiting-for-approval","等你点头")
  let pending=host.sprite.activeClip!.key
  spin(0.24)
  host.workPose()
  check(host.sprite.activeClip?.key != pending,"waiting_rotates_within_slot")
  if !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion && host.overlay.isVisible {
    let blends = host.sprite.layer?.sublayers?.filter { $0.animation(forKey:"blend") != nil } ?? []
    check(blends.isEmpty && host.sprite.displayedClip != nil,"work_clips_join_without_alpha_blending_or_intermediate_base_pose")
  }
  status("working","继续做事")
  host.handle(["roleToken":host.roleToken,"type":"whisper","text":"陪你一会儿","emotion":"happy","action":"idle","picture":"happy-1"])
  check(host.card.picture=="happy-1" && plan.whisper.contains(host.sprite.activeClip!.key),"work_whisper_has_selected_art_and_speech_motion")
  host.closeCard(); host.overrideUntil=0; host.workPose()
  check(host.card.picture.isEmpty && host.card.message=="继续做事" && plan.work["working"]!.clips.contains(host.sprite.activeClip!.key),"work_resumes_after_speech")
  host.handle(["type":"notice","state":"success","thread":thread,"turn":turn])
  status("success","完成"); status("idle","")
  check(host.s.status=="idle" && host.sprite.row==0 && host.sprite.activeClip?.key==plan.work["success"]?.clips.first && host.card.picture.isEmpty,"logical_idle_allows_terminal_animation_to_finish_once")
  host.handle(["roleToken":host.roleToken,"type":"whisper","text":"低优先级","picture":"happy-1"])
  check(!host.card.message.contains("低优先级"),"terminal_bubble_precedes_whisper")

  host.settings()
  let win=host.settingsWindow!
  func child<T:NSView>(_ view:NSView, _ type:T.Type)->T? {
    if let v=view as? T { return v }
    for v in view.subviews { if let target=child(v,type) { return target } }
    return nil
  }
  let root=win.contentView!
  if let tab=child(root,NSTabView.self),tab.numberOfTabViewItems>2 { tab.selectTabViewItem(at:2) }
  spin(0.3)
  guard let editor=child(root,PersonaTextView.self) else { check(false,"persona_editor_in_chat_settings"); return }
  check(win.makeFirstResponder(editor),"persona_receives_keyboard_focus")
  let pasteboard=NSPasteboard.general
  let saved=(pasteboard.pasteboardItems ?? []).map { item in
    item.types.compactMap { type in item.data(forType:type).map{(type,$0)} }
  }
  pasteboard.clearContents(); pasteboard.setString("本机测试第一行\n第二行",forType:.string)
  let revision=pasteboard.changeCount
  editor.selectAll(nil)
  let key=NSEvent.keyEvent(with:.keyDown,location:.zero,modifierFlags:.command,timestamp:host.uptime,windowNumber:win.windowNumber,context:nil,characters:"v",charactersIgnoringModifiers:"v",isARepeat:false,keyCode:9)!
  let handled=win.performKeyEquivalent(with:key) || editor.performKeyEquivalent(with:key)
  if pasteboard.changeCount==revision {
    pasteboard.clearContents()
    _=pasteboard.writeObjects(saved.map { entry in let item=NSPasteboardItem(); for (type,data) in entry { item.setData(data,forType:type) }; return item })
  }
  spin(0.15)
  let storedConfig=try! JSONDecoder().decode(Config.self,from:Data(contentsOf:host.s.folder.appendingPathComponent("config.json")))
  check(handled && editor.string=="本机测试第一行\n第二行" && storedConfig.persona==editor.string,"command_v_pastes_multiline_persona_and_persists")
}

func qaLayer(_ root:CALayer?,_ name:String)->CALayer? {
  guard let root else{return nil}
  if root.name==name{return root}
  for child in root.sublayers ?? []{if let found=qaLayer(child,name){return found}}
  return nil
}
