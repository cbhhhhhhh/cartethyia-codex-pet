import AVFoundation
import AppKit
import Carbon
import SwiftUI
import UniformTypeIdentifiers
import UserNotifications

final class Host: NSObject, NSApplicationDelegate, UNUserNotificationCenterDelegate {
  var lastTrackedPoint=CGPoint(x:CGFloat.infinity,y:CGFloat.infinity), lastPointerMotion=0.0, lastPointerSample=0.0
  var displayLocked=false,displayAsleep=false,inactiveSession=false,pendingPeek=false
  var firstGreeting=true,nextBreak=0.0,lastTapAt = -10.0,pendingBalance=false
  var previousBeat=0.0,nextDoze=0.0,nextStudy=0.0,lastContact=0.0,lastLocalLine = -86400.0,nextPetting=0.0
  var lifeTimer:Timer?,stroke=PetStroke(),routine=[String]()
  let nav=Navigation()
  let stats=StatisticsCenter()
  var receipts=[String:TaskTicket]()
  var mainWindow:NSWindow?
  var journalWindow:NSWindow? {mainWindow}
  var libraryWindow:NSWindow? {mainWindow}
  var serviceWindow:NSWindow? {mainWindow}
  var deskWindow:NSWindow? {mainWindow}
  let desk=WorkDesk()
  var badgePanel:NSPanel?,deskPanel:NSPanel?
  var deskTimer:Timer?
  let s = CompanionState(), sprite = Sprite(), speech = AVSpeechSynthesizer()
  var pendingNotices = [(text: String, thread: String, turn: String, mood: CardMood, picture: String, priority:Int, expires: Double)]()
  var cardPriority = 0, workDismissed = false
  var showingUntil = 0.0
  var heldSpeech: [Int:(text:String,title:String,target:String,expires:Double,mood:CardMood,picture:String)] = [:]
  var shownNotice: (thread: String, turn: String)?
  var lastCue = -100.0
  var lastChatGesture = ""
  var browserActive = false
  var sequenceTimer: Timer?, sequenceID: String?
  var quotaTier: Int?
  var stageReady = false, leased = false, extraMenu = [[String: String]](), lastStagePose = "",
    lastStageAction = ""
  var lastStageClipStart: Int64 = -1
  var peersPresent = false, nextPose = 0.0, peers = [String: (NSRect, Double)](),
    lastCollision = [String: Double]()
  let historyEdits = HistoryEdits()
  let card = CardState(), dictation = LocalDictation()
  var hoverKeys: [EventHotKeyRef] = []
  var overPet = false, nextIdleAction = 0.0
  var tempImages = Set<URL>()
  var outsideClicks: Any?, menuKeys: Any?
  let overlay = NSPanel(
    contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered,
    defer: false)
  lazy var manager=LibraryManager(self)
  var bubble: NSPanel?, bubbleThread = ""
  var item: NSStatusItem!, process: Process?, input: FileHandle?, reader: FileHandle?,
    buffer = Data()
  var anim: Timer?, hitTimer: Timer?, flight: Timer?, bubbleTimer: Timer?, overrideUntil = 0.0
  let windowPet = NSPanel(contentRect:.zero, styleMask:[.borderless,.nonactivatingPanel], backing:.buffered, defer:false)
  let windowImage = WindowPet()
  var surfaceHidden = false, useWindowPet = false
  var previousFront: NSRunningApplication?, codexBounds: NSRect?, placementTimer: Timer?
  var attachedFraction: CGPoint?, flightIsCopy = false
  let filmPreview=FilmPreview()
  let menuPosters=NSCache<NSURL,NSImage>()
  var recentPerformances=[String]()
  var nextRandomShow=0.0, lastEveryday=""
  var lastWorkKey = "", workCaption = "", showingWork = false, lastRandomClip = "", facingRight = false
  var completedTurn = false, neutralAfterEvent = false, terminalUntil = 0.0
  var presentedWork = "idle", pendingReview: Timer?, lastWorkChange = 0.0
  var previousPlacement = ""
  var lastBudgetCheck = -10.0
  var galleryPreview: NSPanel?
  var heartbeatTimer: Timer?, lastHeartbeat = 0.0
  var globalMouse: Any?, localMouse: Any?
  var lastAdvance = 0.0
  var muteHot: EventHotKeyRef?, quitHot: EventHotKeyRef?, syncing = false
  let libraryControls=LibraryControls(), cleanupControls=CleanupControls()
  var wizardWindow:NSWindow?
  var roleToken=UUID().uuidString
  var eventMode: Bool {
    FileManager.default.fileExists(atPath: support.appendingPathComponent("events-only").path)
  }
  var chatModelReady: Bool {
    ["api", "codex"].contains(s.config.chatSource ?? "")
  }
  var whisperModelReady: Bool {
    let source = s.config.whisperSource ?? "inherit"
    return (source == "inherit" ? chatModelReady : ["api", "codex"].contains(source))
  }
  var nativeMode: Bool {
    guard let data = try? Data(contentsOf: support.appendingPathComponent("native-account.json")),
      let v = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
    else { return false }
    return v["mode"] as? String == "native"
  }
  var hot: EventHotKeyRef?, hotHandler: EventHandlerRef?, currentPack = "", currentShortcut = "",
    ready = false, terminating = false
  var uptime: Double { ProcessInfo.processInfo.systemUptime }
  func applicationDidFinishLaunching(_ note: Notification) {
    if let i = CommandLine.arguments.firstIndex(of: "--profile"),
      i + 1 < CommandLine.arguments.count
    {
      let name = CommandLine.arguments[i + 1]
      if name.range(of: "^[a-zA-Z0-9_-]{1,48}$", options: .regularExpression) != nil {
        s.profile = name
      }
    }
    try? FileManager.default.createDirectory(
      at: s.folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
    let configURL=s.folder.appendingPathComponent("config.json")
    let snapshot=s.folder.appendingPathComponent("config.before-0.7.0.json")
    if FileManager.default.fileExists(atPath:configURL.path),!FileManager.default.fileExists(atPath:snapshot.path){
      try? FileManager.default.copyItem(at:configURL,to:snapshot)
    }
    if !FileManager.default.fileExists(atPath:configURL.path){s.config.offlineLines=true}
    if let cfg = Config.load(configURL) {
      s.config = cfg
    } else if s.packList.contains(s.profile) {
      s.config.select(s.profile)
    }
    s.config.migrateWords()
    let installed=s.packList
    let restore=s.config.recoverMissingPack(installed:installed,catalog:CharacterInfo.catalog.map(\.id))
    if let pending=s.config.pendingPackRestore {libraryControls.selected=pending}
    overlay.title = s.character.nameEN + " Companion"
    overlay.isOpaque = false
    overlay.backgroundColor = .clear
    overlay.hasShadow = false
    overlay.level = .floating
    overlay.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
    overlay.hidesOnDeactivate = false
    sprite.registerForDraggedTypes([.fileURL, .png, .tiff])
    sprite.host = self
    overlay.contentView = sprite
    item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    item.button?.title = "♧"
    item.button?.toolTip = "Codex Pet Plus"
    UNUserNotificationCenter.current().delegate = self
    companionTimer()
    if s.profile=="main" {desk.loadConsent()}
    deskTimer=Timer.scheduledTimer(withTimeInterval:1,repeats:true){[weak self] _ in self?.deskPulse()}
    deskTimer?.tolerance=0.14
    s.changed = { [weak self] in self?.apply() }
    apply()
    surfaceHidden = nativeMode || CommandLine.arguments.contains("--browser-only")
    updatePlacement()
    placementTimer = Timer.scheduledTimer(withTimeInterval: 0.35, repeats: true) { [weak self] _ in
      guard let self else { return }
      if self.s.config.hideFullscreen == true || (self.s.config.placement ?? "desktop") != "desktop" {
        self.updatePlacement()
      }
      if self.s.profile == "main", (self.s.config.budgetUsd ?? 0) > 0, self.overlay.isVisible,
         self.bubble?.isVisible != true, !self.s.config.muted, self.uptime-self.lastBudgetCheck >= 3 {
        self.lastBudgetCheck = self.uptime
        self.send(["op":"budget-check"])
      }
    }
    for name in [NSWorkspace.activeSpaceDidChangeNotification, NSWorkspace.didActivateApplicationNotification] {
      NSWorkspace.shared.notificationCenter.addObserver(forName: name, object: nil, queue: .main) { [weak self] note in
        guard let self else { return }
        if let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication,
           app.processIdentifier != ProcessInfo.processInfo.processIdentifier { self.previousFront = app }
        self.updatePlacement()
      }
    }
    installEditMenu()
    installPetInputs()
    if FileManager.default.isExecutableFile(atPath:support.appendingPathComponent("runtime/python/bin/python3").path) {
      startBroker();manager.start()
    } else {
      runResource("configure-app.sh",["--runtime"]) { ok,msg in
        if ok {self.startBroker();self.manager.start()} else {self.s.health=msg; self.showWizard()}
      }
    }
    if s.profile=="main" && setupComplete {
      let installed=Bundle.main.bundleURL.resolvingSymlinksInPath().standardizedFileURL
      let recorded=support.appendingPathComponent("active-app").resolvingSymlinksInPath().standardizedFileURL
      if installed.path != recorded.path && !installed.path.hasPrefix("/Volumes/") && !installed.path.contains("/AppTranslocation/") {
        runResource("configure-app.sh",[]) { ok,text in if !ok {self.s.health=text;self.showWizard()} }
      }
    }
    menu()
    heartbeatTimer = Timer.scheduledTimer(withTimeInterval: 3, repeats: true) { [weak self] _ in
      guard let self = self, let p = self.process, p.isRunning,
        self.uptime - self.lastHeartbeat > 10
      else { return }
      self.s.status = "idle"
      self.sprite.pose("idle")
      self.clearWorkSurface()
      p.terminate()
    }
    heartbeatTimer?.tolerance = 0.6
    NotificationCenter.default.addObserver(
      forName: NSApplication.didChangeScreenParametersNotification, object: nil, queue: .main
    ) { [weak self] _ in self?.settle() }
    // Finder/Launchpad opens the controls even on a cold launch. Auxiliary profiles start quietly.
    if s.profile=="main" && !setupComplete {showWizard()}
    else if restore {openLibrary()}
    else if CommandLine.arguments.count == 1 {home()}
  }
  func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
    if setupComplete {home()} else {showWizard()}
    return false
  }
  func timers(_ on: Bool) {
    sprite.refreshClipLayer(visible: on && overlay.isVisible)
    anim?.invalidate()
    hitTimer?.invalidate()
    if let m = globalMouse {
      NSEvent.removeMonitor(m)
      globalMouse = nil
    }
    if let m = localMouse {
      NSEvent.removeMonitor(m)
      localMouse = nil
    }
    if !on && !(browserActive && sprite.film != nil) { return }
    // The video player owns frame timing. No need to poll its playhead at sprite cadence.
    anim = Timer.scheduledTimer(withTimeInterval: sprite.film==nil ? 0.16:0.31, repeats: true) { [weak self] _ in
      guard let self = self else { return }
      if self.windowPet.isVisible && self.sprite.film==nil { self.windowImage.display(self.sprite) }
      self.sharePose()
      if self.stageReady {
        let f = self.overlay.frame
        let pose = "\(Int(f.minX)),\(Int(f.minY))"
        let film=self.sprite.film
        let current=film?.pose?.request
        let action = current.map { "clip:" + $0.key } ?? self.sprite.activeClip.map { "clip:" + $0.key } ?? names[self.sprite.row]
        let stamp = film?.stamp ?? self.sprite.motionBook?.plan?.wallStartMilliseconds ?? self.sprite.activeClip?.wallStartMilliseconds ?? 0
        let gaze = film == nil ? self.sprite.motionGaze ?? -1 : film?.stillLook ?? -1
        let pending=film?.time.wanted.key ?? ""
        let identity=action+"|"+String(gaze)+"|"+pending+"|"+String(film?.resting ?? false)
        if pose != self.lastStagePose || identity != self.lastStageAction || stamp != self.lastStageClipStart {
          self.lastStagePose = pose
          self.lastStageAction = identity
          self.lastStageClipStart = stamp
          self.send(["op": "display", "pose": pose, "action": action, "clipStart":stamp,
                     "clipLoop":self.sprite.activeClip?.loops ?? false,"gazeIndex":gaze,
                     "filmAction":current?.key ?? "","filmNext":pending,"filmRate":film?.resting==true ? 0 : film?.speed ?? 1,
                     "filmFlip":current?.flipped ?? false])
        }
      }
      if self.sleeping {
        if self.uptime >= self.overrideUntil {
          if let name = self.sprite.pickClip(self.sprite.clipLibrary?.sleep) {
            _ = self.sprite.playClip(name, loop: true)
          } else {
            self.sprite.pose("waiting")
          }
        }
      } else if !self.leased && self.overrideUntil <= self.uptime {
        if self.s.status == "idle" { self.idleStep() } else if !self.sprite.held && !self.windowImage.held { self.workPose() }
      }
      let step =
        self.sprite.activeClip.map { 1 / $0.fps }
        ?? (self.s.status == "idle" && self.overrideUntil <= self.uptime ? 0.45 : 0.16)
      if self.uptime - self.lastAdvance >= step {

        self.sprite.advance()
        if !self.sprite.held && self.overlay.frame.contains(NSEvent.mouseLocation) {
          self.updateHit(NSEvent.mouseLocation)
        }
        self.lastAdvance = self.uptime
      }
    }
    guard on else {return}
    overlay.acceptsMouseMovedEvents = true
    let track = { [weak self] in
      guard let self = self, !self.sprite.held else { return }
      let now=self.uptime
      let point=NSEvent.mouseLocation
      if now-self.lastPointerSample<0.022 && !self.overlay.frame.contains(point)
        && !self.windowPet.isVisible && self.overlay.ignoresMouseEvents {return}
      self.lastPointerSample=now
      self.updateHit(point)
    }
    globalMouse = NSEvent.addGlobalMonitorForEvents(matching: .mouseMoved) { _ in track() }
    localMouse = NSEvent.addLocalMonitorForEvents(matching: .mouseMoved) { evt in
      track()
      return evt
    }
    var lastPoint=CGPoint(x:CGFloat.infinity,y:CGFloat.infinity)
    hitTimer = Timer.scheduledTimer(withTimeInterval:0.34,repeats:true) { [weak self] _ in
      let point=NSEvent.mouseLocation
      if point != lastPoint { lastPoint=point; track() }
      else if let self,self.sprite.film?.tracking==true,self.uptime-self.lastPointerMotion>5.5 {
        self.sprite.film?.look(nil)
      }
    }
    hitTimer?.tolerance = 0.025
    anim?.tolerance = 0.025
    track()
  }
  func updateHit(_ point: CGPoint) {
    if privacy {overlay.ignoresMouseEvents=true;windowPet.ignoresMouseEvents=true;return}
    if windowPet.isVisible && !windowImage.held {
      let rel = CGPoint(x:(point.x-windowPet.frame.minX)/max(1,windowPet.frame.width)*overlay.frame.width+overlay.frame.minX,
                        y:(point.y-windowPet.frame.minY)/max(1,windowPet.frame.height)*overlay.frame.height+overlay.frame.minY)
      windowPet.ignoresMouseEvents = !sprite.hit(rel)
    }
    if overlay.isVisible && overlay.frame.contains(point) {respondToHand(point,rect:overlay.frame)}
    else if windowPet.isVisible && windowPet.frame.contains(point){respondToHand(point,rect:windowPet.frame)}
    else {stroke=PetStroke()}
    if point != lastTrackedPoint {lastTrackedPoint=point;lastPointerMotion=uptime}
    if sprite.film==nil || uptime-lastPointerMotion<=5.5 {sprite.look(toward:point)}
    let ignore = !sprite.hit(point)
    pointer(!ignore && !sprite.held)
    if ignore != overlay.ignoresMouseEvents { overlay.ignoresMouseEvents = ignore }
  }
  func apply() {
    let cfg = s.config
    if !cfg.chat && s.talking { cancel() }
    guard cfg.size.isFinite && cfg.x.isFinite && cfg.y.isFinite else { return }
    if cfg.pack != currentPack {
      if sprite.load(cfg.pack) {
        if !currentPack.isEmpty {resetCharacterSurface()}
        // A role or edition reload may not be followed by a fresh state event.
        // Keep the current real task when its presentation was reset.
        if presentedWork=="idle" && ["thinking","working","waiting-for-approval","review"].contains(s.status) {
          presentedWork=s.status
        }
        if sprite.film != nil {
          overrideUntil=0
          if sleeping,let nap=sprite.film?.states["sleep"] {_=sprite.playClip(nap,loop:true)}
          else {workPose()}
        }
        menuPosters.removeAllObjects();menuPosters.countLimit=48
        lastStageAction="";lastStageClipStart=0
        if browserActive {timers(overlay.isVisible)}
        s.journal.select(cfg.pack,folder:s.folder)
        previousBeat=uptime;lastContact=uptime;lastTapAt = -10;firstGreeting=true;nextBreak=uptime+3000;pendingBalance=false;pendingPeek=false;historyEdits.selected=[];historyEdits.confirmClear=false;stroke=PetStroke();routine=[]
        currentPack = cfg.pack;overlay.title=s.character.nameEN+" Companion"
        let unmapped=standardMap.keys.filter { key in
          guard let value=cfg.mapping[key], value.hasPrefix("clip:") else{return false}
          return !sprite.effectiveMapping(value,state:key).hasPrefix("clip:")
        }.sorted()
        if !unmapped.isEmpty {
          manager.note="以下动作已使用默认映射，请在「动作」检查："+unmapped.map{titles[$0] ?? $0}.joined(separator:"、")
        }
      } else {
        s.health = "宠物包无法读取：" + cfg.pack
        if cfg.pack != "cartethyia", CharacterInfo.catalog.contains(where:{$0.id==cfg.pack}) {
          var fallback=cfg
          fallback.select("cartethyia")
          fallback.pendingPackRestore=cfg.pack
          libraryControls.selected=cfg.pack
          manager.note="暂用卡提，原有资料已保留。请在角色库检查所选角色的资源。"
          s.config=fallback
          return
        }
      }
    }
    if cfg.shortcut != currentShortcut { bindHotkey(cfg.shortcut) }
    let h = max(88, min(288, cfg.size))
    overlay.setContentSize(FilmPlayer.windowSize(h,film:sprite.film != nil))
    if !sprite.held && flight == nil && (cfg.placement ?? "desktop") != "codex" {
      place(CGPoint(x: cfg.x, y: cfg.y))
    }
    if let d = try? JSONEncoder().encode(cfg) {
      try? d.write(to: s.folder.appendingPathComponent("config.json"), options: .atomic)
    }
    if ready || placementTimer != nil { updatePlacement() }
    sendConfig()
    menu()
  }
  func sendConfig() {
    if let d = try? JSONEncoder().encode(s.config),
      var cfg = try? JSONSerialization.jsonObject(with: d) as? [String: Any]
    {
      cfg.removeValue(forKey:"rolePreferences");cfg["roleToken"]=roleToken
      cfg.merge(s.journal.prompt(s.config)){_,new in new}
      cfg["blockedWords"]=[s.config.blockedWords,s.config.sharedBlocks].compactMap{$0}.joined(separator:"，")
      if ["quiet","work"].contains(s.journal.value.mode) || s.config.offlineLines == true || displayLocked || displayAsleep {
        cfg["whispers"]=false;cfg["dreams"]=false
      }
      if !chatModelReady { cfg["chat"] = false }
      if !whisperModelReady { cfg["whispers"] = false; cfg["dreams"] = false }
      cfg["whisperReady"] = whisperModelReady
      cfg["hidden"] = s.config.placement == "off" || (!overlay.isVisible && !browserActive)
      if leased { cfg["whispers"]=false; cfg["dreams"]=false }
      cfg["_monitors"]=s.profile=="main" ? desk.remotes:[]
      if privacy {cfg["hidden"]=true;cfg["muted"]=true}
      if sleeping || focusOn || privacy {
        cfg["whispers"] = false
        cfg["focus"] = true
      }
      send(["op": "config", "config": cfg])
    }
  }
  func menu() {
    guard item != nil else { return }
    let m = NSMenu()
    func add(_ title: String, _ action: Selector) {
      let e = m.addItem(withTitle: s.menuTitle(title), action: action, keyEquivalent: "")
      e.target = self
    }
    add(s.l("打开主窗口","Open main window"),#selector(home))
    if desk.meeting {add(s.l("结束会议模式","End meeting mode"),#selector(endMeeting))}
    add(s.l("工作中心…","Work center…"), #selector(openDesk))
    add((s.config.placement == "off" || surfaceHidden) ? "唤醒"+s.character.shortName : "收起"+s.character.shortName, #selector(toggle))
    add(s.config.chat && chatModelReady ? "和"+s.character.shortName+"说话" : "选择聊天方式…", #selector(showChat))
    add("聊天记录", #selector(showHistory))
    add("角色库…", #selector(openLibrary))
    add("设置…", #selector(settings))
    add(s.config.muted ? "取消静音" : "静音", #selector(mute))
    add("新建独立伙伴窗口", #selector(extra))
    add(syncing ? "正在切换宠物…" : (nativeMode ? "切回独立伙伴" : "切回 Codex 内置宠物"), #selector(native))
    m.addItem(.separator())
    add("退出", #selector(quit))
    item.menu = m
  }
  func bindHotkey(_ key: String) {
    if let hot = hot { UnregisterEventHotKey(hot) }
    if hotHandler == nil {
      var event = EventTypeSpec(
        eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
      InstallEventHandler(
        GetApplicationEventTarget(),
        { _, event, ptr in
          guard let event = event, let ptr = ptr else { return noErr }
          var id = EventHotKeyID()
          guard
            GetEventParameter(
              event, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID),
              nil, MemoryLayout<EventHotKeyID>.size, nil, &id) == noErr
          else { return noErr }
          let host = Unmanaged<Host>.fromOpaque(ptr).takeUnretainedValue()
          switch id.id {
          case 2: host.mute()
          case 3: host.quit()
          case 10: host.showChat()
          case 11:
            if host.card.mode == .todos && host.bubble?.isVisible == true {
              host.closeCard()
            } else {
              host.showTodos()
            }
          case 12: host.toggleSleep()
          default: host.toggle()
          }
          return noErr
        }, 1, &event, Unmanaged.passUnretained(self).toOpaque(), &hotHandler)
    }
    if s.profile == "main" && muteHot == nil {
      RegisterEventHotKey(
        46, UInt32(controlKey | optionKey | shiftKey), EventHotKeyID(signature: 0x4350_5031, id: 2),
        GetApplicationEventTarget(), 0, &muteHot)
      RegisterEventHotKey(
        12, UInt32(controlKey | optionKey | shiftKey), EventHotKeyID(signature: 0x4350_5031, id: 3),
        GetApplicationEventTarget(), 0, &quitHot)
    }
    let code = ["P": 35, "K": 40, "J": 38][key] ?? 35
    let rc = RegisterEventHotKey(
      UInt32(code), UInt32(controlKey | optionKey), EventHotKeyID(signature: 0x4350_5031, id: 1),
      GetApplicationEventTarget(), 0, &hot)
    currentShortcut = key
    if rc != noErr { s.health = "快捷键已被占用，可在设置中更换" }
  }
  @objc func extra() {
    let alert = NSAlert()
    alert.messageText = "独立伙伴"
    alert.informativeText = "输入一个档案名（英文或数字）。此窗口独立保存角色、设置和对话。"
    let field = NSTextField(string: "companion2")
    alert.accessoryView = field
    field.frame.size = NSSize(width: 220, height: 24)
    alert.addButton(withTitle: "打开")
    alert.addButton(withTitle: "取消")
    if alert.runModal() == .alertFirstButtonReturn,
      field.stringValue.range(of: "^[A-Za-z0-9_-]{1,48}$", options: .regularExpression) != nil
    {
      let p = Process()
      p.executableURL = Bundle.main.executableURL
      p.arguments = ["--profile", field.stringValue]
      try? p.run()
    }
  }
  @objc func native() {
    guard !syncing else { return }
    let consent = support.appendingPathComponent("native-account.json")
    guard FileManager.default.fileExists(atPath: consent.path) else {
      s.health = "可在 Codex 设置中选择宠物；使用安装参数 --sync-native 可启用一键切换。"
      showChat()
      return
    }
    let restore = !nativeMode
    syncing = true
    menu()
    let job = Process()
    job.executableURL = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/pet-python")
    job.arguments = [
      "-B", Bundle.main.resourceURL!.appendingPathComponent("preference.py").path,
      restore ? "restore" : "disable",
    ]
    job.standardOutput = FileHandle.nullDevice
    job.standardError = FileHandle.nullDevice
    job.terminationHandler = { [weak self] job in
      DispatchQueue.main.async {
        guard let self = self else { return }
        self.syncing = false
        if job.terminationStatus == 0 {
          self.surfaceHidden = restore
          self.updatePlacement()
          self.s.health = ""
        } else {
          self.s.health = "官方 Pets 未确认切换，可检查 Codex 登录和网络后重试。"
          self.showChat()
        }
        self.menu()
      }
    }
    do { try job.run() } catch {
      syncing = false
      s.health = "未能启动宠物切换服务"
      showChat()
      menu()
    }
  }
  @discardableResult func warnBudget(_ text: String) -> Bool {
    guard overlay.isVisible, (bubble?.isVisible != true || showingWork), !s.config.muted else { return false }
    if let key=sprite.film?.states["waving"] {_=sprite.requestFilm(key,loop:false)}
    else {overrideUntil = uptime + 1;sprite.pose("waving")}
    showSpoken(text, title:"今日花费提醒", duration:10, mood:.curious, priority:2)
    return bubble?.isVisible == true
  }
  @objc func mute() {
    s.config.muted.toggle()
    if s.config.muted {
      heldSpeech.removeAll(); pendingNotices.removeAll()
      speech.stopSpeaking(at: .immediate)
      bubble?.orderOut(nil)
    }
  }
  @objc func toggle() {
    if desk.meeting {endMeeting();return}
    if (s.config.placement ?? "desktop") == "off" || surfaceHidden {
      surfaceHidden = false
      s.config.placement = s.config.previousVisiblePlacement ?? "desktop"
    } else {
      var cfg = s.config
      cfg.previousVisiblePlacement = cfg.placement ?? "desktop"
      cfg.placement = "off"
      s.config = cfg
    }
    updatePlacement()
  }
  @objc func quit() { NSApp.terminate(nil) }
  func place(_ p: CGPoint, screenAt point: CGPoint? = nil, copy: Bool = false) {
    if copy || s.config.placement == "codex" {
      guard let area = codexBounds else { return }
      let panel = copy ? windowPet : overlay
      let pos = confinedOrigin(p, size: panel.frame.size, area: area)
      attachedFraction = relativeOrigin(pos, size: panel.frame.size, area: area)
      panel.setFrameOrigin(pos)
      anchorCard()
      return
    }
    let screens = NSScreen.screens
    let probe =
      point ?? CGPoint(x: p.x + overlay.frame.width / 2, y: p.y + overlay.frame.height / 2)
    guard
      let screen = screens.first(where: { $0.frame.contains(probe) })
        ?? screens.min(by: {
          hypot($0.frame.midX - probe.x, $0.frame.midY - probe.y)
            < hypot($1.frame.midX - probe.x, $1.frame.midY - probe.y)
        })
    else { return }
    let f = screen.visibleFrame
    overlay.setFrameOrigin(
      CGPoint(
        x: max(f.minX, min(p.x, f.maxX - overlay.frame.width)),
        y: max(f.minY, min(p.y, f.maxY - overlay.frame.height))))
    anchorCard()
  }
  func settle(copy: Bool = false) {
    stopFlight()
    pendingPeek=false
    let panel = copy ? windowPet : overlay
    var p = panel.frame.origin
    let attached = copy || s.config.placement == "codex"
    if s.config.snap, let f = attached ? codexBounds : panel.screen?.visibleFrame {
      if abs(p.x-f.minX) < 24 { p.x = f.minX }
      if abs(p.x+panel.frame.width-f.maxX) < 24 { p.x = f.maxX-panel.frame.width }
    }
    place(p, copy: copy)
    var cfg = s.config
    if attached {
      guard let point = attachedFraction else { return }
      cfg.codexX = point.x; cfg.codexY = point.y
    } else { cfg.x = panel.frame.minX; cfg.y = panel.frame.minY }
    s.config = cfg
    if let f=attached ? codexBounds:panel.screen?.visibleFrame,
      min(abs(panel.frame.minX-f.minX),abs(panel.frame.maxX-f.maxX))<15 {
      pendingPeek=true
      DispatchQueue.main.asyncAfter(deadline:.now()+0.45){[weak self] in self?.finishLanding()}
    }
  }
  func finishLanding() {
    guard flight==nil,!sprite.held,!windowImage.held, sprite.activeClip==nil else{return}
    if pendingBalance {
      pendingBalance=false;pendingPeek=false
      _=react("balance")
    } else if pendingPeek {
      pendingPeek=false
      if overlay.isVisible { _=react("peek") }
    }
  }
  func resetPosition() {
    place(NSEvent.mouseLocation, screenAt: NSEvent.mouseLocation)
    settle()
  }
  func stopFlight() {
    flight?.invalidate()
    flight = nil
  }
  func fling(_ initial: CGVector, copy: Bool = false) {
    stopFlight()
    // Keep the suspended pose through free flight. A wall impact or the
    // ground will request the next performance.
    flightIsCopy = copy
    var v = initial
    var last = uptime
    flight = Timer.scheduledTimer(withTimeInterval: 1 / 60, repeats: true) { [weak self] _ in
      guard let self else { return }
      let panel = copy ? self.windowPet : self.overlay
      guard panel.isVisible, let current = panel.screen else { self.stopFlight(); return }
      let dt = min(0.035, self.uptime - last)
      last = self.uptime
      v.dy -= (self.s.config.gravity ?? 1400) * dt
      var p = panel.frame.origin
      p.x += v.dx * dt
      p.y += v.dy * dt
      let w = panel.frame.width
      let h = panel.frame.height
      let f = (copy || self.s.config.placement == "codex" ? self.codexBounds : nil) ?? travelArea(
        on: current.visibleFrame, body: panel.frame,
        displays: NSScreen.screens.map(\.visibleFrame), locked: self.s.config.lockScreen == true)
      let bounce = self.s.config.rebound ?? 0.78
      if p.x <= f.minX && v.dx < 0 || p.x + w >= f.maxX && v.dx > 0 {
        self.impact(abs(v.dx)); v.dx *= -bounce
      }
      if p.y + h >= f.maxY && v.dy>0 { self.impact(abs(v.dy)); v.dy = -abs(v.dy) * bounce }
      if p.y <= f.minY {
        if abs(v.dy) > 80 { self.impact(abs(v.dy)) }
        v.dy = abs(v.dy) * bounce
        if v.dy < 36 { v.dy = 0 }
        v.dx *= exp(-(self.s.config.friction ?? 2.5) * dt)
      }
      p.x = min(max(f.minX, p.x), f.maxX - w)
      p.y = min(max(f.minY, p.y), f.maxY - h)
      if copy || self.s.config.placement == "codex" { self.place(p, copy: copy) }
      else { self.collide(p, &v); self.overlay.setFrameOrigin(p) }
      self.anchorCard()
      if self.windowPet.isVisible { self.windowImage.display(self.sprite) }
      self.sharePose()
      if p.y <= f.minY + 0.5 && abs(v.dx) < 8 && v.dy == 0 { self.releaseFilm(landing:true);self.settle(copy: copy) }
    }
  }
  func impact(_ speed:Double) {
    sprite.bump()
    guard speed>=1200, !sleeping, !leased, let pool=sprite.behavior?.impacts,
          !pool.contains(sprite.activeClip?.key ?? ""), let key=sprite.pickClip(pool) else { return }
    neutralAfterEvent=true; completedTurn=false; sprite.mirrored=false
    _=sprite.playClip(key)
    pendingBalance=true;pendingPeek=false
  }
  func dragPose() {
    pendingBalance=false;pendingPeek=false
    guard !leased, !sleeping, let key=sprite.pickClip(sprite.behavior?.drag) else { return }
    completedTurn=false; neutralAfterEvent=true; sprite.mirrored=false
    _=sprite.playClip(key,loop:sprite.film != nil)
  }
  func releaseFilm(landing:Bool) {
    guard let film=sprite.film,!leased,!sleeping else {return}
    if sprite.activeClip?.key==film.states["bump"] {return}
    if let pose=film.pose,pose.request.key==film.states["held"],pose.frame>=16 {
      // The suspended take already includes lowering the feet and settling.
      // Playing a second landing here would make her bounce twice.
      workPose()
    } else if landing, let key=film.states["land"] { _=sprite.playClip(key) }
    else if sprite.activeClip?.key==film.states["held"] {workPose()}
  }
  func tap() {
    if bubble?.isVisible == true && card.mode == .todos { return }
    if sleeping {
      toggleSleep()
      return
    }
    neutralAfterEvent = true; completedTurn = false; sprite.mirrored=false
    let rapid=uptime-lastTapAt < 0.85
    lastTapAt=uptime
    noticeTouch()
    if rapid,let clip=filmNamed("bond-poke") {_=sprite.playClip(clip)}
    else if let clip = sprite.pickClip(sprite.behavior?.click,excluding:sprite.activeClip?.key) ?? sprite.clipLibrary?.clips.filter({ $0.value.group == "触碰" }).keys.randomElement()
    {
      _ = sprite.playClip(clip)
    } else {
      act("waving")
    }
    if (s.config.chat && chatModelReady) || s.config.pendingProviderChoice==true { showChat() } else { sayBubble("我在这里。", thread: "") }
  }
  func workPose() {
    let state = presentedWork
    let mapped = sprite.effectiveMapping(s.config.mapping[state],state:state)
    completedTurn = false
    sprite.mirrored = false
    neutralAfterEvent = false
    if state == "idle" { sprite.pose(mapped); nextIdleAction = uptime+2.7; return }
    if mapped == standardMap[state], let pool=sprite.behavior?.work[state]?.clips,
       let key = sprite.pickClip(pool,excluding:sprite.activeClip?.key) {
      if pool.count == 1 && sprite.activeClip?.key == key {
        if sprite.activeClip?.loops == true { overrideUntil = .greatestFiniteMagnitude }
        return
      }
      if sprite.playClip(key, loop: pool.count == 1 && state != "success" && state != "error") {
        // Report the mapped work state while transitioning directly from the previous visible clip.
        sprite.gaze = nil
        let row = names.firstIndex(of: mapped) ?? 0
        if sprite.row != row { sprite.row = row; sprite.index = 0 }
        return
      }
    }
    if let film=sprite.film, state=="success" || state=="error" {
      // User-selected completion clips are also one-shots. A hold here would
      // outlive the short terminal event and swallow the next idle transition.
      let key=mapped.hasPrefix("clip:") ? String(mapped.dropFirst(5)) : film.states[mapped]
      if let key,sprite.requestFilm(key,loop:false) {return}
    }
    sprite.pose(mapped)
  }
  func act(_ name: String) {
    guard names.contains(name) else { return }
    if let key=sprite.film?.states[name],name != "idle" {
      _=sprite.requestFilm(key,loop:false);return
    }
    sprite.pose(name)
    overrideUntil = uptime + 0.8
  }
  func window<V: View>(_ title: String, _ view: V) -> NSWindow {
    let w = NSWindow(contentViewController: NSHostingController(rootView: view))
    w.title = title
    w.isReleasedWhenClosed = false
    w.styleMask = [.titled, .closable, .resizable]
    w.center()
    return w
  }
  @objc func settings(){mainPage(.settings)}
  @objc func showChat() {
    guard !sleeping else {return}
    guard s.config.chat && chatModelReady else {
      if s.config.pendingProviderChoice==true{s.config.pendingProviderChoice=false}
      s.settingsTab=chatModelReady ? "聊天" : "模型";settings();return
    }
    if !overlay.isVisible { toggle() }
    if s.talking {
      showSpoken(s.partial.isEmpty ? "…" : s.partial, duration: 0)
      return
    }
    bubbleTimer?.invalidate()
    card.speaker = s.character.nameEN
    card.note = ""
    surface(.compose, focus: true)
  }
  @objc func showHistory(){mainPage(.history)}
  func present(_ w: NSWindow?) {
    NSApp.activate(ignoringOtherApps: true)
    if w?.isMiniaturized == true { w?.deminiaturize(nil) }
    w?.makeKeyAndOrderFront(nil)
  }
  func attachImage() {
    let panel = NSOpenPanel()
    panel.allowedContentTypes = [.png, .jpeg]
    panel.allowsMultipleSelection = false
    if panel.runModal() == .OK {
      s.attachment = panel.url
      showChat()
    }
  }
  func ask(_ text: String) {
    guard !s.talking, s.config.chat, chatModelReady else { return }
    s.partial = "…"
    s.talking = true
    if !leased, !sleeping, presentedWork=="idle",let key=sprite.film?.states["listen"] {
      _=sprite.playClip(key)
    }
    dictation.cancel()
    bubble?.orderOut(nil)
    card.variant = (card.variant + Int.random(in: 1...5)) % 24
    showSpoken("…", duration: 0, mood: .curious)
    var msg: [String: Any] = ["op": "chat", "text": text]
    if let url = s.attachment {
      msg["image"] = url.path
      s.attachment = nil
    }
    send(msg)
  }
  func cancel() {
    send(["op": "cancel"])
    s.talking = false
    s.partial = ""
  }
  func clearChat() {
    cancel()
    s.pairs = []
    send(["op": "clear"])
  }
  func send(_ obj: [String: Any]) {
    guard let input = input, let data = try? JSONSerialization.data(withJSONObject: obj) else {
      return
    }
    try? input.write(contentsOf: data + Data([10]))
  }
  func startBroker() {
    let p = Process()
    let out = Pipe()
    let inp = Pipe()
    p.executableURL = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/pet-python")
    p.arguments = [
      "-B", "-u", Bundle.main.resourceURL!.appendingPathComponent("broker.py").path, s.profile,
    ]
    p.standardOutput = out
    p.standardInput = inp
    p.standardError = FileHandle.nullDevice
    let handle = out.fileHandleForReading
    handle.readabilityHandler = { [weak self] h in
      let data = h.availableData
      if data.isEmpty {
        h.readabilityHandler = nil
        return
      }
      DispatchQueue.main.async { self?.receive(data) }
    }
    p.terminationHandler = { [weak self] p in
      DispatchQueue.main.async {
        guard let self = self, !self.terminating else { return }
        self.input = nil
        self.sprite.pose("idle")
        self.s.status = "idle"
        self.s.talking = false
        self.s.partial = ""
        self.clearWorkSurface()
        self.s.health = "本地事件服务已断开"
        if p.terminationStatus == 3 {
          NSApp.terminate(nil)
        } else {
          DispatchQueue.main.asyncAfter(deadline: .now() + 2) { self.startBroker() }
        }
      }
    }
    do {
      try p.run()
      lastHeartbeat = uptime
      process = p
      reader = handle
      input = inp.fileHandleForWriting
      sendConfig()
      if CommandLine.arguments.contains("--browser-only") {
        DispatchQueue.main.async { self.manager.stage() }
      } else if CommandLine.arguments.contains("--api") {
        send(["op":"web-open","open":false])
      }
    } catch { s.health = "无法启动本地服务" }
  }
  func clearWorkSurface() {
    desk.update([]);badgePanel?.orderOut(nil);deskPanel?.orderOut(nil)
    overrideUntil = 0
    s.tool = ""
    s.progress = ""
    s.thread = ""
    s.since = 0
    pendingReview?.invalidate(); pendingReview=nil
    presentedWork="idle"; workCaption=""; lastWorkKey=""
    if showingWork || card.mode == .work || card.mode == .details || s.talking { bubble?.orderOut(nil) }
    showingWork=false
  }
  func receive(_ data: Data) {
    buffer.append(data)
    while let i = buffer.firstIndex(of: 10) {
      let line = buffer.prefix(upTo: i)
      let m = (try? JSONSerialization.jsonObject(with: line)) as? [String: Any]
      buffer.removeSubrange(...i)
      if let m = m { handle(m) }
    }
  }
  func handle(_ m: [String: Any]) {
    let text = m["text"] as? String ?? ""
    let thread = m["thread"] as? String ?? ""
    if let type=m["type"] as? String, ["gallery","history","partial","reply","whisper","dream","archive-entry","local-line","interrupted","failure","action-line"].contains(type),
       m["roleToken"] as? String != roleToken { return }
    switch m["type"] as? String {
    case "board":
      if let rows=m["rows"],let data=try? JSONSerialization.data(withJSONObject:rows),
         let items=try? JSONDecoder().decode([WorkRow].self,from:data) {
        desk.update(items.filter{$0.host.isEmpty || desk.remotes.contains($0.host)})
        updateBadge()
      }
    case "web-presence":
      let active=m["active"] as? Bool == true
      if active != browserActive {
        browserActive=active
        if sprite.film != nil {timers(overlay.isVisible)}
      }
      sendConfig()
    case "web-url":
      if let u = (m["url"] as? String).flatMap(URL.init(string:)), u.scheme == "http",
        u.host == "127.0.0.1"
      {
        stageReady = true
        if m["open"] as? Bool != false { NSWorkspace.shared.open(u) }
      }
    case "external": if let cmd = m["command"] as? [String: Any] { external(cmd) }
    case "peer-count":
      peersPresent = (m["peers"] as? Bool) == true
      nextPose = 0
      sharePose()
    case "peer": peerEvent(m)
    case "heartbeat":
      lastHeartbeat = uptime
    case "history":
      s.health = ""
      if let data = m["pairs"], let raw = try? JSONSerialization.data(withJSONObject: data),
        let items = try? JSONDecoder().decode([ChatPair].self, from: raw)
      {
        s.pairs = items
      }
    case "status":
      s.status = m["state"] as? String ?? "idle"
      s.thread = thread
      s.tool = m["tool"] as? String ?? ""
      s.progress = m["progress"] as? String ?? ""
      s.since = m["since"] as? Double ?? 0
      let stage = m["presentation"] as? String ?? s.status
      let key = thread + "/" + (m["turn"] as? String ?? "")
      receiveWork(stage,caption:m["caption"] as? String ?? "",key:key)
    case "turn-start":
      let turn = m["turn"] as? String ?? ""
      pendingNotices.removeAll { $0.thread == thread && $0.turn != turn }
      if let n = shownNotice, n.thread == thread && n.turn != turn {
        shownNotice = nil
        terminalUntil = 0
        if card.mode == .speech && card.target == thread { bubble?.orderOut(nil) }
      }
    case "gallery":
      if let obj = m["items"], let raw = try? JSONSerialization.data(withJSONObject: obj),
        let values = try? JSONDecoder().decode([PetPicture].self, from: raw) { s.pictures = values }
    case "usage":
      s.usage = text
      if let obj = m["options"], let raw = try? JSONSerialization.data(withJSONObject: obj),
        let values = try? JSONDecoder().decode([UsageChoice].self, from: raw) {
        s.usageChoices = values
        s.usageSelected = m["selected"] as? String ?? ""
      }
    case "budget":
      if let day = m["day"] as? String, (s.config.budgetUsd ?? 0) > 0, warnBudget(text) {
        send(["op":"budget-shown","day":day])
      }
    case "quota-card": if !sleeping { showSpoken(text, title: "Codex 账户额度", duration: 23) }
    case "read-aloud":
      speech.stopSpeaking(at: .immediate)
      speak(text, true, manual: true)
    case "model-list":
      if let source = m["source"] as? String, let models = m["models"] as? [String] {
        s.modelLists[source] = models
        s.modelFeedback = (m["error"] as? String).flatMap { $0.isEmpty ? nil : $0 } ?? "已读取 \(models.count) 个模型"
      }
    case "local-line":
      let manual=m["manual"] as? Bool==true
      if !text.isEmpty && !s.talking && !sleeping && (manual || (!s.config.muted && !focusOn && s.status=="idle")) && bubble?.isVisible != true {
        showSpoken(text,duration:6,mood:.calm,picture:m["picture"] as? String ?? "")
        speak(text,manual ? s.config.voiceChat==true:s.config.voiceWhisper)
      }
    case "action-line":
      if sprite.activeClip?.key == m["clip"] as? String, !s.talking, !sleeping, !s.config.muted,
        (bubble?.isVisible != true || card.mode == .speech), s.status == "idle" { lastCue = uptime; showSpoken(text, duration: 4, picture:m["picture"] as? String ?? "") }
    case "interrupted":
      s.partial = ""
      s.talking = false
      if card.mode == .speech { closeCard() }
    case "partial":
      s.partial = text
      if !sleeping { showSpoken(text, duration: 0, mood: .curious) }
    case "failure":
      s.partial = text
      s.talking = false
      if !sleeping { showSpoken(text, title: "生成提示", duration: 12, mood: .sad) }
    case "reply", "whisper":
      let whisper = (m["type"] as? String == "whisper")
      if sleeping { return }
      s.emotion = m["emotion"] as? String ?? ""
      let action = m["action"] as? String ?? "idle"
      let mood = CardMood(emotion: s.emotion, action: action)
      if !leased && (!whisper || !s.config.muted || m["manual"] as? Bool == true) && uptime >= terminalUntil {
        completedTurn = false; neutralAfterEvent = true; sprite.mirrored=false
        if let key = m["clip"] as? String, !key.isEmpty, performClip(key,speak:false) { lastChatGesture=key }
        else if !whisper,s.emotion=="happy",s.config.chatActions != false,lastChatGesture != filmNamed("bond-blush"),
          let key=filmNamed("bond-blush"),sprite.playClip(key) {lastChatGesture=key}
        else if let key=sprite.film?.states["talk"] ?? sprite.pickClip(sprite.behavior?.whisper,excluding:lastChatGesture) {
          _ = sprite.playClip(key); lastChatGesture=key
        }
      }
      if whisper {
        if (!s.config.muted || m["manual"] as? Bool == true) && !leased {
          sayBubble(text, thread: "", mood: mood, picture: m["picture"] as? String ?? "")
          speak(
            text, m["manual"] as? Bool == true ? s.config.voiceChat == true : s.config.voiceWhisper)
        }
      } else {
        s.partial = ""
        s.talking = false
        if text.isEmpty {
          if card.mode == .speech && !showingWork && cardPriority == 3 { closeCard() }
          return
        }
        showSpoken(
          text, duration: max(9, min(40, Double(text.count) * 0.22)),
          mood: mood, picture: m["picture"] as? String ?? "")
        speak(text, s.config.voiceChat == true)
      }
    case "archive-entry":
      if let pair = m["pair"], let raw = try? JSONSerialization.data(withJSONObject: pair),
        let entry = try? JSONDecoder().decode(ChatPair.self, from: raw)
      {
        s.pairs.append(entry);s.journal.suggest(entry);noticeTouch()
      }
    case "receipt": acceptTicket(m)
    case "notice":
      acceptTicket(m)
      let state = m["state"] as? String ?? ""
      let confirmed=m["verified"] as? Bool==true
      var message = s.ui(titles[state] ?? state)
      if state=="success" {message=confirmed ? s.l("目标已完成","Goal completed"):s.l("回合结束","Turn ended")}
      if m["question"] as? Bool==true {message=s.l("等待你回复","Your reply is needed")}
      if privacy || desk.pending {return}
      if ["success", "error"].contains(state) && !thread.isEmpty {
        message += s.l(" · 会话 "," · Thread ") + thread.suffix(6)
        if m["otherActive"] as? Bool == true { message += s.l("（其他回合仍在进行）"," (other turns active)") }
      }
      if !sleeping && !leased && s.config.notifications && !s.config.muted {
        if (state != "success" || confirmed), m["question"] as? Bool != true, let caption=m["caption"] as? String, !caption.isEmpty { message += " · " + caption }
        if state=="success" || state=="error" { terminalUntil=uptime+10 }
        sayBubble(message, thread: thread, turn: m["turn"] as? String ?? "", mood:CardMood(status:state), priority:state=="waiting-for-approval" ? 3 : 4)
        notify(message, thread)
        speak(message, s.config.voiceNotice)
      }
    case "task-list":
      if let obj = m["items"], let bytes = try? JSONSerialization.data(withJSONObject: obj),
        let t = try? JSONDecoder().decode([PetTask].self, from: bytes)
      {
        s.tasks = t
      }
    case "ui-error":
      card.note = text
      s.health = text
    case "manual-weather": if !sleeping { showSpoken(text, title:"天气",priority:1) }
    case "dream": if sleeping { showSpoken(text, title: "梦话", duration: 7) }
    case "weather": s.weather = text
    case "quota":
      s.quota = text
      if let used = m["used"] as? Double {
        let t = min(5, max(0, Int(used / 20)))
        if t != quotaTier && quotaTier != nil && s.config.automaticQuota == true && !leased
          && !sleeping && !s.config.muted && (bubble?.isVisible != true || cardPriority<=2)
        {
          sprite.playScene(PetScene.allCases.filter { $0.group == "额度" }[t])
          showSpoken(text, title:"Codex 额度",priority:2)
        }
        quotaTier = t
      }
    case "todo":
      if !sleeping && !leased && !s.config.muted {
        sayBubble(text, thread:thread, priority:5)
        speak(text, s.config.voiceTodo)
        if m["completed"] as? Bool == true { act("jumping") }
      }
    default: break
    }
  }
  func speak(_ text: String, _ enabled: Bool, manual: Bool = false) {
    if !privacy && enabled && (manual || !s.config.muted) {
      let u = AVSpeechUtterance(string: text)
      u.voice =
        s.config.voiceName.flatMap { AVSpeechSynthesisVoice(identifier: $0) }
        ?? AVSpeechSynthesisVoice(language: "zh-CN")
      u.volume = Float(s.config.volume)
      speech.speak(u)
    }
  }
  func sayBubble(_ text: String, thread: String, turn: String = "", mood: CardMood = .calm, picture: String = "", priority:Int=3) {
    if privacy {return}
    if s.talking || (bubble?.isVisible == true && (card.mode == .compose || card.mode == .todos || card.mode == .usage)) {
      pendingNotices.removeAll { $0.text == text && $0.thread == thread }
      if pendingNotices.count >= 4 { pendingNotices.removeFirst() }
      pendingNotices.append((text, thread, turn, mood, picture, priority, uptime + 14))
      return
    }
    showSpoken(text,target:thread,duration:10,mood:mood,picture:picture,priority:priority,ticket:receipts[thread+"/"+turn])
    if card.message == text { shownNotice = thread.isEmpty ? nil : (thread,turn) }
  }
  @objc func bubbleClick() {
    if bubbleThread.isEmpty { showChat() } else { openThread(bubbleThread) }
    bubble?.orderOut(nil)
  }
  func openThread(_ id: String) {
    if UUID(uuidString: id) != nil, let u = URL(string: "codex://threads/" + id) {
      NSWorkspace.shared.open(u)
    }
  }
  func requestNotifications() {
    UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { _, _ in }
  }
  func notify(_ text: String, _ id: String) {
    if privacy {return}
    let c = UNMutableNotificationContent()
    c.title = s.character.name
    c.body = text
    c.userInfo = ["thread": id]
    if s.config.sound { c.sound = .default }
    UNUserNotificationCenter.current().add(
      UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil))
  }
  func userNotificationCenter(
    _ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
    withCompletionHandler done: @escaping () -> Void
  ) {
    if let id = response.notification.request.content.userInfo["thread"] as? String {
      DispatchQueue.main.async { self.openThread(id) }
    }
    done()
  }
  func applicationWillTerminate(_ n: Notification) {
    s.journal.flush()
    terminating = true
    dictation.cancel()
    for u in tempImages { try? FileManager.default.removeItem(at: u) }
    if let m = outsideClicks { NSEvent.removeMonitor(m) }
    if let m = menuKeys { NSEvent.removeMonitor(m) }
    heartbeatTimer?.invalidate()
    try? input?.close()
    reader?.readabilityHandler = nil
    stopFlight()
    timers(false)
  }
}
