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
  let film = host.sprite.film
  let diagnostics = "qa: role=\(host.currentPack) clips=\(host.sprite.clipLibrary?.clips.count ?? 0) "
    + "player=\(film != nil) frame=\(film?.hasFrame == true) window=\(host.overlay.isVisible) "
    + "private=\(host.privacy) locked=\(host.displayLocked) asleep=\(host.displayAsleep)\n"
  FileHandle.standardError.write(Data(diagnostics.utf8))
  check(false, message)
}
// Capture only our test window. NSView snapshots omit the player layer
// and can leave dark text on a transparent background.
func capture(_ window: NSWindow?, _ name: String) {
  guard let w = window else { fatalError("Missing test window " + name) }
  let file = evidence.appendingPathComponent(name)
  if FileManager.default.fileExists(atPath: file.path) { try! FileManager.default.removeItem(at: file) }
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
// Test both application states in a disposable instance. This only supplies
// the test Host with a local state transition. It sends no system events.
precondition(env["PET_PLUS_TEST_DISPOSABLE"] == "1")
precondition(Bundle.main.bundleIdentifier == "local.cartethyia.qa070")
host.displayLocked = true
host.screenStateChanged()
wait("test session locked hides the pet") {
  host.privacy && !host.overlay.isVisible && host.sprite.film?.hasFrame == false
}
host.displayLocked = false
host.displayAsleep = false
host.inactiveSession = false
host.screenStateChanged()
wait("test session resumes standard idle") { host.overlay.isVisible && host.sprite.film?.hasFrame == true }
check(!hdAvailable(petDirectory("cartethyia")), "no HD by default")

func proof(_ window: NSWindow?, _ name: String) {
  if env["PET_PLUS_NO_SCREENSHOTS"] == nil {
    spin(0.45)
    capture(window, name + ".png")
  }
}
let journal = host.s.journal
let demo = ChatPair(id: UUID().uuidString, user: "我喜欢听小提琴", assistant: "我会记得的。")
journal.suggest(demo)
check(journal.value.memories.isEmpty, "no automatic extraction by default")
journal.update { $0.suggest = true }
journal.suggest(demo)
check(journal.value.memories.first?.pending == true, "local suggestion")
check(
  (journal.prompt(host.s.config)["_notes"] as? [[String: Any]])?.isEmpty == true,
  "pending note excluded")
var note = journal.value.memories[0]
note.pending = false
journal.update { $0.put(note) }
check((journal.prompt(host.s.config)["_notes"] as? [[String: Any]])?.count == 1, "confirmed note")
journal.update { $0.put(Keepsake(text: "本周完成手记", kind: "temporary", source: "", expires: 1)) }
check(journal.value.memories.count == 1, "old note expires")
check(Album.candidate("我喜欢我的密码 sk-test") == nil, "sensitive candidate ignored")
let before = journal.value.together
journal.update { $0.tick(seconds: 10000, visible: true, focus: true, birthday: "") }
check(journal.value.together == before, "no sleep credit")
journal.update { $0.tick(seconds: 12, visible: true, focus: true, birthday: "") }
check(journal.value.focused == 12, "visible focus")
let other = Journal()
other.select("lily", folder: host.s.folder)
check(other.value.memories.isEmpty, "no memory sharing")
other.select("cartethyia", folder: host.s.folder)
check(other.value.memories.first?.text == demo.user, "reload after restart")
host.showWizard()
proof(host.wizardWindow, "start")
host.wizardWindow?.close()
let fixture=scratch.appendingPathComponent("local.json")
try Data(#"{"characterSchema":1,"whispers":true,"chatSource":"off","offlineLines":true}"#.utf8).write(to:fixture)
check(Config.load(fixture)?.whispers==true,"offline words survive restart without a model")
other.select("../invalid", folder:host.s.folder)
check(other.value.memories.isEmpty && other.prompt(host.s.config).isEmpty,"invalid local role clears journal context")
host.home()
proof(host.mainWindow, "home")
check(!host.nav.takes.isEmpty, "on-demand films indexed")
host.mainPage(.shows)
proof(host.mainWindow, "shows")
host.mainPage(.art)
proof(host.mainWindow, "art")
host.openLibrary()
proof(host.mainWindow, "library")
host.settings()
proof(host.mainWindow, "settings")
host.openStatistics()
wait("independent 7-day stats") { host.stats.report?.summary.requests == 91 }
proof(host.mainWindow, "usage")
let task = host.stats.report?.rows.first?.task ?? ""
check(!task.isEmpty, "jump to task stats")
host.openStatistics(task)
wait("only one turn") { host.stats.report?.summary.requests == 3 }
proof(host.mainWindow, "task")
let usage = host.stats.report!.summary
let ids = task.split(separator: "/").map(String.init)
let finished: [String: Any] = [
  "type": "notice", "state": "success", "thread": ids[0], "turn": ids[1],
  "receipt": [
    "task": task, "tokens": usage.tokens, "fresh": usage.uncached, "hit": usage.hit,
    "output": usage.output, "cost": usage.usd, "partial": false,
  ],
]
host.desk.away(true, at: 0)
host.handle(finished)
check(
  host.card.ticket == nil && host.receipts[task]?.tokens == usage.tokens,
  "away keeps stats without toast")
host.desk.away(false, at: Date().timeIntervalSince1970)
host.handle(finished)
check(host.card.ticket?.task == task, "correct task receipt")
proof(host.bubble, "receipt")
host.closeCard()
host.s.config.interfaceLanguage = "en"
host.home()
proof(host.mainWindow, "english")
host.s.config.interfaceLanguage = "zh"
host.s.pairs = [
  ChatPair(id: "01", user: "我们今天整理一下手记吧。", assistant: "好呀，我把书签放在上次写到的那页了。"), demo,
  ChatPair(id: "03", user: "以后可以拉一段给我听吗？", assistant: "当然啦。下一次，换你来选曲子，好不好？"),
]
host.mainPage(.history)
proof(host.mainWindow, "history")
host.s.pairs = []
host.openJournal()
proof(host.journalWindow, "memories")
host.journalWindow?.close()
journal.update { $0.forget(note.id) }
check(
  journal.value.memories.isEmpty && journal.value.forgotten.contains(demo.id),
  "forgotten source suppressed")
var gesture = PetStroke()
let frame = CGRect(x: 0, y: 0, width: 160, height: 160)
check(!gesture.track(CGPoint(x: 40, y: 110), in: frame, now: 1), "hover ignored")
check(!gesture.track(CGPoint(x: 100, y: 110), in: frame, now: 1.1), "no single swipe")
_ = gesture.track(CGPoint(x: 40, y: 110), in: frame, now: 1.2)
check(gesture.track(CGPoint(x: 90, y: 110), in: frame, now: 1.3), "two head strokes")
check(CompanionTraits.all.count == 7, "seven offline profiles")
check(Set(CompanionTraits.all.values.map { $0.hue }).count == 7, "distinct colors")
func job(_ n: Int, _ name: String, _ state: String, _ tool: String = "", _ progress: String = "")
  -> WorkRow
{
  let id = UUID(uuidString: String(format: "01990200-2000-7000-8000-0000000020%02d", n))!.uuidString
    .lowercased()
  let turn = UUID().uuidString.lowercased()
  return WorkRow(
    id: "/" + id + "/" + turn, host: "", thread: id, turn: turn, state: state, tool: tool,
    progress: progress, task: name, children: n == 2 ? 2 : 0,
    started: Date().timeIntervalSince1970 - Double(n * 41), at: Date().timeIntervalSince1970,
    unread: n != 2)
}
let fixtures = [
  job(1, "确认首页的配色方案", "question"), job(2, "整理七位角色的互动动画", "working", "Swift", "3 / 7"),
  job(3, "更新使用说明", "ended"),
]
var desk = host.desk
check(
  desk.remotes.isEmpty && !WorkDesk.validHost("-T") && !WorkDesk.validHost("a b")
    && WorkDesk.validHost("lab-01"), "remote consent defaults")
desk.away(true, at: 0)
desk.update(fixtures)
desk.away(false, at: Date().timeIntervalSince1970)
check(desk.attention.count == 1 && desk.brief.count == 2, "away brief and reply count")
host.updateBadge()
check(host.badgePanel?.isVisible == true, "badge displayed")
host.toggleDesk()
proof(host.deskPanel, "mini")
host.openDesk()
proof(host.deskWindow, "work")
host.startFocus(25, task: "")
desk.page = 1
check(host.focusOn && !host.s.config.focus, "temporary focus")
proof(host.deskWindow, "focus")
host.adjustFocus()
check(!host.focusOn && desk.focus.active, "pause timer")
host.adjustFocus()
host.beginMeeting(0)
check(
  !host.overlay.isVisible && host.badgePanel?.isVisible != true && desk.meeting,
  "meeting hides surfaces")
host.sayBubble("隐藏", thread: "")
check(host.bubble?.isVisible != true, "no meeting alerts")
host.toggle()
check(
  host.overlay.isVisible && host.focusOn && !desk.meeting, "restore previous placement and focus")
host.adjustFocus(cancel: true)
host.displayAsleep = true
host.screenStateChanged()
check(!host.overlay.isVisible && host.privacy, "sleep pauses the visible player")
host.displayLocked = true
host.displayAsleep = false
host.screenStateChanged()
check(!host.overlay.isVisible, "locked wake stays private")
host.displayLocked = false
host.screenStateChanged()
check(host.overlay.isVisible && !host.privacy, "restored on unlock")
var timer = FocusPeriod(remaining: 2, duration: 2, last: 10)
check(!timer.advance(11, available: false) && timer.remaining == 2, "no progress while asleep")
check(
  !timer.advance(12, available: true) && timer.advance(13, available: true)
    && !timer.advance(14, available: true), "timer ends once")
desk.update([])
desk.page = 0
host.showService(.storage)
proof(host.mainWindow, "storage")
host.showService(.backup)
wait("current profile selectable") { host.manager.profileChoices["main"] != nil }
proof(host.mainWindow, "transfer")
host.showService(.health)
wait("offline local health") { host.manager.reports["角色资源"] != nil }
check(host.manager.reports["角色资源"]?.hasPrefix("完整") == true, "installed role validated")
check(host.manager.reports["审批事件"] == "尚未验证", "no invented approval")
proof(host.mainWindow, "health")
for row in CharacterInfo.catalog where row.id != "cartethyia" {
  let movie = CharacterInfo.catalogDirectory.appendingPathComponent(row.id + ".mp4")
  check(FileManager.default.fileExists(atPath: movie.path), row.id + " offline preview")
}
check(
  host.s.packList == ["cartethyia"] && host.manager.queue.isEmpty && host.manager.current == nil,
  "no implicit downloads")
if env["CPP_TEST_PACKS"] == "1" {
  let packs = URL(fileURLWithPath: env["PET_PLUS_PACKS"]!)
  let original = host.s.config.persona
  var personas = Set([original])
  func install(_ role: String, _ id: String, _ suffix: String) {
    var ready = false
    host.manager.manage(
      ["import", packs.appendingPathComponent(role + "-2.2.0-" + suffix).path], "已校验并导入。"
    ) { _ in
      host.manager.installed(role, id)
      ready = true
    }
    wait("import " + role + " " + id, seconds: 80) { ready && !host.manager.busy }
  }
  func inspectRole(_ role: String) {
    let entries = host.sprite.clipLibrary!.clips
    check(
      entries.count == 59 && entries.values.filter { $0.system != true }.count == 20,
      role + " 59 films of which 20 selectable")
    check(
      entries.values.filter { $0.film?.id.hasPrefix("bond-") == true }.count == 8,
      role + " eight interactions")
    check(entries.values.filter { $0.film?.gazeIndex != nil }.count == 16, role + " 16 directions")
    for a in ["caress", "poke", "balance", "blush", "doze", "awaken", "keepsake", "peek"] {
      check(host.filmNamed("bond-" + a) != nil, role + " " + a)
    }
    check(journal.value.memories.isEmpty, role + " no inherited memories")
    journal.update { $0.put(Keepsake(text: "only " + role, kind: "preference", source: "")) }
    check(host.sprite.playClip(host.filmNamed("bond-caress")!), role + " new performance")
    spin(0.6)
    proof(host.overlay, "gesture-" + role)
  }
  host.mainWindow?.orderOut(nil)
  inspectRole("cartethyia")
  for role in ["phrolova", "phoebe", "denia", "shorekeeper", "sigrika", "lily"] {
    install(role, "standard", "mac.petpack")
    host.chooseCharacter(role)
    wait(role + " selected") { host.currentPack == role && host.sprite.film?.hasFrame == true }
    check(personas.insert(host.s.config.persona).inserted, role + " distinct persona")
    inspectRole(role)
    if role == "phrolova" {
      install(role, "hd", "hd.petpart")
      wait("HD playback", seconds: 35) { host.sprite.film?.playingMaster == true }
      host.s.config.wantsHD = false
      wait("standard restored", seconds: 35) {
        host.sprite.film?.hasFrame == true && host.sprite.film?.playingMaster == false
      }
      install(role, "web", "web.petpart")
      host.openLibrary()
      host.libraryControls.selected = role
      proof(host.mainWindow, "tracks")
      host.mainWindow?.orderOut(nil)
    }
  }
  for role in ["shorekeeper", "sigrika", "lily", "phrolova", "denia", "phoebe", "cartethyia"] {
    host.chooseCharacter(role)
    wait(role + " memory restored") {
      host.currentPack == role && host.s.journal.value.memories.map(\.text) == ["only " + role]
        && host.sprite.film?.hasFrame == true
    }
    if role == "shorekeeper" {
      host.home()
      proof(host.mainWindow, "shorekeeper")
    }
  }
  check(host.s.config.persona == original, "original persona restored")
  host.openLibrary()
  proof(host.mainWindow, "all")
}
try JSONSerialization.data(withJSONObject: results, options: [.prettyPrinted, .sortedKeys]).write(
  to: evidence.appendingPathComponent("native.json"))
print("PASS", results.count)
host.process?.terminate()
exit(0)
