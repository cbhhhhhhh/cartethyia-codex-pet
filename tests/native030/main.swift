import AppKit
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
func wait(_ message:String,_ predicate:()->Bool){
  for _ in 0..<360 {if predicate(){check(true,message);return};spin(0.05)}
  check(false,message)
}
func capture(_ window:NSWindow?,_ name:String) {
  guard let view=window?.contentView,let rep=view.bitmapImageRepForCachingDisplay(in:view.bounds) else{return}
  view.cacheDisplay(in:view.bounds,to:rep)
  try? rep.representation(using:.png,properties:[:])?.write(to:evidence.appendingPathComponent(name))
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
host.libraryControls.selected="lily"
spin(0.45)
capture(host.libraryWindow,"library.png")
let before=host.s.config.pack, token=host.roleToken, prev=host.sprite.activeClip?.key
let preview=Sprite(frame:NSRect(x:0,y:0,width:156,height:169))
check(preview.load("lily") && preview.playClip("轻闻指间的百合",loop:true),"Lily preview decodes real action")
check(preview.activeClip?.frames.count==24 && before==host.s.config.pack && token==host.roleToken && host.sprite.activeClip?.key==prev,"preview leaves displayed character alone")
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
  let files=host.sprite.clipLibrary?.clips.keys.sorted() ?? []
  check(files.count==109 && host.sprite.gazeImages.count==16 && host.sprite.frames.count==9,id+" base, gaze, and action counts")
  var decoded=0
  for name in files {autoreleasepool{if preview.loadOnceAndPlay(id,name){decoded+=1}}}
  check(decoded==109,id+" all native animation strips decode")
  let menu=host.petMenu()
  check(menu.items.contains{$0.title.contains("角色库")} && menu.items.contains{$0.title=="配图"},id+" native menus")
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
