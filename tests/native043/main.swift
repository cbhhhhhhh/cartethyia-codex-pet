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
host.openLibrary()
spin(0.9)
capture(host.libraryWindow, "library.png")
host.libraryControls.selected = "phrolova"
spin(0.6)
capture(host.libraryWindow, "preview.png")
for rec in CharacterInfo.catalog where rec.id != "cartethyia" {
  host.libraryControls.selected = rec.id
  let movie = CharacterInfo.catalogDirectory.appendingPathComponent(rec.id + ".mp4")
  check(FileManager.default.fileExists(atPath: movie.path), rec.id + " local preview")
  spin(0.12)
}
check(
  host.s.packList == ["cartethyia"] && host.manager.queue.isEmpty && host.manager.current == nil,
  "no implicit downloads")
host.libraryWindow?.orderOut(nil)
host.showService(.storage)
spin(0.6)
capture(host.serviceWindow, "storage.png")
host.showService(.backup)
wait("profile picker populated") { host.manager.profileChoices["main"] != nil }
spin(0.4)
capture(host.serviceWindow, "transfer.png")
host.showService(.health)
wait("offline local health") { host.manager.reports["角色资源"] != nil }
spin(0.4)
capture(host.serviceWindow, "health.png")
check(host.manager.reports["角色资源"]?.hasPrefix("完整") == true, "installed role validated")
check(host.manager.reports["审批事件"] == "尚未验证", "no false approval")
host.serviceWindow?.orderOut(nil)
let packsURL = URL(fileURLWithPath: env["PET_PLUS_PACKS"]!)
func install(_ role: String, _ kind: String, _ name: String) {
  var done = false
  host.manager.manage(["import", packsURL.appendingPathComponent(name).path], "已校验并导入。") { text in
    host.manager.installed(role, kind)
    done = true
  }
  wait("import " + role + " " + kind, seconds: 35) { done && !host.manager.busy }
}
let original = host.s.config.persona
for role in ["phrolova", "phoebe", "denia", "shorekeeper", "sigrika", "lily"] {
  install(role, "standard", role + "-2.1.0-mac.petpack")
  host.chooseCharacter(role)
  wait(role + " selected") { host.currentPack == role && host.sprite.film?.hasFrame == true }
  check(host.s.config.persona != original, role + " persona")
  let entries = host.sprite.clipLibrary!.clips
  check(
    entries.count == 51 && entries.values.filter { $0.system != true }.count == 12,
    role + " repertoire")
  let key = entries.filter { $0.value.system != true }.keys.sorted()[0]
  check(host.sprite.playClip(key), role + " performance")
  spin(0.5)
  if role == "phrolova" {
    install(role, "hd", role + "-2.1.0-hd.petpart")
    wait("HD playback", seconds: 35) { host.sprite.film?.playingMaster == true }
    host.s.config.wantsHD = false
    wait("return to standard", seconds: 35) {
      host.sprite.film?.hasFrame == true && host.sprite.film?.playingMaster == false
    }
    install(role, "web", role + "-2.1.0-web.petpart")
    host.libraryControls.selected = role
    host.openLibrary()
    spin(0.7)
    capture(host.libraryWindow, "tracks.png")
    host.libraryWindow?.orderOut(nil)
  }
}
host.chooseCharacter("cartethyia")
wait("cartethyia recovered") {
  host.s.config.persona == original && host.sprite.film?.hasFrame == true
}
try JSONSerialization.data(withJSONObject: results, options: [.prettyPrinted, .sortedKeys]).write(
  to: evidence.appendingPathComponent("native.json"))
print("PASS", results.count)
host.process?.terminate()
exit(0)
