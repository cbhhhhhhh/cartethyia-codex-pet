import AppKit
import ScreenCaptureKit
import Foundation

let app=NSApplication.shared
app.setActivationPolicy(.accessory)
let host=Host()
let env=ProcessInfo.processInfo.environment
let scratch=URL(fileURLWithPath:env["PET_PLUS_HOME"]!)
let evidence=URL(fileURLWithPath:env["PET_PLUS_QA"]!)
var results=[String:Bool]()
func check(_ predicate:Bool,_ key:String){
  results[key]=predicate
  if !predicate {FileHandle.standardError.write(Data(("Failed: "+key+"\n").utf8));exit(1)}
}
func spin(_ seconds:Double) {
  let end=Date().addingTimeInterval(seconds)
  while Date()<end{
    while let event=app.nextEvent(matching:.any,until:.distantPast,inMode:.default,dequeue:true){app.sendEvent(event)}
    RunLoop.main.run(until:Date().addingTimeInterval(0.025))
  }
}
func wait(_ message:String,seconds:Double = 18,_ predicate:()->Bool){
  let deadline = Date().addingTimeInterval(seconds)
  while Date() < deadline {if predicate(){check(true,message);return};spin(0.05)}
  check(false,message)
}
// Capture only our test window. NSView snapshots omit the player layer
// and can leave dark text on a transparent background.
func capture(_ window:NSWindow?,_ name:String) {
  guard let w=window else{fatalError("Missing test window " + name)}
  let file=evidence.appendingPathComponent(name)
  var finished=false
  Task { @MainActor in
    defer {finished=true}
    do {
      guard let own=try await SCShareableContent.currentProcess.windows.first(where:{$0.windowID==UInt32(w.windowNumber)}) else{return}
      let cfg=SCStreamConfiguration()
      cfg.width=Int(w.frame.width)*2;cfg.height=Int(w.frame.height)*2
      cfg.showsCursor=false;cfg.ignoreShadowsSingleWindow=true;cfg.includeChildWindows=false
      let img=try await SCScreenshotManager.captureImage(contentFilter:SCContentFilter(desktopIndependentWindow:own),configuration:cfg)
      try NSBitmapImageRep(cgImage:img).representation(using:.png,properties:[:])!.write(to:file)
    } catch {print(error)}
  }
  wait("capture "+name){finished && FileManager.default.fileExists(atPath:file.path)}
}
host.applicationDidFinishLaunching(Notification(name:NSApplication.didFinishLaunchingNotification))
wait("welcome visible"){host.wizardWindow?.isVisible==true}
wait("local event broker running"){host.process?.isRunning==true}
check(!host.s.config.chat && !host.chatModelReady && host.s.config.chatSource=="off","legacy local route migrated to reminders")
check(host.s.config.persona=="旧档专属人设","legacy persona kept")
spin(0.35)
capture(host.wizardWindow,"welcome.png")
let form=WizardControls(host.s.config)
let wizard=Onboarding(host:host,form:form)
check(form.step==1 && form.source=="off","onboarding begins at character and placement")
wizard.next()
check(form.step==2 && form.source=="off" && form.placement==(host.s.config.placement ?? "desktop"),"provider step preserves placement and defaults to reminder-only")
wizard.finish()
wait("wizard registers local plugin"){host.setupComplete && FileManager.default.fileExists(atPath:scratch.appendingPathComponent("registered").path)}
wait("old chat belongs to Cartethyia"){host.s.pairs.first?.user=="old-cart"}
host.showChat()
wait("first intentional chat opens provider choice without sending"){host.settingsWindow?.isVisible==true && host.s.settingsTab=="模型" && !host.chatModelReady && !host.s.talking}
host.settingsWindow?.orderOut(nil)
host.openLibrary()
wait("character library visible"){host.libraryWindow?.isVisible==true}
let catalogIDs=Set(CharacterInfo.catalog.map{$0.id})
check(catalogIDs==Set(["lily","phrolova","phoebe","denia","shorekeeper","sigrika"]),"six offline catalog entries")
check(host.s.packList.filter{catalogIDs.contains($0)}.isEmpty,"fresh DMG contains only Cartethyia")
host.libraryControls.selected="phrolova"
spin(0.35)
capture(host.libraryWindow,"download-library.png")
let publicDownloads = env["PET_PLUS_QA_PUBLIC_DOWNLOADS"] == "1"
func install(_ info:CharacterInfo) {
  let library=CharacterLibrary(state:host.s,host:host,controls:host.libraryControls)
  if publicDownloads {
    library.manage("download",info.id)
  } else {
    let folder=env["PET_PLUS_STAGED_PACKS"] ?? FileManager.default.currentDirectoryPath+"/dist/characters"
    let pack=URL(fileURLWithPath:folder).appendingPathComponent(info.id+"-"+info.version+".petpack")
    library.manage("import",pack.path)
  }
  wait(info.id+" installed through the native library",seconds:600){!host.libraryControls.busy && host.s.packList.contains(info.id)}
}
// Simulate the saved selection on an offline upgrade. The separate DMG
// upgrade test covers recovery from a real 0.4.0 configuration on disk.
host.s.config.pendingPackRestore="lily"
host.libraryControls.selected="lily"
spin(0.35)
capture(host.libraryWindow,"restore-library.png")
install(CharacterInfo.catalog.first{$0.id=="lily"}!)
wait("library resumes Lily immediately after import or download"){
  host.s.config.pendingPackRestore==nil && host.currentPack=="lily" && host.s.pictures.count==10
}
host.chooseCharacter("cartethyia")
wait("Cartethyia remains available after restoring Lily"){host.currentPack=="cartethyia" && host.s.pairs.first?.user=="old-cart"}
host.libraryControls.selected="lily"
spin(0.45)
capture(host.libraryWindow,"library.png")
let before=host.s.config.pack, token=host.roleToken, prev=host.sprite.activeClip?.key
let preview=Sprite(frame:NSRect(x:0,y:0,width:156,height:169))
check(preview.load("lily") && preview.playClip("低头闻百合",loop:true),"Lily preview decodes real action")
check(preview.film != nil && before==host.s.config.pack && token==host.roleToken && host.sprite.activeClip?.key==prev,"preview leaves displayed character alone")
host.chooseCharacter("lily")
wait("library switch selects Lily and loads ten pictures"){host.currentPack=="lily" && host.s.pictures.count==10}
check(host.s.pairs.isEmpty && host.s.config.persona.contains("调香师"),"Lily begins with her own persona and empty memory")
check(host.s.character.shortName=="莉莉" && host.overlay.title.contains("Lily"),"native character identity changes")
host.s.config.persona="莉莉使用的独立人设"
host.s.config.rounds=4
host.chooseCharacter("cartethyia")
wait("Cartethyia history restored"){host.s.pairs.first?.user=="old-cart"}
check(host.s.config.persona=="旧档专属人设","Cartethyia customization retained")
host.chooseCharacter("lily")
wait("second switch resets chat views"){host.s.pictures.count==10 && host.s.pairs.isEmpty}
check(host.s.config.persona=="莉莉使用的独立人设" && host.s.config.rounds==4,"Lily custom settings restored")
var persisted=Config.load(host.s.folder.appendingPathComponent("config.json"))!
persisted.select("cartethyia")
check(persisted.persona=="旧档专属人设" && persisted.rounds==10,"independent settings retained on relaunch")
for id in ["cartethyia","lily"] {
  host.chooseCharacter(id)
  wait(id+" chosen"){host.currentPack==id && host.s.pictures.count==10}
  let savedUser=host.s.pairs.first?.user, savedPersona=host.s.config.persona
  let movie=host.sprite.film != nil
  check(movie,id+" movie edition loaded")
  let library=CharacterLibrary(state:host.s,host:host,controls:host.libraryControls)
  if movie {
    host.libraryControls.selected=id

    host.libraryControls.action=id=="cartethyia" ? "拉一段小提琴" : "低头闻百合"
    check(host.sprite.clipLibrary?.clips.count==51 && host.sprite.gazeImages.count==16,"film inventory")
    check(host.sprite.clipLibrary?.clips.values.filter{$0.system != true}.count==12,"curated on-demand repertoire")
    spin(3.3);capture(host.libraryWindow,id=="lily" ? "movie-library.png" : "cartethyia-library.png")
    library.manage("classic",id)
    wait("classic edition live switch"){!host.libraryControls.busy && host.sprite.motionBook != nil && host.sprite.film==nil}
    wait("classic keeps chat and persona"){host.s.pairs.first?.user==savedUser && host.s.config.persona==savedPersona}
  }
  let files=host.sprite.clipLibrary?.clips.keys.sorted() ?? []
  check(files.count==109 && host.sprite.gazeImages.count==16 && host.sprite.frames.count==9,id+" base, gaze, and action counts")
  var decoded=0
  var recoverable=0
  for name in files {
    autoreleasepool {
      if preview.loadOnceAndPlay(id,name),let clip=preview.activeClip {
        decoded+=1
        if preview.motionBook?.plan?.passesRigSamples() ?? clip.passesInterruptionSamples() {recoverable+=1}
      }
    }
  }
  check(decoded==109,id+" all native animation strips decode")
  check(recoverable==files.count,id+" every action retains full-resolution painted layers across three sample times")
  let menu=host.petMenu()
  check(menu.items.contains{$0.title.contains("角色库")} && menu.items.contains{$0.title=="配图"},id+" native menus")
  if movie {
    library.manage("latest",id)
    wait("return to movie edition"){!host.libraryControls.busy && host.sprite.film != nil}
    wait("movie edition restores same history"){host.s.pairs.first?.user==savedUser && host.s.config.persona==savedPersona && host.s.pictures.count==10}
  }
}
do {
  let library=CharacterLibrary(state:host.s,host:host,controls:host.libraryControls)
  for info in CharacterInfo.catalog where info.id != "lily" {
    install(info)
    let previous=host.s.config.pack
    check(previous != info.id,info.id+" installed without replacing active character")
    host.chooseCharacter(info.id)
    wait(info.id+" selected with twelve local illustrations"){host.currentPack==info.id && host.s.pictures.count==12}
    check(host.s.config.persona==info.persona && host.s.pairs.isEmpty && host.s.roleFolder.lastPathComponent==info.id,info.id+" isolated persona and history")
    check(host.sprite.film != nil && host.sprite.clipLibrary?.clips.count==51,info.id+" full movie edition")
    check(host.sprite.clipLibrary?.clips.values.compactMap{$0.film?.gazeIndex}.sorted()==Array(0..<16),info.id+" animated gaze")
    library.manage("classic",info.id)
    wait(info.id+" classic edition"){!host.libraryControls.busy && host.sprite.motionBook != nil}
    let actions=host.sprite.clipLibrary?.clips.keys.sorted() ?? []
    check(actions.count==96 && host.sprite.frames.count==9 && host.sprite.gazeImages.count==16,info.id+" native inventory")
    var rendered=0
    var recoverable=0
    for action in actions {
      autoreleasepool {
        if preview.loadOnceAndPlay(info.id,action),let clip=preview.activeClip,
           (preview.motionBook?.plan?.passesRigSamples() ?? (clip.drawnCels.count>=7 && clip.frame(atElapsed:clip.duration+1)==clip.frames.count-1)) {
          rendered+=1
          if preview.motionBook?.plan?.passesRigSamples() ?? clip.passesInterruptionSamples() {recoverable+=1}
        }
      }
    }
    check(rendered==actions.count,info.id+" every point-play action decodes and comes to rest")
    check(recoverable==actions.count,info.id+" every action retains full-resolution painted layers across three sample times")
    library.manage("latest",info.id)
    wait(info.id+" movie edition restored"){!host.libraryControls.busy && host.sprite.film != nil}
    if publicDownloads {
      library.manage("check",info.id)
      wait(info.id+" public update check finished",seconds:45){!host.libraryControls.busy}
      check(host.libraryControls.available.isEmpty && host.libraryControls.feedback.contains("已是最新角色版本"),
            info.id+" repeat update check reports the installed version")
    }
  }
  host.chooseCharacter("lily")
  wait("all five switches left Lily's own settings intact"){host.currentPack=="lily" && host.s.config.persona=="莉莉使用的独立人设" && host.s.config.rounds==4}
}
host.libraryWindow?.orderOut(nil)
host.overlay.orderOut(nil);host.applicationWillTerminate(Notification(name:NSApplication.willTerminateNotification))
let data=try! JSONSerialization.data(withJSONObject:results,options:[.prettyPrinted,.sortedKeys])
try! data.write(to:evidence.appendingPathComponent("native.json"))
print(String(decoding:data,as:UTF8.self))

extension Sprite {
  func loadOnceAndPlay(_ id:String,_ title:String)->Bool {
    if clipRoot != petDirectory(id) { guard load(id) else{return false} }
    return playClip(title,loop:false)
  }
}


extension ClipPlayer {
  func passesInterruptionSamples() -> Bool {
    for fraction in [0.15, 0.50, 0.82] {
      let moment = (floor(Double(timeline.count) * fraction) + 0.25) / fps
      let visible = frame(atElapsed: moment)
      let route = recovery(at: start + moment)
      if visible == 0 || visible == frames.count - 1 {
        if route != nil {return false}
      } else {
        guard let route, route.atlas === atlas, route.timeline.first == visible,
              route.timeline.last == 0 || route.timeline.last == frames.count - 1,
              route.duration <= 5.0 / 15.0 + 0.0001,
              route.timeline.dropFirst().allSatisfy(drawnCels.contains) else {return false}
      }
    }
    return true
  }
}

extension MotionPlan {
  func passesRigSamples()->Bool {
    guard cycle==nil, let i=first.keys.firstIndex(of:"head"),let head=textures["head"],head.cells==12 else{return false}
    let samples=[0.15,0.5,0.82].map{first.sample(i,first.seconds*$0)}
    let (last,t)=section(at:start+first.seconds+1)
    return t==first.seconds && last.sample(i,t).reveal==1 && samples.allSatisfy{$0.reveal==1 && $0.width==samples[0].width && $0.height==samples[0].height}
  }
}
