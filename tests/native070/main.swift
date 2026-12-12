import AppKit
import Foundation
import ScreenCaptureKit

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let host = Host()
let env = ProcessInfo.processInfo.environment
let scratch = URL(fileURLWithPath: env["PET_PLUS_HOME"]!)
let evidence = URL(fileURLWithPath: env["PET_PLUS_QA"]!)
var results = [String: Bool]()
func check(_ predicate: Bool, _ key: String) {
  results[key] = predicate
  if !predicate {
    FileHandle.standardError.write(Data(("Failed: " + key + "\n").utf8))
    exit(1)
  }
}
func spin(_ seconds: Double) {
  let end = Date().addingTimeInterval(seconds)
  while Date() < end {
    while let event = app.nextEvent(
      matching: .any, until: .distantPast, inMode: .default, dequeue: true)
    { app.sendEvent(event) }
    RunLoop.main.run(until: Date().addingTimeInterval(0.025))
  }
}
func wait(_ message: String, seconds: Double = 18, _ predicate: () -> Bool) {
  let deadline = Date().addingTimeInterval(seconds)
  while Date() < deadline {
    if predicate() {
      check(true, message)
      return
    }
    spin(0.05)
  }
  check(false, message)
}
// Capture only our test window. NSView snapshots omit the player layer
// and can leave dark text on a transparent background.
func capture(_ window: NSWindow?, _ name: String) {
  guard let w = window else { fatalError("Missing test window " + name) }
  let file = evidence.appendingPathComponent(name)
  var finished = false
  Task { @MainActor in
    defer { finished = true }
    do {
      guard
        let own = try await SCShareableContent.currentProcess.windows.first(where: {
          $0.windowID == UInt32(w.windowNumber)
        })
      else { return }
      let cfg = SCStreamConfiguration()
      cfg.width = Int(w.frame.width) * 2
      cfg.height = Int(w.frame.height) * 2
      cfg.showsCursor = false
      cfg.ignoreShadowsSingleWindow = true
      cfg.includeChildWindows = false
      let img = try await SCScreenshotManager.captureImage(
        contentFilter: SCContentFilter(desktopIndependentWindow: own), configuration: cfg)
      try NSBitmapImageRep(cgImage: img).representation(using: .png, properties: [:])!.write(
        to: file)
    } catch { print(error) }
  }
  wait("capture " + name) { finished && FileManager.default.fileExists(atPath: file.path) }
}
host.applicationDidFinishLaunching(Notification(name: NSApplication.didFinishLaunchingNotification))
wait("local event broker running") { host.process?.isRunning == true }
wait("local inventory available") { !host.manager.busy && host.manager.inventory.roles.count == 7 }
check(host.s.packList == ["cartethyia"], "only Cartethyia ships")
check(CharacterInfo.catalog.count >= 6, "offline catalog")
wait("visible standard idle") { host.sprite.film?.hasFrame == true }
check(!hdAvailable(petDirectory("cartethyia")), "no HD by default")

func proof(_ window:NSWindow?,_ name:String) {
  if env["PET_PLUS_NO_SCREENSHOTS"]==nil {spin(0.45);capture(window,name+".png")}
}
let journal=host.s.journal
let demo=ChatPair(id:UUID().uuidString,user:"我喜欢听小提琴",assistant:"我会记得的。")
journal.suggest(demo)
check(journal.value.memories.isEmpty,"no automatic extraction by default")
journal.update{$0.suggest=true}
journal.suggest(demo)
check(journal.value.memories.first?.pending==true,"local suggestion")
check((journal.prompt(host.s.config)["_notes"] as? [[String:Any]])?.isEmpty == true,"pending note excluded")
var note=journal.value.memories[0]
note.pending=false
journal.update{$0.put(note)}
check((journal.prompt(host.s.config)["_notes"] as? [[String:Any]])?.count == 1,"confirmed note")
journal.update{$0.put(Keepsake(text:"本周完成手记",kind:"temporary",source:"",expires:1))}
check(journal.value.memories.count==1,"old note expires")
check(Album.candidate("我喜欢我的密码 sk-test")==nil,"sensitive candidate ignored")
let before=journal.value.together
journal.update{$0.tick(seconds:10000,visible:true,focus:true,birthday:"")}
check(journal.value.together==before,"no sleep credit")
journal.update{$0.tick(seconds:12,visible:true,focus:true,birthday:"")}
check(journal.value.focused==12,"visible focus")
let other=Journal()
other.select("lily",folder:host.s.folder)
check(other.value.memories.isEmpty,"no memory sharing")
other.select("cartethyia",folder:host.s.folder)
check(other.value.memories.first?.text==demo.user,"reload after restart")
host.openJournal()
proof(host.journalWindow,"memories")
host.journalWindow?.close()
journal.update{$0.forget(note.id)}
check(journal.value.memories.isEmpty && journal.value.forgotten.contains(demo.id),"forgotten source suppressed")
var gesture=PetStroke()
let frame=CGRect(x:0,y:0,width:160,height:160)
check(!gesture.track(CGPoint(x:40,y:110),in:frame,now:1),"hover ignored")
check(!gesture.track(CGPoint(x:100,y:110),in:frame,now:1.1),"no single swipe")
_=gesture.track(CGPoint(x:40,y:110),in:frame,now:1.2)
check(gesture.track(CGPoint(x:90,y:110),in:frame,now:1.3),"two head strokes")
check(CompanionTraits.all.count==7,"seven offline profiles")
check(Set(CompanionTraits.all.values.map{$0.hue}).count==7,"distinct colors")
try JSONSerialization.data(withJSONObject:results,options:[.prettyPrinted,.sortedKeys]).write(to:evidence.appendingPathComponent("native.json"))
print("PASS",results.count)
host.process?.terminate()
exit(0)
