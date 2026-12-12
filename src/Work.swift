import AVFoundation
import AppKit
import SwiftUI

struct WorkRow: Codable, Identifiable, Equatable {
  let id, host, thread, turn, state, tool, progress, task: String
  let children: Int
  let started, at: Double
  let unread: Bool
  var waiting: Bool { state == "approval" || state == "question" }
  var live: Bool { waiting || ["working", "thinking", "review"].contains(state) }
  var attention: Bool { unread && (waiting || state == "error") }
  var symbol: String {
    switch state {
    case "question": return "questionmark.bubble.fill"
    case "approval": return "hand.raised.fill"
    case "error": return "exclamationmark.triangle.fill"
    case "success": return "checkmark.seal.fill"
    case "ended": return "flag.checkered"
    case "stale", "offline": return "wifi.slash"
    case "review": return "doc.text.magnifyingglass"
    case "working": return "terminal.fill"
    case "thinking": return "ellipsis.bubble.fill"
    default: return "circle.dashed"
    }
  }
  func label(_ s: CompanionState) -> String {
    let labels = [
      "approval": ("等待审批", "Approval"), "question": ("等待你回复", "Reply needed"),
      "error": ("发生错误", "Error"),
      "working": ("执行中", "Working"), "thinking": ("思考中", "Thinking"),
      "review": ("检查中", "Reviewing"),
      "success": ("目标已完成", "Goal met"), "ended": ("回合结束", "Turn ended"),
      "stale": ("状态已过期", "Stale"),
      "aborted": ("已中断", "Interrupted"), "offline": ("暂时无法连接", "Unavailable"),
      "empty": ("暂无可确认的回合", "No confirmed turns"),
    ]
    let p = labels[state] ?? ("未知", "Unknown")
    return s.l(p.0, p.1)
  }
  func title(_ s: CompanionState) -> String {
    let prefix = host.isEmpty ? s.l("本机", "Mac") : host
    return prefix
      + (thread.isEmpty ? "" : " · " + String(thread.suffix(6)) + " / " + String(turn.suffix(4)))
  }
  func detail(_ s: CompanionState, now: Double) -> String {
    var a = [String]()
    if started > 0 {
      let n = max(0, Int((live ? now : at) - started))
      a.append(String(format: "%d:%02d", n / 60, n % 60))
    } else if !thread.isEmpty {
      a.append(Date(timeIntervalSince1970: at).formatted(date: .omitted, time: .shortened))
    }
    if !tool.isEmpty { a.append(tool) }
    if !progress.isEmpty { a.append(progress) }
    if children > 0 { a.append(s.l("子任务 ", "Subtasks ") + String(children)) }
    return a.joined(separator: "  ·  ")
  }
}

struct FocusPeriod {
  var task = "", remaining = 0.0, duration = 0.0, last = 0.0, paused = false
  var active: Bool { remaining > 0 }
  var running: Bool { active && !paused }
  var clock: String {
    let n = Int(ceil(remaining))
    return String(format: "%02d:%02d", n / 60, n % 60)
  }
  mutating func advance(_ now: Double, available: Bool) -> Bool {
    defer { last = now }
    guard running, available, now >= last, now - last < 5 else { return false }
    remaining = max(0, remaining - (now - last))
    return !active
  }
}

final class WorkDesk: ObservableObject {
  @Published var rows = [WorkRow]()
  @Published var remotes = [String]()
  @Published var focus = FocusPeriod()
  @Published var until: Date?
  @Published var recap = [String]()
  @Published var page = 0
  @Published var pinned = Set<String>()
  var meeting: Bool { until != nil }
  var attention: [WorkRow] { rows.filter(\.attention) }
  private var goneAt: Double?
  var pending: Bool { goneAt != nil }
  var brief: [WorkRow] { rows.filter { $0.unread && recap.contains($0.id) } }
  func away(_ leaving: Bool, at: Double) {
    if leaving {
      if goneAt == nil { goneAt = at }
      return
    }
    guard let start = goneAt else { return }
    goneAt = nil
    recap = rows.filter { $0.unread && ($0.at >= start || recap.contains($0.id)) }.map(\.id)
  }
  func update(_ data: [WorkRow]) {
    if data != rows { rows = data }
    let known = Set(data.map(\.id))
    if !pinned.isSubset(of: known) { pinned.formIntersection(known) }
  }
  // Remote consent is machine-local. It never travels with a profile or its backups.
  private let consent = support.appendingPathComponent("monitors-060.json")
  func loadConsent() {
    if let data = try? Data(contentsOf: consent),
      let hosts = try? JSONDecoder().decode([String].self, from: data)
    {
      remotes = Array(hosts.filter(Self.validHost).prefix(6))
    }
  }
  static func validHost(_ name: String) -> Bool {
    name.range(of: "^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$", options: .regularExpression) != nil
      && !name.contains("\n")
  }
  func allow(_ list: [String]) -> Bool {
    guard list.count <= 6, list.allSatisfy(Self.validHost) else { return false }
    do {
      try JSONEncoder().encode(list).write(to: consent, options: .atomic)
      remotes = list
      rows.removeAll { !$0.host.isEmpty && !list.contains($0.host) }
      return true
    } catch { return false }
  }
}

extension Host {
  var focusOn: Bool { s.config.focus || desk.focus.running }
  var privacy: Bool { desk.meeting || displayLocked || displayAsleep || inactiveSession }
  func deskPulse() {
    if let end = desk.until, end <= Date() { endMeeting() }
    let idle =
      [CGEventType.mouseMoved, .leftMouseDown, .keyDown, .scrollWheel, .leftMouseDragged].map {
        CGEventSource.secondsSinceLastEventType(.combinedSessionState, eventType: $0)
      }.min() ?? 0
    let away = privacy || idle >= 180
    let returned = desk.pending && !away
    desk.away(away, at: Date().timeIntervalSince1970)
    if returned && !desk.brief.isEmpty && !s.config.muted && s.config.notifications && !sleeping {
      popDesk(brief: true)
    } else if returned && overlay.isVisible && !sleeping && !focusOn
      && s.journal.value.mode != "work"
    {
      _ = react("awaken")
    }
    if desk.focus.running {
      if desk.focus.advance(uptime, available: !privacy) {
        journalBeat()
        s.journal.update(sync: false) { $0.celebrate("focus") }
        sendConfig()
        let key = desk.focus.task
        desk.focus = FocusPeriod()
        if !privacy && !sleeping && !s.config.muted && s.config.notifications {
          _ = react("blush")
          sayBubble(
            s.l("这段专注结束啦，休息一下吧。", "Time for a short break.")
              + (s.tasks.contains { $0.id == key && !$0.done }
                ? s.l(" 待办由你确认完成。", " Mark your to-do done when ready.") : ""),
            thread: "", priority: 2)
        }
      }
    }
    updateBadge()
  }
  func startFocus(_ minutes: Int, task: String) {
    journalBeat()
    let n = Double(min(180, max(1, minutes)) * 60)
    desk.focus = FocusPeriod(task: task, remaining: n, duration: n, last: uptime)
    sendConfig()
  }
  func adjustFocus(cancel: Bool = false) {
    journalBeat()
    if cancel {
      desk.focus = FocusPeriod()
    } else {
      desk.focus.last = uptime
      desk.focus.paused.toggle()
    }
    sendConfig()
  }
  @objc func meetingShortcut() { if desk.meeting { endMeeting() } else { beginMeeting(0) } }
  func beginMeeting(_ minutes: Int) {
    journalBeat()
    desk.until =
      minutes > 0 ? Date().addingTimeInterval(TimeInterval(60 * minutes)) : .distantFuture
    desk.away(true, at: Date().timeIntervalSince1970)
    speech.stopSpeaking(at: .immediate)
    dictation.cancel()
    galleryPreview?.orderOut(nil)
    pendingNotices = []
    heldSpeech = [:]
    showingWork = false
    badgePanel?.orderOut(nil)
    deskPanel?.orderOut(nil)
    bubble?.orderOut(nil)
    mainWindow?.orderOut(nil)
    wizardWindow?.orderOut(nil)
    updatePlacement()
    sendConfig()
    menu()
  }
  @objc func endMeeting() {
    desk.until = nil
    desk.focus.last = uptime
    updatePlacement()
    sendConfig()
    menu()
  }
  func acknowledge(_ rows: [WorkRow]) {
    let ids = rows.filter(\.unread).map(\.id)
    guard !ids.isEmpty else { return }
    send(["op": "board-read", "ids": ids])
    desk.recap.removeAll { ids.contains($0) }
  }
  func visit(_ r: WorkRow) {
    guard r.host.isEmpty && UUID(uuidString: r.thread) != nil else { return }
    acknowledge([r])
    deskPanel?.orderOut(nil)
    openThread(r.thread)
  }
  @objc func openDesk() {
    deskPanel?.orderOut(nil)
    mainPage(.work)
  }
  @objc func toggleDesk() {
    if deskPanel?.isVisible == true { deskPanel?.orderOut(nil) } else { popDesk() }
  }
  func popDesk(brief: Bool = false) {
    guard !privacy, overlay.isVisible, !sleeping, !leased else { return }
    let p = deskPanel ?? workPanel(width: 292, height: 186)
    p.contentView = NSHostingView(rootView: MiniDesk(s: s, d: desk, host: self, brief: brief))
    deskPanel = p
    anchorDesk()
    p.orderFrontRegardless()
    if brief {
      DispatchQueue.main.asyncAfter(deadline: .now() + 14) { [weak self, weak p] in
        if self?.deskPanel === p { p?.orderOut(nil) }
      }
    }
  }
  private func workPanel(width: CGFloat, height: CGFloat) -> NSPanel {
    let p = NSPanel(
      contentRect: NSRect(x: 0, y: 0, width: width, height: height),
      styleMask: [.nonactivatingPanel, .borderless], backing: .buffered, defer: false)
    p.isReleasedWhenClosed = false
    p.backgroundColor = .clear
    p.isOpaque = false
    p.hasShadow = true
    p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
    p.level = NSWindow.Level(rawValue: overlay.level.rawValue + 1)
    return p
  }
  func anchorDesk() {
    guard let area = overlay.screen?.visibleFrame ?? NSScreen.main?.visibleFrame else { return }
    let rect = overlay.frame
    func put(_ p: NSPanel?, x: CGFloat, y: CGFloat) {
      guard let p else { return }
      let point = CGPoint(
        x: max(area.minX, min(x, area.maxX - p.frame.width)),
        y: max(area.minY, min(y, area.maxY - p.frame.height)))
      if point != p.frame.origin { p.setFrameOrigin(point) }
    }
    put(badgePanel, x: rect.midX + rect.width * 0.15, y: rect.maxY - rect.height * 0.19)
    put(deskPanel, x: rect.midX - 146, y: rect.maxY + 180 > area.maxY ? rect.minY - 190 : rect.maxY)
  }
  func updateBadge() {
    guard
      overlay.isVisible && !leased && !privacy && !sleeping && !s.config.muted
        && s.config.notifications
    else {
      badgePanel?.orderOut(nil)
      deskPanel?.orderOut(nil)
      return
    }
    let count = desk.attention.count
    if count < 1 || sprite.held || flight != nil {
      if badgePanel?.isVisible == true { badgePanel?.orderOut(nil) }
    } else {
      if badgePanel == nil {
        let p = workPanel(width: 28, height: 26)
        let b = NSButton(title: "", target: self, action: #selector(toggleDesk))
        b.bezelStyle = .circular
        b.isBordered = false
        b.font = NSFont.boldSystemFont(ofSize: 13)
        b.wantsLayer = true
        b.layer?.backgroundColor = NSColor.systemOrange.cgColor
        b.layer?.cornerRadius = 13
        b.contentTintColor = .white
        b.setAccessibilityLabel(s.l("待处理的任务", "Tasks needing attention"))
        p.contentView = b
        badgePanel = p
      }
      if let b = badgePanel?.contentView as? NSButton, b.title != "\(count)" {
        b.title = "\(count)"
      }
      if badgePanel?.isVisible != true {
        anchorDesk()
        badgePanel?.orderFrontRegardless()
      }
    }
    if count > 0 || deskPanel?.isVisible == true { anchorDesk() }
  }
}
