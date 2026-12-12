import AppKit

struct PetBehavior: Decodable {
  struct Weights: Decodable { let idle, turn, move: Int }
  struct Category: Decodable { let group: String, weight: Int, noMirror: Bool, actions: [String] }
  struct Work: Decodable { let clips, lines: [String] }
  let weights: Weights, categories: [Category], work: [String:Work]
  let idle, turn, moves, whisper, click, drag: [String]
  let impacts: [String]?
  static func load(_ root: URL) -> Self? {
    guard let bytes = try? Data(contentsOf:root.appendingPathComponent("behavior.json")),
          bytes.count < 512 * 1024 else { return nil }
    return try? JSONDecoder().decode(Self.self,from:bytes)
  }
  func next(roll: Double, categoryRoll: Double, fixed: Bool, right: Bool) -> (String,[String]) {
    let n = roll*100
    if n < Double(weights.idle) { return ("idle",idle) }
    if !fixed && n < Double(weights.idle+weights.turn) { return ("turn",turn) }
    if !fixed && n < Double(weights.idle+weights.turn+weights.move) { return ("move",moves) }
    let full = categories.filter { !$0.actions.isEmpty && $0.weight>0 }
    let eligible = full.filter { !(right && $0.noMirror) }
    let pool = eligible.isEmpty ? full : eligible
    var amount = categoryRoll * Double(pool.reduce(0){ $0+$1.weight })
    for c in pool {
      amount -= Double(c.weight)
      if amount <= 0 { return ("action",c.actions) }
    }
    return ("idle",idle)
  }
}

extension Host {
  func installEditMenu() {
    let main=NSMenu(), appItem=NSMenuItem(), root=NSMenuItem()
    main.addItem(appItem); appItem.submenu=NSMenu(title:"Codex Pet Plus")
    let edit = NSMenu(title:"编辑")
    main.addItem(root)
    root.submenu = edit
    for (title,action,key) in [("撤销","undo:","z"),("重做","redo:","Z"),("剪切","cut:","x"),("复制","copy:","c"),
                               ("粘贴","paste:","v"),("全选","selectAll:","a")] {
      edit.addItem(withTitle:title,action:NSSelectorFromString(action),keyEquivalent:key)
    }
    NSApp.mainMenu = main
  }

  func showWorkCaption() {
    guard !privacy, !focusOn, overlay.isVisible, !leased, !sleeping, !s.talking, !s.config.muted, s.config.notifications,
          uptime >= terminalUntil, !workDismissed, !workCaption.isEmpty, !["idle","success","error"].contains(presentedWork),
          bubble?.isVisible != true || showingWork else { return }
    showSpoken(workCaption,target:s.thread,duration:0,mood:CardMood(status:presentedWork),priority:0)
    showingWork = bubble?.isVisible == true && card.mode == .speech && card.message == workCaption
  }

  func acceptPresentation(_ stage: String, caption: String, changedOwner: Bool) {
    let changed = presentedWork != stage || changedOwner
    if changed || workCaption != caption { workDismissed=false }
    workCaption = caption
    if changed {
      let finishing = stage == "idle" && ["success","error"].contains(presentedWork) &&
        sprite.activeClip != nil && overrideUntil > uptime && overrideUntil.isFinite
      presentedWork = stage; lastWorkChange = uptime
      if finishing {
        // The task has ended. Let its one-shot animation finish without retaining working state.
        sprite.row = names.firstIndex(of:"idle") ?? 0
        sprite.index = 0; neutralAfterEvent = true
      } else { overrideUntil = 0 }
      if !finishing && !sleeping && !leased && !sprite.held && !windowImage.held {
        if !sprite.held && !windowImage.held && stage != "idle" { stopFlight() }
        workPose()
      }
    }
    if stage == "idle" || ["success","error"].contains(stage) {
      if showingWork { showingWork = false; bubble?.orderOut(nil) }
      return
    }
    showWorkCaption()
  }

  func receiveWork(_ stage: String, caption: String, key: String) {
    if stage != "idle" {routine=[]}
    let ownerChanged = key != lastWorkKey
    lastWorkKey = key
    pendingReview?.invalidate(); pendingReview=nil
    let remaining = 5 - (uptime-lastWorkChange)
    if stage == "review" && presentedWork == "working" && remaining>0 && !ownerChanged {
      pendingReview = Timer.scheduledTimer(withTimeInterval:remaining,repeats:false) { [weak self] _ in
        guard let self, self.lastWorkKey == key else { return }
        self.acceptPresentation(stage,caption:caption,changedOwner:false)
      }
    } else { acceptPresentation(stage,caption:caption,changedOwner:ownerChanged) }
  }

  func idleStep() {
    guard !leased, !sleeping, !sprite.held, !windowImage.held, flight == nil, overlay.isVisible,
          overrideUntil <= uptime, s.status == "idle", uptime >= nextIdleAction else { return }
    if let film=sprite.film {
      idleMovie(film,roll:Double.random(in:0..<1))
      return
    }
    if neutralAfterEvent {
      neutralAfterEvent=false; completedTurn=false
      if let key=sprite.pickClip(sprite.behavior?.idle) { sprite.mirrored=facingRight; _=sprite.playClip(key) }
      else { sprite.pose("idle"); nextIdleAction=uptime+2.7 }
      return
    }
    guard s.config.randomActions ?? true else {
      if sprite.activeClip != nil { sprite.pose("idle") }
      return
    }
    guard let plan = sprite.behavior else {
      if let clip = sprite.pickClip(sprite.clipLibrary?.idle) { _ = sprite.playClip(clip) }
      else { sprite.pose("idle"); nextIdleAction=uptime+2.7 }
      return
    }
    // Apply the orientation only once the preceding turn finishes.
    if completedTurn {
      facingRight.toggle(); completedTurn = false
    }
    let (kind,pool) = plan.next(roll:Double.random(in:0..<1),categoryRoll:Double.random(in:0..<1),
                                fixed:s.config.roaming != true,right:facingRight)
    guard let key = sprite.pickClip(pool,excluding:lastRandomClip) else { return }
    if kind == "move" && !canTravel {
      let (_,stationary) = plan.next(roll:0.99,categoryRoll:Double.random(in:0..<1),fixed:true,right:facingRight)
      if let other = sprite.pickClip(stationary,excluding:lastRandomClip) {
        _ = performClip(other,speak:false,remember:false)
        lastRandomClip=other
      }
      return
    }
    if performClip(key,speak:false,remember:false) {
      completedTurn = kind == "turn"
      lastRandomClip = key
    }
  }

  // A quiet draw leaves the breathing loop and pointer tracking alone.
  // Disabled choices also become quiet time, so disabling roaming never
  // increases the number of performances. Manual requests bypass cooldowns.
  func idleMovie(_ film:FilmPlayer,roll:Double) {
    nextIdleAction=uptime+Double.random(in:5...10)
    neutralAfterEvent=false
    guard !film.tracking else {return}
    if film.time.wanted != film.time.idle {sprite.pose("idle")}
    if naturalMovie(film,roll:roll) {return}
    guard s.config.randomActions ?? true, !s.talking, !overPet, !showingWork,
          bubble?.isVisible != true, !focusOn, let plan=sprite.behavior else {return}
    switch roll {
    case ..<0.60: return
    case ..<0.85:
      let pool=plan.idle.filter{$0 != film.time.idle.key}+plan.turn
      if let key=sprite.pickClip(pool,excluding:lastEveryday) {
        lastEveryday=key;_=performClip(key,speak:false,remember:false)
      }
    case ..<0.95:
      guard uptime>=nextRandomShow else{return}
      let pool=plan.categories.flatMap{$0.actions}.filter{sprite.clipLibrary?.clips[$0]?.travel==nil}
      if let key=sprite.pickClip(pool,excluding:lastRandomClip),performClip(key,speak:false,remember:false) {
        lastRandomClip=key;nextRandomShow=uptime+180
      }
    default:
      guard s.config.roaming==true,canTravel,let key=sprite.pickClip(plan.moves,excluding:lastEveryday) else{return}
      lastEveryday=key;_=performClip(key,speak:false,remember:false)
    }
  }

  var canTravel: Bool {
    let area = (s.config.placement == "codex" ? codexBounds : nil) ?? overlay.screen?.visibleFrame
    return (area?.width ?? 0)-overlay.frame.width>12
  }
}
