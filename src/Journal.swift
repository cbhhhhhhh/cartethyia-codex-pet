import AppKit
import SwiftUI

struct CompanionTraits: Decodable {
  let hue, paper, focus, gift, tone: String
  let rhythm: Double
  let show, roam: Int
  let habits: [[String]]
  let touch, lines: [String]
  static let all: [String: Self] = {
    guard let url = Bundle.main.url(forResource: "companions", withExtension: "json"),
      let data = try? Data(contentsOf: url)
    else { return [:] }
    return (try? JSONDecoder().decode([String: Self].self, from: data)) ?? [:]
  }()
}

struct Keepsake: Codable, Identifiable {
  var id = UUID().uuidString
  var text: String
  var kind: String
  var source: String
  var at = Date().timeIntervalSince1970
  var expires: Double = 0
  var pending = false
  var expired: Bool { expires > 0 && expires <= Date().timeIntervalSince1970 }
}
struct Milestone: Codable, Identifiable {
  let id: String
  var at = Date().timeIntervalSince1970
}
struct Album: Codable {
  var met = Date().timeIntervalSince1970
  var together = 0, focused = 0, interactions = 0
  var memories = [Keepsake](), forgotten = [String](), moments = [Milestone]()
  var favorites = [String](), art = [String](), plays = [String: Int]()
  var recent = [String]()
  var mode = "natural"
  var suggest = false, growing = true
  var pace = 1.0
  var tier: Int {
    guard growing else { return 0 }
    return [(3600, 4), (21600, 15), (86400, 40), (360000, 100)].filter {
      together >= $0.0 && interactions >= $0.1
    }.count
  }
  var days: Int {
    let cal = Calendar.current
    let first = cal.startOfDay(for: Date(timeIntervalSince1970: met))
    return max(
      1, (cal.dateComponents([.day], from: first, to: cal.startOfDay(for: Date())).day ?? 0) + 1)
  }
  mutating func celebrate(_ key: String) {
    if growing && !moments.contains(where: { $0.id == key }) {
      moments.insert(Milestone(id: key), at: 0)
    }
  }
  mutating func tick(seconds: Int, visible: Bool, focus: Bool, birthday: String) {
    guard growing, (1...45).contains(seconds) else { return }
    if visible { together += seconds }
    if focus { focused += seconds }
    guard visible || focus else { return }
    for day in [7, 30, 100, 365] where days == day { celebrate("day\(day)") }
    let c = Calendar.current.dateComponents([.year, .month, .day], from: Date())
    if birthday == String(format: "%02d-%02d", c.month!, c.day!) { celebrate("birthday\(c.year!)") }
    if tier > 0 { celebrate("tier\(tier)") }
  }
  static func candidate(_ input: String) -> String? {
    let text = input.trimmingCharacters(in: .whitespacesAndNewlines)
    guard (4...140).contains(text.count),
      text.range(
        of:
          #"(?i)(密钥|密码|验证码|sk-|bearer|token|password|私钥|https?://|[0-9]{7}|@|/Users/|别记|不要记|不必记|[?？])"#,
        options: .regularExpression) == nil,
      text.range(
        of:
          #"(?i)^(记住|请记住|以后叫我|我(叫|是|喜欢|不喜欢|希望|习惯|正在|最近|在准备|的生日)|I (am|like|prefer|love)|call me |remember )"#,
        options: .regularExpression) != nil
    else { return nil }
    return text
  }
  mutating func put(_ note: Keepsake) {
    let clean = String(note.text.trimmingCharacters(in: .whitespacesAndNewlines).prefix(320))
    guard !clean.isEmpty,
      !memories.contains(where: { $0.id != note.id && $0.text == clean && !$0.expired })
    else { return }
    var copy = note
    copy.text = clean
    memories.removeAll { $0.id == note.id }
    if copy.pending && memories.filter(\.pending).count >= 8 { return }
    if memories.count < 256 {
      memories.insert(copy, at: 0)
      if !copy.pending { celebrate("memory") }
    }
  }
  mutating func forget(_ id: String) {
    guard let entry = memories.first(where: { $0.id == id }) else { return }
    if !entry.source.isEmpty && !forgotten.contains(entry.source) { forgotten.append(entry.source) }
    memories.removeAll { $0.id == id }
  }
}

final class Journal: ObservableObject {
  @Published private(set) var value = Album()
  @Published var problem = ""
  private(set) var role = ""
  private var file: URL?, dirty = false, blocked = false
  var edited: (() -> Void)?
  func select(_ id: String, folder: URL) {
    guard id != role else { return }
    flush()
    role = id
    guard id.range(of: #"^[\w-][\w -]{0,63}$"#,options:.regularExpression) != nil else {
      value=Album()
      file=nil
      dirty=false
      blocked=true
      problem="此角色目录无法安全保存日记。"
      return
    }
    blocked = false
    problem = ""
    dirty = false
    file = folder.appendingPathComponent("companions").appendingPathComponent(id + ".json")
    if let url = file, FileManager.default.fileExists(atPath: url.path) {
      do { value = try JSONDecoder().decode(Album.self, from: Data(contentsOf: url)) } catch {
        value = Album()
        blocked = true
        problem = "日记未能读取，原文件已保留。"
      }
    } else {
      var book = Album()
      book.celebrate("met")
      value = book
      dirty = true
      flush()
    }
  }
  func flush() {
    guard let url = file, dirty, !blocked else { return }
    do {
      try FileManager.default.createDirectory(
        at: url.deletingLastPathComponent(), withIntermediateDirectories: true,
        attributes: [.posixPermissions: 0o700])
      try JSONEncoder().encode(value).write(to: url, options: .atomic)
      try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: url.path)
      dirty = false
      problem = ""
    } catch { problem = "日记写入失败，请检查可用空间。" }
  }
  func update(sync: Bool = true, _ change: (inout Album) -> Void) {
    guard !blocked else { return }
    var next = value
    change(&next)
    if next.memories.contains(where: \.expired) {
      for item in next.memories.filter(\.expired) { next.forget(item.id) }
    }
    value = next
    dirty = true
    flush()
    if sync { edited?() }
  }
  func prompt(_ cfg: Config) -> [String: Any] {
    guard role == cfg.pack, !blocked else { return [:] }
    let notes = value.memories.filter { !$0.pending && !$0.expired }
    return [
      "_notes": notes.map { ["text": $0.text, "expires": $0.expires] as [String: Any] },
      "_suppress": Array(Set(value.forgotten + value.memories.map(\.source)).subtracting([""])),
      "_tier": value.tier, "_pace": value.mode,
    ]
  }
  func suggest(_ pair: ChatPair) {
    guard value.suggest, !value.forgotten.contains(pair.id),
      let text = Album.candidate(pair.user)
    else { return }
    update { $0.put(Keepsake(text: text, kind: "preference", source: pair.id, pending: true)) }
  }
}
extension CompanionState {
  var traits: CompanionTraits? { CompanionTraits.all[config.pack] }
}

struct PetStroke {
  var last = CGPoint.zero, at = -1.0, distance = 0.0, direction = 0, turns = 0
  mutating func track(_ p: CGPoint, in rect: CGRect, now: Double) -> Bool {
    guard rect.width > 0, rect.height > 0, rect.contains(p),
      (0.54...0.94).contains((p.y - rect.minY) / rect.height)
    else {
      self = Self()
      return false
    }
    if now - at > 0.46 {
      self = Self()
      last = p
      at = now
      return false
    }
    let d = p.x - last.x
    guard abs(d) > rect.width * 0.027 else { return false }
    let sign = d < 0 ? -1 : 1
    if direction != 0 && direction != sign { turns += 1 }
    distance += abs(d)
    last = p
    direction = sign
    at = now
    if turns >= 2 && distance > rect.width * 0.42 {
      self = Self()
      return true
    }
    return false
  }
}
extension Host {
  func screenStateChanged() {
    previousBeat = uptime
    desk.focus.last = uptime
    if privacy {
      desk.away(true, at: Date().timeIntervalSince1970)
      badgePanel?.orderOut(nil)
      deskPanel?.orderOut(nil)
      speech.stopSpeaking(at: .immediate)
      dictation.cancel()
      pendingNotices = []
      heldSpeech = [:]
      showingWork = false
    }
    updatePlacement()
    updateBadge()
    sendConfig()
  }
  func companionTimer() {
    if let session = CGSessionCopyCurrentDictionary() as? [String: Any] {
      displayLocked = session["CGSSessionScreenIsLocked"] as? Bool == true
    }
    s.journal.edited = { [weak self] in self?.sendConfig() }
    let dc = DistributedNotificationCenter.default()
    for which in ["com.apple.screenIsLocked", "com.apple.screenIsUnlocked"] {
      dc.addObserver(forName: NSNotification.Name(which), object: nil, queue: .main) {
        [weak self] _ in
        self?.displayLocked = which.hasSuffix("Locked")
        self?.screenStateChanged()
      }
    }
    for which in [
      NSWorkspace.screensDidSleepNotification, NSWorkspace.screensDidWakeNotification,
      NSWorkspace.sessionDidResignActiveNotification,
      NSWorkspace.sessionDidBecomeActiveNotification,
    ] {
      NSWorkspace.shared.notificationCenter.addObserver(forName: which, object: nil, queue: .main) {
        [weak self] _ in
        if which == NSWorkspace.screensDidSleepNotification
          || which == NSWorkspace.screensDidWakeNotification
        {
          self?.displayAsleep = which == NSWorkspace.screensDidSleepNotification
        } else {
          self?.inactiveSession = which == NSWorkspace.sessionDidResignActiveNotification
        }
        self?.screenStateChanged()
      }
    }
    lifeTimer = Timer.scheduledTimer(withTimeInterval: 10, repeats: true) { [weak self] _ in
      self?.journalBeat()
    }
    lifeTimer?.tolerance = 1
  }
  var canCount: Bool {
    !displayLocked && !displayAsleep
      && CGSessionCopyCurrentDictionary().map {
        ($0 as NSDictionary)["CGSSessionScreenIsLocked"] as? Bool != true
      } == true
  }
  func journalBeat() {
    let seconds = Int(uptime - previousBeat)
    previousBeat += Double(seconds)
    let b = s.journal.value
    guard !privacy, seconds > 0, seconds < 35, canCount else { return }
    let visible = !sleeping && (overlay.isVisible || windowPet.isVisible) && !leased
    if visible && s.config.offlineLines == true && maySpeakLocally {
      if firstGreeting {
        firstGreeting = false
        localLine("greeting", index: Int.random(in: 0...2))
      } else if uptime >= nextBreak && uptime - lastContact < 1800 {
        nextBreak = uptime + 3600
        localLine("rest")
      } else if uptime - lastLocalLine >= max(300, Double(s.config.minutes * 60)),
        Double.random(in: 0...1) < 0.24
      {
        localLine("lines", index: Int.random(in: 0...2))
      }
    }
    guard b.growing else { return }
    guard visible || focusOn else { return }
    let date = s.config.sharedBirthday ?? ""
    s.journal.update(sync: false) {
      $0.tick(seconds: seconds, visible: visible, focus: focusOn, birthday: date)
    }
    if s.journal.value.tier != b.tier { sendConfig() }
    if b.moments.count < s.journal.value.moments.count, visible, maySpeakLocally {
      _ = react("keepsake")
      let token = s.journal.value.moments.first?.id ?? ""
      let tag = token.hasPrefix("birthday") ? "birthday" : "anniversary"
      localLine(tag)
    }
  }
  func noticeTouch(_ name: String = "") {
    guard uptime >= lastContact + 3 else { return }
    lastContact = uptime
    s.journal.update(sync: false) { book in
      if book.growing {
        book.interactions += 1
        if !name.isEmpty { book.plays[name, default: 0] += 1 }
      }
    }
  }
  var maySpeakLocally: Bool {
    let cfg = s.config
    let hour = Calendar.current.component(.hour, from: Date())
    let quiet =
      cfg.quietStart < cfg.quietEnd
      ? (cfg.quietStart..<cfg.quietEnd).contains(hour)
      : cfg.quietStart != cfg.quietEnd && (hour >= cfg.quietStart || hour < cfg.quietEnd)
    return !quiet && cfg.whispers && !focusOn && !privacy && !cfg.muted && !sleeping && !leased
      && !s.talking && s.status == "idle" && !["work", "quiet"].contains(s.journal.value.mode)
      && bubble?.isVisible != true && uptime > lastLocalLine + max(300, Double(cfg.minutes * 60))
  }
  func localLine(_ event: String, index: Int = 0) {
    guard s.config.offlineLines==true,maySpeakLocally else { return }
    lastLocalLine = uptime
    send(["op": "local-line", "event": event, "index": index, "roleToken": roleToken])
  }
  func filmNamed(_ id: String) -> String? {
    sprite.clipLibrary?.clips.first(where: { $0.value.film?.id == id })?.key
  }
  @discardableResult func react(_ id: String) -> Bool {
    guard !privacy, !sprite.held, !windowImage.held, !leased, !s.talking, !sleeping,
      overrideUntil <= uptime, s.status == "idle", sequenceID == nil,
      let name = filmNamed("bond-" + id), performClip(name, speak: false, remember: false)
    else { return false }
    routine = []
    nextIdleAction = uptime + 5.6
    return true
  }
  func respondToHand(_ point: CGPoint, rect: CGRect) {
    guard !sleeping, s.status == "idle", !leased, !s.talking, !sprite.held, !windowImage.held,
      flight == nil, sequenceID == nil, uptime >= nextPetting
    else { return }
    if stroke.track(point, in: rect, now: uptime), react("caress") {
      nextPetting = uptime + 9
      noticeTouch()
      localLine("touch", index: 0)
    }
  }
  func naturalMovie(_ film: FilmPlayer, roll: Double) -> Bool {
    let book = s.journal.value
    guard let profile = s.traits else { return false }
    let quiet = book.mode == "quiet"
    let lively = book.mode == "lively"
    let timing =
      quiet
      ? 2.8
      : lively
        ? 0.64
        : book.mode == "custom" ? max(0.4, min(3, book.pace)) : 1.0 - 0.03 * Double(book.tier)
    nextIdleAction = uptime + Double.random(in: 5...10) * profile.rhythm * timing
    if book.mode == "work" || s.config.randomActions == false || s.talking || showingWork
      || bubble?.isVisible == true || overPet || sequenceID != nil
    {
      routine = []
      return true
    }
    if focusOn {
      routine = []
      if uptime > nextStudy, let key = filmNamed(profile.focus) {
        nextStudy = uptime + 150
        _ = performClip(key, speak: false, remember: false)
      }
      return true
    }
    if !routine.isEmpty && !quiet {
      let next = routine.removeFirst()
      if let key = filmNamed(next) {
        _ = performClip(key, speak: false, remember: false)
        nextIdleAction = uptime + 3
      }
      return true
    }
    if roll < (quiet ? 0.81 : 0.58) { return true }
    if !quiet && roll >= 1 - Double(profile.roam) / 100 && s.config.roaming == true && canTravel,
      let key = sprite.pickClip(sprite.behavior?.moves, excluding: lastEveryday)
    {
      lastEveryday = key
      _ = performClip(key, speak: false, remember: false)
      return true
    }
    if !quiet, roll > 1 - Double(profile.roam + profile.show) / 100, uptime > nextRandomShow {
      var pool = Array(profile.habits.indices).filter {
        !book.recent.prefix(2).contains(profile.habits[$0].first ?? "")
      }
      if pool.isEmpty { pool = Array(profile.habits.indices) }
      if let i = pool.randomElement(), let id = profile.habits[i].first, let key = filmNamed(id),
        performClip(key, speak: false, remember: false)
      {
        routine = Array(profile.habits[i].dropFirst())
        s.journal.update(sync: false) { $0.recent = Array(([id] + $0.recent).prefix(6)) }
        nextRandomShow = uptime + max(100, 180 * timing)
        nextIdleAction = uptime + 3
        if s.config.offlineLines == true { localLine("lines", index: i) }
        return true
      }
    }
    if !quiet && uptime > lastContact + 900 && uptime > nextDoze && react("doze") {
      nextDoze = uptime + 1600
      return true
    }
    if let plan = sprite.behavior,
      let key = sprite.pickClip(
        plan.idle.filter { $0 != film.time.idle.key } + plan.turn, excluding: lastEveryday)
    {
      lastEveryday = key
      _ = performClip(key, speak: false, remember: false)
    }
    return true
  }
}
