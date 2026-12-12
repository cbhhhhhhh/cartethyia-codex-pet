import CryptoKit
import AVFoundation
import AppKit
import Carbon
import ImageIO
import QuartzCore
import SwiftUI
import UserNotifications

let support =
  ProcessInfo.processInfo.environment["PET_PLUS_HOME"].map {
    URL(fileURLWithPath: $0, isDirectory: true)
  }
  ?? FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(
    "Library/Application Support/CodexPetPlus")
let codexDirectory = ProcessInfo.processInfo.environment["CODEX_HOME"].map { URL(fileURLWithPath: $0) }
  ?? FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".codex")
let packs = codexDirectory.appendingPathComponent("pets")
let shippedPacks = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/pets")

func latestPetDirectory(_ name: String) -> URL {
  guard name.range(of:#"^[\w-][\w -]{0,63}$"#,options:.regularExpression) != nil else { return shippedPacks.appendingPathComponent("invalid") }
  let shipped=shippedPacks.appendingPathComponent(name)
  let managed=support.appendingPathComponent("characters/"+name)
  if let d=try? Data(contentsOf:managed.appendingPathComponent("current.json")),
     let record=try? JSONDecoder().decode([String:String].self,from:d), let v=record["version"], let installed=characterVersion(v) {
    let root=managed.appendingPathComponent("versions/"+v)
    let bundled=(try? Data(contentsOf:shipped.appendingPathComponent("character.json"))).flatMap{try? JSONDecoder().decode(CharacterInfo.self,from:$0)}
    if (characterVersion(bundled?.version ?? "") ?? []).lexicographicallyPrecedes(installed),
       FileManager.default.fileExists(atPath:root.appendingPathComponent("character.json").path) {return root}
  }
  if FileManager.default.fileExists(atPath:shipped.appendingPathComponent("pet.json").path) {return shipped}
  return packs.appendingPathComponent(name)
}
func petDirectory(_ name:String) -> URL { latestPetDirectory(name) }
let names = [
  "idle", "running-right", "running-left", "waving", "jumping", "failed", "waiting", "running",
  "review",
]
let counts = [6, 8, 8, 4, 5, 8, 6, 6, 6]
let standardMap = [
  "idle": "idle", "thinking": "review", "working": "running", "waiting-for-approval": "waiting",
  "review": "review", "success": "jumping", "error": "failed",
]
let titles = [
  "idle": "空闲", "thinking": "思考中", "working": "执行中", "waiting-for-approval": "等待审批",
  "review": "检查结果", "success": "任务完成", "error": "任务失败", "timeout": "已停止接收事件",
]
final class PersonaTextView: NSTextView {
  override func performKeyEquivalent(with event:NSEvent) -> Bool {
    let flags=event.modifierFlags.intersection([.command,.shift,.control,.option])
    if window?.firstResponder === self, flags == .command, event.charactersIgnoringModifiers?.lowercased() == "v" {
      pasteAsPlainText(nil)
      return true
    }
    return super.performKeyEquivalent(with:event)
  }
}
struct PersonaEditor: NSViewRepresentable {
  @Binding var text:String
  final class Coordinator:NSObject,NSTextViewDelegate {
    var value:Binding<String>
    init(_ value:Binding<String>) { self.value=value }
    func textDidChange(_ note:Notification) {
      if let editor=note.object as? NSTextView { value.wrappedValue=editor.string }
    }
  }
  func makeCoordinator()->Coordinator { Coordinator($text) }
  func makeNSView(context:Context)->NSScrollView {
    let scroll=NSScrollView()
    scroll.hasVerticalScroller=true; scroll.autohidesScrollers=true; scroll.borderType = .bezelBorder
    let field=PersonaTextView(frame:scroll.bounds)
    field.isRichText=false; field.allowsUndo=true; field.isVerticallyResizable=true
    field.isHorizontallyResizable=false; field.autoresizingMask = [.width]
    field.textContainer?.widthTracksTextView=true; field.textContainerInset=NSSize(width:4,height:4)
    field.maxSize=NSSize(width:CGFloat.greatestFiniteMagnitude,height:CGFloat.greatestFiniteMagnitude)
    field.font = .systemFont(ofSize:NSFont.systemFontSize); field.setAccessibilityLabel("聊天人设")
    field.string=text; field.delegate=context.coordinator
    scroll.documentView=field
    return scroll
  }
  func updateNSView(_ scroll:NSScrollView,context:Context) {
    context.coordinator.value=$text
    if let field=scroll.documentView as? NSTextView, field.string != text && !field.hasMarkedText() {
      field.string=text
    }
  }
}

struct Config: Codable {
  var size = 144.0, x = 80.0, y = 80.0
  var chat = false, whispers = false, notifications = true, sound = false, muted = false,
    focus = false, localTime = false, snap = false
  var voiceWhisper = false, voiceNotice = false, voiceTodo = false, volume = 0.45
  var rounds = 10, minutes = 45, quietStart = 22, quietEnd = 8
  var persona = "你是卡提希娅，一位温柔而坚定的流浪骑士。以第一人称说话，句子简短自然。"
  var fullResolution:Bool?
  var fullResolutionByRole:[String:Bool]?
  var wantsHD:Bool {
    get { fullResolutionByRole?[pack] ?? fullResolution ?? false }
    set { var choices=fullResolutionByRole ?? [:];choices[pack]=newValue;fullResolutionByRole=choices }
  }
  var pendingProviderChoice:Bool?
  var characterSchema:Int? = 1
  var rolePreferences:[String:RolePreferences]?
  var pendingPackRestore:String?
  var pack = "cartethyia", shortcut = "P"
  var weatherCity: String?, weatherEnabled: Bool?
  var roaming: Bool?, randomActions: Bool?, asleep: Bool?, voiceChat: Bool?, voiceName: String?
  var gravity: Double?, rebound: Double?, friction: Double?, throwForce: Double?
  var lockScreen: Bool?, replyArt: Bool?, artLimit: Int?, automaticQuota: Bool?, dreams: Bool?
  var chatSource: String?, whisperSource: String?, apiURL: String?, apiModel: String?, apiKeyEnv: String?
  var codexModel: String?, whisperApiModel: String?, whisperCodexModel: String?, blockedWords: String?
  var avoidWeather: Bool?, avoidPlaces: Bool?, trackCost: Bool?
  var placement: String?, hideFullscreen: Bool?, budgetUsd: Double?
  var previousVisiblePlacement: String?, codexX: Double?, codexY: Double?
  var chatImages: Bool?, whisperImages: Bool?, chatActions: Bool?, chatImageLimit: Int?
  mutating func migrateWords() {
    if avoidPlaces != nil || avoidWeather != nil {
      var words = (blockedWords ?? "").components(separatedBy: CharacterSet(charactersIn: "，,、\n")).filter { !$0.isEmpty }
      if avoidPlaces == true && !words.contains("地名") { words.append("地名") }
      if avoidWeather == true && !words.contains("天气") { words.append("天气") }
      blockedWords = words.isEmpty ? "地名，天气" : words.joined(separator: "，")
      avoidWeather = nil
      avoidPlaces = nil
    }
    if blockedWords == nil { blockedWords = "地名，天气" }
    if chatImages == nil { chatImages = replyArt ?? true }
    if whisperImages == nil { whisperImages = replyArt ?? true }
    if chatActions == nil { chatActions = true }
  }
  var sharedAddress:String?, sharedBirthday:String?, sharedBio:String?, sharedBlocks:String?
  var offlineLines:Bool?, interfaceLanguage:String?, receiptOn:Bool?
  var mapping = standardMap
}
class CompanionState: ObservableObject {
  let journal=Journal()
  @Published var config = Config() { didSet { changed?() } }
  @Published var tasks: [PetTask] = []
  @Published var draft = ""
  @Published var pairs: [ChatPair] = []
  @Published var partial = ""
  @Published var talking = false
  @Published var status = "idle"
  @Published var tool = ""
  @Published var progress = ""
  @Published var thread = ""
  @Published var since = 0.0
  @Published var health = ""
  @Published var quota = ""
  @Published var pictures = [PetPicture]()
  @Published var modelLists = [String:[String]]()
  @Published var modelFeedback = ""
  @Published var keyDraft = ""
  @Published var keyFeedback = ""
  @Published var usage = ""
  @Published var usageChoices = [UsageChoice]()
  @Published var usageSelected = ""
  @Published var emotion = ""
  @Published var weather = ""
  var visionAvailable: Bool {
    ["api","codex"].contains(config.chatSource ?? "")
  }
  @Published var settingsTab="桌面"
  @Published var libraryRevision=0
  @Published var attachment: URL?
  var changed: (() -> Void)?
  var profile = "main"
  var folder: URL { support.appendingPathComponent("profiles/" + profile) }
  var packList: [String] {
    let available = [packs, shippedPacks, support.appendingPathComponent("characters")].flatMap {
      (try? FileManager.default.contentsOfDirectory(atPath: $0.path)) ?? []
    }
    return Set(available).filter {
      FileManager.default.fileExists(atPath: petDirectory($0).appendingPathComponent("pet.json").path)
    }.sorted()
  }
}
class Sprite: NSView {
  weak var host: Host?
  var frames = [[NSImage]](), baseMask: SpriteAlpha?
  let displayCache = NSCache<NSURL,NSImage>()
  var gazeImages = [NSImage](), gaze: Int?
  var gestureLean = 0.0, gestureStretch = 0.0
  var row = 0, index = 0
  var clipRoot: URL?, clipLibrary: ClipLibrary?
  let clipLayer = CALayer()
  let motionSurface = MotionSurface()
  var film:FilmPlayer?
  private var previewVisibility:[NSObjectProtocol]=[]
  override func viewDidMoveToWindow() {
    super.viewDidMoveToWindow()
    for token in previewVisibility { NotificationCenter.default.removeObserver(token) }
    previewVisibility=[]
    guard host==nil,let window else { if host==nil {film?.setVisible(false)};return }
    for name in [NSWindow.didChangeOcclusionStateNotification,NSWindow.willCloseNotification] {
      previewVisibility.append(NotificationCenter.default.addObserver(forName:name,object:window,queue:.main) { [weak self] note in
        self?.film?.setVisible(note.name != NSWindow.willCloseNotification && self?.window?.occlusionState.contains(.visible)==true)
      })
    }
    film?.setVisible(window.occlusionState.contains(.visible))
  }
  deinit {for token in previewVisibility {NotificationCenter.default.removeObserver(token)}}
  var motionBook:MotionBook?
  var motionGaze:Int?
  var lastMotionLook = -1.0
  var mirrored = false
  var behavior: PetBehavior?
  var activeClip: ClipPlayer? { didSet { refreshClipLayer(visible: window?.isVisible == true) } }
  var departingClip: ClipPlayer?, finishDeparture: DispatchWorkItem?
  var lastPoseTransform = CGAffineTransform.identity
  var lastPoseRect: NSRect?
  var activeScene: PetScene?
  var trail = PointerTrail(), sling = false
  var effect: PetTrick?, effectStart = 0.0, effectEnd = 0.0, impactEnd = 0.0
  var start = CGPoint.zero, origin = CGPoint.zero, dragged = false, held = false
  override func isAccessibilityElement() -> Bool { true }
  override func accessibilityRole() -> NSAccessibility.Role? { .button }
  override func accessibilityLabel() -> String? { (host?.s.character.name ?? "桌宠") + "，打开聊天" }
  override func accessibilityValue() -> Any? { names[row] }
  override func accessibilityPerformPress() -> Bool {
    host?.tap()
    return true
  }
  override var isFlipped: Bool { false }
  func load(_ pack: String) -> Bool {
    guard !pack.contains("/"), !pack.hasPrefix("."), !pack.isEmpty else { return false }
    let dir = petDirectory(pack)
    guard let d = try? Data(contentsOf: dir.appendingPathComponent("pet.json")),
      let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
      let path = j["spritesheetPath"] as? String
    else { return false }
    let url = dir.appendingPathComponent(path).resolvingSymlinksInPath().standardizedFileURL
    guard url.path.hasPrefix(dir.resolvingSymlinksInPath().path + "/"),
      let source = CGImageSourceCreateWithURL(url as CFURL, nil),
      let atlas = CGImageSourceCreateImageAtIndex(source, 0, nil), atlas.width == 1536,
      [1872, 2288].contains(atlas.height)
    else { return false }
    let tiles = displayDirectory(for:dir, baseURL:url)
    displayCache.removeAllObjects()
    displayCache.totalCostLimit = 8*1024*1024; displayCache.countLimit = 12
    func displayCrop(_ col:Int, _ row:Int, _ fallback:CGImage) -> NSImage {
      let size = NSSize(width:192,height:208)
      guard let file=tiles?.appendingPathComponent("\(row)-\(col).webp"),
            FileManager.default.fileExists(atPath:file.path) else { return NSImage(cgImage:fallback,size:size) }
      let cache = displayCache
      let image = NSImage(size:size,flipped:false) { rect in
        let key=file as NSURL
        if let frame=cache.object(forKey:key) { frame.draw(in:rect); return true }
        let source=CGImageSourceCreateWithURL(file as CFURL,nil)
        let cg=source.flatMap { CGImageSourceCreateImageAtIndex($0,0,nil) } ?? fallback
        let frame=NSImage(cgImage:cg,size:size)
        cache.setObject(frame,forKey:key,cost:cg.width*cg.height*4)
        frame.draw(in:rect); return true
      }
      image.cacheMode = .never
      return image
    }
    var all = [[NSImage]]()
    for (r, count) in counts.enumerated() {
      var images = [NSImage]()
      for c in 0..<count {
        guard let crop = atlas.cropping(to: CGRect(x: c * 192, y: r * 208, width: 192, height: 208))
        else { return false }
        images.append(displayCrop(c,r,crop))
      }
      all.append(images)
    }
    gazeImages = []
    gaze = nil
    if atlas.height == 2288 {
      for direction in 0..<16 {
        guard
          let c = atlas.cropping(
            to: CGRect(
              x: direction % 8 * 192, y: (9 + direction / 8) * 208, width: 192, height: 208))
        else { continue }
        gazeImages.append(displayCrop(direction%8,9+direction/8,c))
      }
    }
    loadClipLibrary(dir)
    effect=nil;activeScene=nil;mirrored=false;row=0;effectEnd=0
    frames = all
    baseMask = SpriteAlpha(atlas)
    index = 0
    needsDisplay = true
    return true
  }
  private func displayDirectory(for dir:URL,baseURL:URL) -> URL? {
    guard let bytes=try? Data(contentsOf:baseURL) else { return nil }
    let hash=SHA256.hash(data:bytes).map{String(format:"%02x",$0)}.joined()
    for root in [dir,shippedPacks.appendingPathComponent(dir.lastPathComponent)] {
      guard let data=try? Data(contentsOf:root.appendingPathComponent("pet.json")),
            let meta=try? JSONSerialization.jsonObject(with:data) as? [String:Any],
            let name=meta["displayTiles"] as? String, !name.contains("/"), !name.hasPrefix("."),
            meta["displayBaseSHA256"] as? String == hash else { continue }
      return root.appendingPathComponent(name)
    }
    return nil
  }
  func pose(_ name: String) {
    mirrored = false
    if name != "idle" { gaze = nil }
    if name.hasPrefix("clip:") {
      let key = String(name.dropFirst(5))
      if activeClip?.key == key || playClip(key, loop: true) { return }
    }
    if let film {
      row=names.firstIndex(of:name) ?? 0;index=0
      let key=film.states[name] ?? film.time.idle.key
      _=requestFilm(key,loop:true,base:true)
      return
    }
    if let book=motionBook, book.has("@"+name) {
      let wasClip = activeClip != nil
      if wasClip || book.plan?.key != "@"+name {
        motionGaze=nil
        book.cue("@"+name,loop:true,at:ProcessInfo.processInfo.systemUptime)
        activeClip=nil
        refreshClipLayer(visible:window?.isVisible==true)
        if let host,host.windowPet.isVisible{host.windowImage.display(self)}
      }
      row=names.firstIndex(of:name) ?? 0;index=0;return
    }
    if activeClip != nil {
      _ = closeCurrentPose(at:ProcessInfo.processInfo.systemUptime)
      activeClip = nil
    }
    let next = names.firstIndex(of: name) ?? 0
    if next != row {
      row = next
      index = 0
      needsDisplay = true
    }
  }
  func advance() {
    guard film==nil, motionBook?.plan == nil, activeClip == nil, gaze == nil, frames.count > row else { return }
    index = (index + 1) % frames[row].count
    needsDisplay = true
  }
  override func layout() {
    super.layout()
    if film != nil {showFilm();return}
    if clipLayer.superlayer != nil {
      CATransaction.begin()
      CATransaction.setDisableActions(true)
      clipLayer.bounds = CGRect(origin:.zero,size:bounds.size)
      clipLayer.position = CGPoint(x:bounds.midX,y:bounds.midY)
      lastPoseRect = bounds
      if motionBook?.plan != nil {motionSurface.resize(in:clipLayer,size:bounds.size)}
      CATransaction.commit()
    }
  }
  override func draw(_ dirtyRect: NSRect) {
    if film != nil {
      NSGraphicsContext.current?.cgContext.clear(dirtyRect)
      return
    }
    if clipLayer.superlayer == nil || (motionBook?.plan == nil && displayedClip == nil) { renderFrame() }
    else {NSGraphicsContext.current?.cgContext.clear(dirtyRect)}
  }
  func hit(_ screen: CGPoint) -> Bool {
    guard let w = window, w.frame.contains(screen), let baseMask else { return false }
    if let film {return film.hit(w.convertPoint(fromScreen:screen),in:bounds)}
    let p = w.convertPoint(fromScreen: screen).applying(lastPoseTransform.inverted())
    let rect = lastPoseRect ?? bounds
    guard rect.contains(p) else { return false }

    if let motion=motionBook?.plan {
      let design=CGPoint(x:(p.x-rect.minX)/rect.width*288,y:(1-(p.y-rect.minY)/rect.height)*312)
      return motion.contains(design,at:ProcessInfo.processInfo.systemUptime)
    }
    let clip = displayedClip
    guard let mask = clip == nil ? baseMask : clip?.mask else { return false }
    let width = clip.map { $0.atlas.width/$0.frames.count } ?? 192
    let height = clip?.atlas.height ?? 208
    let pixel = min(width-1,max(0,Int((p.x-rect.minX)/rect.width*Double(width))))
    let col = clip?.frame ?? gaze.map { $0%8 } ?? index
    let line = clip != nil ? 0 : gaze.map { 9+$0/8 } ?? row
    let x = col*width + (clip?.facingRight == true ? width-1-pixel : pixel)
    let y = line*height + min(height-1,max(0,height-1-Int((p.y-rect.minY)/rect.height*Double(height))))
    return mask.contains(x:x,y:y)
  }
  override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
  override func mouseDown(with e: NSEvent) {
    host?.useWindowPet = false
    if e.modifierFlags.contains(.control) {
      rightMouseDown(with: e)
      return
    }
    host?.revokeLease()
    host?.stopFlight()
    host?.dismissHover()
    held = true
    dragged = false
    start = window!.convertPoint(toScreen: e.locationInWindow)
    origin = window!.frame.origin
    sling = e.clickCount >= 2
    if sling && host?.card.mode == .compose { host?.closeCard() }
    trail.reset(start, e.timestamp)
  }
  override func mouseDragged(with e: NSEvent) {
    guard let window = window else { return }
    let p = window.convertPoint(toScreen: e.locationInWindow)
    trail.append(p, e.timestamp)
    if !dragged && hypot(p.x-start.x,p.y-start.y)>3 { dragged = true; host?.dragPose() }
    if dragged {
      gestureLean = max(-11, min(11, (p.x - start.x) / 12))
      gestureStretch = sling ? min(0.14, hypot(p.x - start.x, p.y - start.y) / 600) : 0
      needsDisplay = true
      host?.place(CGPoint(x: origin.x + p.x - start.x, y: origin.y + p.y - start.y), screenAt: p)
    }
  }
  override func mouseUp(with e: NSEvent) {
    held = false
    gestureLean = 0
    gestureStretch = 0
    needsDisplay = true
    guard let host = host, let window = window else { return }
    let p = window.convertPoint(toScreen: e.locationInWindow)
    let power = host.s.config.throwForce ?? 1
    if dragged {
      if sling && hypot(start.x-p.x, start.y-p.y) > 16 {
        let k = 1200 * power / max(1, bounds.width * 0.6)
        host.fling(CGVector(dx: (start.x - p.x) * k, dy: (start.y - p.y) * k))
      } else if let v = trail.launch(at: p, time: e.timestamp, force: power) {
        host.fling(v)
      } else {
        host.releaseFilm(landing:true);host.settle()
      }
    } else {
      bump()
      if !host.privacy && host.s.config.sound && !host.s.config.muted { NSSound(named: "Tink")?.play() }
      host.tap()
    }
  }
  override func rightMouseDown(with event: NSEvent) {
    guard let host = host else { return }
    host.useWindowPet = false
    host.dismissHover()
    NSMenu.popUpContextMenu(host.petMenu(), with: event, for: self)
  }
  override func menu(for event: NSEvent) -> NSMenu? { host?.useWindowPet = false; return host?.petMenu() }
  override func draggingEntered(_ sender: NSDraggingInfo) -> NSDragOperation {
    host?.s.visionAvailable == true
      && sender.draggingPasteboard.canReadObject(
        forClasses: [NSURL.self, NSImage.self], options: nil)
      ? .copy : []
  }
  override func performDragOperation(_ sender: NSDraggingInfo) -> Bool {
    host?.attachPasteboard(sender.draggingPasteboard) ?? false
  }

}
struct Settings: View {
  @ObservedObject var state: CompanionState
  let host: Host
  func option<T>(_ field: WritableKeyPath<Config, T?>, _ value: T) -> Binding<T> {
    Binding(
      get: { state.config[keyPath: field] ?? value }, set: { state.config[keyPath: field] = $0 })
  }
  func number(_ label: String, _ value: Binding<Double>, _ range: ClosedRange<Double>, _ step: Double) -> some View {
    let bounded = Binding(get: { value.wrappedValue }, set: { v in
      if v.isFinite { value.wrappedValue = min(range.upperBound, max(range.lowerBound, v)) }
    })
    return HStack {
      Text(label)
      Spacer()
      TextField(label, value: bounded, format: .number.precision(.fractionLength(0...2)))
        .labelsHidden().multilineTextAlignment(.trailing).frame(width: 84)
      Stepper(label, value: bounded, in: range, step: step).labelsHidden()
    }
  }
  var body: some View {
    TabView(selection:$state.settingsTab) {
      Form {
        Button(state.ui("角色库 · ")+state.character.name) { host.openLibrary() }
        Button(state.ui("存储与更新")){host.showService(.storage)}
        number(state.ui("大小"), $state.config.size, 88...288, 4)
        Picker(state.ui("显示位置"), selection: option(\.placement, "desktop")) {
          Text(state.ui("仅桌面")).tag("desktop"); Text(state.ui("仅 Codex 窗口")).tag("codex"); Text(state.ui("两个位置")).tag("both"); Text(state.ui("关闭")).tag("off")
        }
        Toggle(state.ui("其他应用全屏时隐藏桌面桌宠"), isOn: option(\.hideFullscreen, false))
        number(state.ui("每日任务估算警戒线（美元，0 为关闭）"), option(\.budgetUsd, 0), 0...100000, 0.1)
        HStack {
          Button(state.ui("移到鼠标所在屏幕")) { host.resetPosition() }
          Button(state.ui("回到屏幕中间")) { host.runPetCommand("home") }
          Button(state.config.placement=="off" || host.surfaceHidden ? state.ui("唤醒桌宠") : state.ui("收起桌宠")) { host.toggle() }
        }
        Picker(state.ui("唤醒快捷键 ⌃⌥"), selection: $state.config.shortcut) {
          ForEach(["P", "K", "J"], id: \.self) { Text($0).tag($0) }
        }
        Toggle(state.ui("屏幕边缘吸附"), isOn: $state.config.snap)
        Toggle(state.ui("额度跨档时提示"), isOn: option(\.automaticQuota, false))
        Toggle(state.ui("在回合起止读取账户估算用量"), isOn: option(\.trackCost, false))
        Toggle(state.ui("工作通知"), isOn: $state.config.notifications)
        Toggle(state.ui("提示音"), isOn: $state.config.sound)
        Button(state.ui("启用系统通知")) { host.requestNotifications() }
      }.tabItem { Text(state.ui("桌面")) }.tag("桌面")
      Form {
        Toggle(state.ui("空闲漫游"), isOn: option(\.roaming, false))
        Toggle(state.ui("随机角色动作"), isOn: option(\.randomActions, true))
        Toggle(state.ui("抛掷和漫游锁定当前屏幕"), isOn: option(\.lockScreen, false))
        number(state.ui("重力"), option(\.gravity, 1400), 100...3000, 50)
        number(state.ui("弹性"), option(\.rebound, 0.78), 0.1...0.94, 0.02)
        number(state.ui("地面摩擦"), option(\.friction, 2.5), 0.5...8, 0.25)
        number(state.ui("甩出力度"), option(\.throwForce, 1), 0.25...2, 0.05)
      }.tabItem { Text(state.ui("运动")) }.tag("运动")
      Form {
        Toggle(state.ui("点击聊天"), isOn: $state.config.chat)
        Text(state.ui("人设"))
        PersonaEditor(text:$state.config.persona).frame(height:68)
        Stepper(
          state.ui("发送给模型最近 ") + String(state.config.rounds) + state.ui(" 轮"), value: $state.config.rounds, in: 0...50)
        Toggle(state.ui("聊天时由模型选择配图"), isOn: option(\.chatImages, true))
        Toggle(state.ui("碎碎念先抽配图再说话"), isOn: option(\.whisperImages, true))
        Toggle(state.ui("聊天时允许模型点播动作"), isOn: option(\.chatActions, true))
        if state.config.chatImages ?? true {
          Stepper(state.ui("提供给模型的配图数（0 为全部） · ") + String(state.config.chatImageLimit ?? 20), value: option(\.chatImageLimit, 20), in: 0...100)
        }
        TextField(state.ui("额外禁用词（以逗号分隔）"), text: option(\.blockedWords, "地名，天气"))
        Toggle(state.ui("允许使用本地时间"), isOn: $state.config.localTime)
      }.tabItem { Text(state.ui("聊天")) }.tag("聊天")
      ModelSettings(state: state, host: host).tabItem { Text(state.ui("模型")) }.tag("模型")
      Form {
        TextField(
          state.ui("城市名称"),
          text: Binding(
            get: { state.config.weatherCity ?? "" }, set: { state.config.weatherCity = $0 }))
        Toggle(
          state.ui("向 Open-Meteo 查询城市天气"),
          isOn: Binding(
            get: { state.config.weatherEnabled ?? false }, set: { state.config.weatherEnabled = $0 }
          ))
        Text(state.ui("手动查询或明确询问天气时按城市查询。人设限制优先，结果缓存一小时。")).font(.caption)

      }.tabItem { Text(state.ui("环境")) }.tag("环境")
      Form {
        Toggle(state.ui("允许梦话"), isOn: option(\.dreams, false))
        Toggle(state.ui("空闲时碎碎念"), isOn: $state.config.whispers)
        Stepper(
          state.ui("间隔 ") + String(state.config.minutes) + state.ui(" 分钟"), value: $state.config.minutes, in: 5...240)
        Stepper(
          state.ui("安静开始 ") + String(state.config.quietStart) + state.ui(" 时"), value: $state.config.quietStart,
          in: 0...23)
        Stepper(
          state.ui("安静结束 ") + String(state.config.quietEnd) + state.ui(" 时"), value: $state.config.quietEnd, in: 0...23)
        Toggle(state.ui("专注模式"), isOn: $state.config.focus)
        Toggle(state.ui("静音"), isOn: $state.config.muted)
        Toggle(state.ui("朗读对话与手动碎碎念"), isOn: option(\.voiceChat, false))
        Picker(state.ui("音色"), selection: option(\.voiceName, "")) {
          Text(state.ui("系统中文音色")).tag("")
          ForEach(AVSpeechSynthesisVoice.speechVoices(), id: \.identifier) { v in
            Text(v.name + " · " + v.language).tag(v.identifier)
          }
        }
        Toggle(state.ui("朗读自动碎碎念"), isOn: $state.config.voiceWhisper)
        Toggle(state.ui("朗读通知"), isOn: $state.config.voiceNotice)
        Toggle(state.ui("朗读待办"), isOn: $state.config.voiceTodo)
        number(state.ui("音量"), $state.config.volume, 0...1, 0.05)
      }.tabItem { Text(state.ui("声音与提醒")) }.tag("声音与提醒")
      Form {
        ForEach(standardMap.keys.sorted(), id: \.self) { key in
          Picker(
            state.ui(titles[key] ?? key),
            selection: Binding(
              get: { host.sprite.effectiveMapping(state.config.mapping[key],state:key) }, set: { state.config.mapping[key] = $0 })
          ) {
            ForEach(
              names + (host.sprite.clipLibrary?.clips.keys.sorted().map { "clip:" + $0 } ?? []),
              id: \.self
            ) { Text($0).tag($0) }
          }
        }
        if host.sprite.film != nil {
          if hdAvailable(petDirectory(state.config.pack)) {
            Toggle(state.ui("使用此角色的 2K 高清画质"),isOn:Binding(get:{state.config.wantsHD},set:{state.config.wantsHD=$0}))
          } else {
            Button(state.ui("在角色库添加 2K 原片…")){host.libraryControls.selected=state.config.pack;host.openLibrary()}
          }
          Text(state.ui("标准与高清共用动作和帧率。单独设置每位角色的画质。")).font(.caption).foregroundStyle(.secondary)
        }
      }.tabItem { Text(state.ui("动作")) }.tag("动作")
      StatisticsView(s:state,center:host.stats,host:host).tabItem { Text(state.l("用量统计","Usage")) }.tag("用量统计")
      Form {
        Section(state.ui("应用管理")) {
          Button(state.ui("存储与更新…")){host.showService(.storage)}
          Button(state.ui("数据迁移…")){host.showService(.backup)}
          Button(state.ui("连接诊断…")){host.showService(.health)}
        }
        Section(state.ui("连接")) {
          Button(state.ui("打开 Codex")) { host.runPetCommand("codex") }
          Button(state.ui("浏览器舞台与本地接口")) { host.runPetCommand("web") }
          Text(state.ui("在浏览器中预览桌宠，或管理本机应用的访问权限。")).font(.caption).foregroundStyle(.secondary)
        }
        Section(state.ui("配置")) {
          Button(state.ui("重载配置")) { host.runPetCommand("reload") }
          Button(state.ui("重新运行初次向导…")) { host.showWizard() }
        }
      }.formStyle(.grouped).tabItem { Text(state.ui("高级")) }.tag("高级")
    }.padding(24).frame(maxWidth:.infinity,maxHeight:.infinity)
  }
}
