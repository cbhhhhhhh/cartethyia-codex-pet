import AppKit
import ScreenCaptureKit

// Only capture the two windows created by this fixture.
private let stateOnly = ProcessInfo.processInfo.environment["PET_PLUS_NO_SCREENSHOTS"]=="1"
private func capture(_ window:NSWindow,_ destination:URL) {
  if stateOnly {return}
  var done=false,ok=false
  Task { @MainActor in
    defer {done=true}
    do {
      let windows=try await SCShareableContent.currentProcess.windows
      guard let own=windows.first(where:{$0.windowID==UInt32(window.windowNumber)}) else{return}
      let cfg=SCStreamConfiguration()
      cfg.width=400;cfg.height=400;cfg.showsCursor=false;cfg.ignoreShadowsSingleWindow=true
      cfg.includeChildWindows=false
      let image=try await SCScreenshotManager.captureImage(
        contentFilter:SCContentFilter(desktopIndependentWindow:own),configuration:cfg)
      try NSBitmapImageRep(cgImage:image).representation(using:.png,properties:[:])!.write(to:destination)
      ok=true
    } catch {print(error)}
  }
  let limit=Date(timeIntervalSinceNow:6)
  while !done && Date()<limit {run(0.01)}
  require(ok,"self-window capture")
}

func hostCheck(_ out:URL) throws {
  let app=NSApplication.shared
  app.setActivationPolicy(.accessory)
  let h=Host()
  h.s.config.select(roleID)
  h.s.config.randomActions=false;h.s.config.muted=true;h.s.config.notifications=false
  h.sprite.host=h;h.overlay.contentView=h.sprite
  h.overlay.level = .floating;h.overlay.isOpaque=false;h.overlay.backgroundColor = .clear
  h.overlay.setFrame(CGRect(x:90,y:120,width:208,height:208),display:true)
  h.overlay.orderFrontRegardless()
  require(h.sprite.load(roleID),"load movie role")
  guard let player=h.sprite.film,let policy=h.sprite.behavior else {fatalError("missing movie behavior")}
  player.setVisible(true)
  var results=[String:Bool]()
  func check(_ name:String,_ pass:Bool) {require(pass,name);results[name]=true}
  func wait(_ name:String,_ predicate:()->Bool) {
    let until=Date(timeIntervalSinceNow:24)
    while Date()<until && !predicate(){run(0.01)}
    check(name,predicate())
  }
  func id()->String {player.pose.flatMap{library.clips[$0.request.key]?.film?.id} ?? ""}
  func frame()->Int {player.pose?.frame ?? -1}
  func key(_ k:String)->String {library.clips.first{$0.value.film?.id==k}!.key}
  try FileManager.default.createDirectory(at:out,withIntermediateDirectories:true)
  wait("resting entry"){player.hasFrame && id()=="idle"}
  run(0.18)
  capture(h.overlay,out.appendingPathComponent("neutral.png"))
  let menu=h.petMenu()
  let labels=menu.items.map(\.title)
  check("compact menu",["工作信息","点播动作","配图","角色库…","设置…"].allSatisfy(labels.contains)
        && ["开始漫游","打开 Codex","收起","重载配置","浏览器舞台与本地接口","工作详情"].allSatisfy{!labels.contains($0)})
  check("work submenu",menu.item(withTitle:"工作信息")?.submenu?.items.count==3)
  let requests=menu.item(withTitle:"点播动作")!.submenu!.items
  let items=requests.flatMap{$0.submenu?.items ?? [$0]}.filter{($0.representedObject as? String)?.hasPrefix("clip:")==true}
  check("show posters",items.count==library.clips.values.filter{$0.system != true}.count && items.allSatisfy{$0.image != nil})
  check("retired mapping fallback",h.sprite.effectiveMapping("clip:已下架",state:"working")==standardMap["working"])
  for i in 0..<16 {
    let angle=Double(i)*Double.pi/8
    let box=h.overlay.frame
    h.sprite.look(toward:CGPoint(x:box.midX+sin(angle)*box.width,y:box.midY+cos(angle)*box.width))
    wait("gaze "+String(i)){player.looking==i}
    if let clip=player.pose.flatMap({library.clips[$0.request.key]}),let range=clip.film?.sustain {
      wait("animated gaze "+String(i)){player.stillLook==nil && frame()>=range[0] && frame()<range[1]}
      capture(h.overlay,out.appendingPathComponent("gaze-\(i).png"))
      if i==0 {
        let before=player.segmentID
        wait("gaze loops in place"){player.segmentID>before && player.looking==i}
      }
    }
  }
  capture(h.overlay,out.appendingPathComponent("gaze.png"))
  // A queued pointer change must yield to a direct request.
  player.look(3)
  check("manual featured",h.performClip(featured,speak:false))
  wait("featured in progress"){player.pose?.request.key==featured && frame()>=35}
  h.s.config.placement="both"
  h.applyPlacement(mode:"both",codex:CGRect(x:330,y:300,width:700,height:500),fullscreen:false)
  run(0.25)
  capture(h.overlay,out.appendingPathComponent("desktop.png"))
  capture(h.windowPet,out.appendingPathComponent("attached.png"))
  _=h.performClip(followup,speak:false)
  _=h.performClip(finalShow,speak:false)
  wait("newest request wins after recovery"){player.pose?.request.key==finalShow && frame()>4}
  check("recent menu",h.petMenu().item(withTitle:"点播动作")?.submenu?.item(withTitle:"最近点播") != nil)
  wait("manual returns to idle"){id()=="idle" && h.sprite.activeClip==nil}
  h.applyPlacement(mode:"desktop",codex:nil,fullscreen:false)
  h.s.config.placement="desktop"
  h.toggleSleep()
  let loop=library.clips[key("nap")]!.film!.sustain!
  wait("sleep entry"){id()=="nap" && frame()>=loop[0]}
  var previous=frame(),wrapped=false
  wait("sleep loop without waking"){
    let now=frame()
    if now<previous && now>=loop[0] && now<loop[1] {wrapped=true}
    previous=now;return wrapped
  }
  capture(h.overlay,out.appendingPathComponent("asleep.png"))
  h.toggleSleep()
  wait("wake exit"){id()=="nap" && frame()>=loop[1]}
  wait("awake"){id()=="idle"}
  for state in ["thinking","working","waiting-for-approval","review","success","error"] {
    h.s.status=state
    h.acceptPresentation(state,caption:"",changedOwner:true)
    let target=policy.work[state]!.clips[0]
    wait("work "+state){player.pose?.request.key==target && frame()>15}
    if let span=library.clips[target]!.film!.sustain {
      wait("sustained "+state){frame()>=span[0]}
    }
  }
  h.s.status="idle";h.acceptPresentation("idle",caption:"",changedOwner:false)
  wait("terminal returns to idle"){id()=="idle" && h.sprite.activeClip==nil}
  h.dragPose()
  let held=library.clips[key("held")]!.film!.sustain!
  wait("held"){id()=="held" && frame()>=held[0]}
  h.releaseFilm(landing:true)
  wait("lower feet only once"){id()=="idle"}
  h.dragPose()
  h.releaseFilm(landing:true)
  wait("landing"){id()=="land" && frame()>5}
  h.impact(1600)
  wait("impact"){id()=="bump" && frame()>5}
  if h.filmNamed("bond-balance") != nil {
    wait("recovers balance"){id()=="bond-balance" && frame()>5}
    wait("settles after collision"){id()=="idle" && h.sprite.activeClip==nil}
    h.dragPose()
    h.releaseFilm(landing:true)
    h.pendingPeek=true
    wait("peek after landing"){id()=="bond-peek" && frame()>5}
    wait("settles after peek"){id()=="idle" && h.sprite.activeClip==nil}
    let hand=CGRect(x:0,y:0,width:200,height:200)
    for x:CGFloat in [58,129,60,132] {h.respondToHand(CGPoint(x:x,y:156),rect:hand);run(0.052)}
    wait("stroke reaction"){id()=="bond-caress" && frame()>6}
    wait("hands lowered"){id()=="idle" && h.sprite.activeClip==nil}
    h.tap();run(0.18);h.tap()
    wait("quick poke"){id()=="bond-poke" && frame()>5}
    h.closeCard()
    wait("returns from poke"){id()=="idle" && h.sprite.activeClip==nil}
  }
  h.s.config.fullResolution=true
  _=h.performClip(featured,speak:false)
  wait("full resolution enabled"){player.pose?.request.key==featured && frame()>24 && player.playingMaster}
  capture(h.overlay,out.appendingPathComponent("master.png"))
  h.overlay.orderOut(nil);h.timers(false)
  check("hidden stops decoding",!player.active)
  check("legacy role loads",h.sprite.load("classic-sample") && h.sprite.motionBook != nil && h.sprite.film==nil)
  check("movie reload",h.sprite.load(roleID) && h.sprite.film != nil)
  let data=try JSONSerialization.data(withJSONObject:results,options:[.prettyPrinted,.sortedKeys])
  try data.write(to:out.appendingPathComponent(stateOnly ? "host-logic.json":"host.json"))
  print("native interactions",results.count)
}
