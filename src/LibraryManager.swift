import AppKit
import Foundation
import SwiftUI

func packPart(_ root: URL, _ kind: String) -> URL? {
  guard let d = try? Data(contentsOf: root.appendingPathComponent("character.json")),
    let m = try? JSONDecoder().decode(CharacterInfo.self, from: d),
    m.id.range(of: "^[a-z0-9_-]+$", options: .regularExpression) != nil,
    characterVersion(m.version) != nil
  else { return nil }
  let folder = support.appendingPathComponent("characters/\(m.id)/parts/\(m.version)/\(kind)")
  guard
    folder.resolvingSymlinksInPath().path.hasPrefix(
      support.resolvingSymlinksInPath().path + "/characters/"),
    FileManager.default.fileExists(atPath: folder.appendingPathComponent("part.json").path)
  else { return nil }
  return folder
}
func hdAvailable(_ root: URL) -> Bool {
  packPart(root, "hd") != nil
    || FileManager.default.fileExists(atPath: root.appendingPathComponent("films/idle.mov").path)
}
func hdFile(_ root: URL, _ name: String) -> URL? {
  for base in [root, packPart(root, "hd")].compactMap({ $0 }) {
    if let file = localArt(base, name), FileManager.default.fileExists(atPath: file.path) {
      return file
    }
  }
  return nil
}
func readableSize(_ bytes: Int64) -> String {
  let mb = Double(bytes) / 1_048_576
  if mb >= 1024 { return String(format: "%.2f GiB", mb / 1024) }
  if mb > 0 && mb < 0.1 { return "< 0.1 MiB" }
  return String(format: "%.1f MiB", mb)
}

struct Inventory: Decodable {
  struct Part: Decodable { let bytes, installed, partial: Int64 }
  struct Role: Decodable, Identifiable {
    let id, name, current, available: String
    let parts: [String: Part]
    let upgrade: Bool
  }
  var roles = [Role]()
  var profiles = [String]()
  var app: Int64 = 0, runtime: Int64 = 0, cache: Int64 = 0, personal: Int64 = 0, free: Int64 = 0,
    builtin: Int64 = 0, managed: Int64 = 0
}
struct PackJob: Equatable, Identifiable {
  let role, kind: String
  var repair = false
  var id: String { role + "-" + kind }
  var label: String {
    let name =
      CharacterInfo.catalog.first(where: { $0.id == role })?.name
      ?? (role == "app" ? "应用更新" : "卡提希娅")
    return name + " · " + (["hd": "2K 原片", "web": "网页舞台", "standard": "标准资源"][kind] ?? "安装包")
  }
}
struct UpdateInfo: Decodable {
  let version, notes: String
  let bytes: Int64
  let newer: Bool
}
enum ServiceSection: String, CaseIterable, Identifiable {
  case storage = "存储与更新"
  case backup = "数据迁移"
  case health = "连接诊断"
  var id: Self { self }
}
final class LibraryManager: ObservableObject {
  unowned let host: Host
  @Published var inventory = Inventory()
  @Published var current: PackJob?
  @Published var queue = [PackJob]()
  @Published var progress = ""
  @Published var message = ""
  @Published var note = ""
  @Published var update: UpdateInfo?
  @Published var busy = false
  @Published var section = ServiceSection.storage
  @Published var reports = [String: String]()
  @Published var profileChoices = [String: [String]]()
  @Published var downloadPath: URL?
  @Published var retry: PackJob?
  var readyWeb: String?
  private var snapshotID = 0
  var preferences: UserDefaults { UserDefaults.standard }
  init(_ host: Host) { self.host = host }
  func record(_ role: String) -> Inventory.Role? { inventory.roles.first { $0.id == role } }
  func run(_ args: [String], _ complete: @escaping (Bool, String) -> Void) {
    host.runResource("maintenance.py", args, completion: complete)
  }
  func decode<T: Decodable>(_ t: T.Type, _ text: String) -> T? {
    try? JSONDecoder().decode(T.self, from: Data(text.utf8))
  }
  func start() {
    guard host.s.profile == "main" else {
      refresh()
      return
    }
    busy = true
    run(["migrate"]) { ok, text in
      self.busy = false
      if let response = self.decode([String: [String]].self, text), ok {
        let changed = response["migrated"] ?? []
        if !changed.isEmpty {
          self.reload(changed.contains(self.host.s.config.pack))
          self.message = "已迁移 \(changed.count) 位伙伴，原有设置和对话保留。"
        }
        if let issues = response["issues"], !issues.isEmpty {
          self.message = issues.joined(separator: "、") + " 的旧资源仍保留，请在角色库检查。"
        }
        self.cleanup()
      } else {
        self.message = text
      }
      self.refresh()
      self.next()
      if self.preferences.bool(forKey: "manualOptInForDailyUpdates"),
        Date().timeIntervalSince1970 - self.preferences.double(forKey: "lastUpdateCheck") > 86400
      {
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { self.checkApp() }
      }
    }
  }
  func cleanup() {
    guard !otherWindows, !busy, current == nil else { return }
    busy = true
    run(["cleanup"]) { ok, _ in
      self.busy = false
      if !ok { self.note = "旧文件暂时保留，可稍后重试清理。" }
      self.refresh()
      self.next()
    }
  }
  var otherWindows: Bool {
    NSRunningApplication.runningApplications(withBundleIdentifier: "local.cartethyia.petplus")
      .contains {
        $0.processIdentifier != ProcessInfo.processInfo.processIdentifier && !$0.isTerminated
      }
  }
  func reload(_ active: Bool) {
    host.s.libraryRevision += 1
    host.libraryControls.revision += 1
    if active {
      host.resetCharacterSurface()
      host.currentPack = ""
      host.apply()
    }
  }
  func refresh() {
    snapshotID += 1
    let id = snapshotID
    run(["inventory"]) { ok, text in
      guard id == self.snapshotID else { return }
      if ok, let data = self.decode(Inventory.self, text) {
        self.inventory = data
        let cfg = self.host.s.config
        if cfg.wantsHD && !hdAvailable(petDirectory(cfg.pack)) {
          self.note = "已保留 2K 偏好，当前使用标准画质。可在角色库添加原片或从旧应用中提取。"
        } else if self.note.hasPrefix("已保留 2K") {
          self.note = ""
        }
      } else {
        self.note = ok ? "读取资源列表失败，请重试。" : text
      }
    }
  }
  func checkApp() {
    guard !busy, current == nil else { return }
    busy = true
    message = "正在检查 Mac 正式版…"
    run(["check-app"]) { ok, text in
      self.busy = false
      if ok, let data = self.decode(UpdateInfo.self, text) {
        self.preferences.set(Date().timeIntervalSince1970, forKey: "lastUpdateCheck")
        self.update = data
        self.message = data.newer ? "有可用更新 · \(data.version)" : "已是最新 Mac 正式版。"
      } else {
        self.message = text
      }
      self.next()
    }
  }
  func checkRoles() {
    guard !busy, current == nil else { return }
    busy = true
    message = "正在检查已安装的角色…"
    run(["refresh"]) { ok, text in
      self.busy = false
      if ok, let inv = self.decode(Inventory.self, text) {
        self.inventory = inv
        let n = inv.roles.filter { $0.upgrade }.count
        self.message = n == 0 ? "已安装角色均为最新版本。" : "有 \(n) 位伙伴可以更新。"
      } else {
        self.message = text
      }
      self.next()
    }
  }
  func enqueue(_ role: String, _ kind: String, repair: Bool = false) {
    let job = PackJob(role: role, kind: kind, repair: repair)
    guard current?.id != job.id, !queue.contains(where: { $0.id == job.id }) else { return }
    queue.append(job)
    next()
  }
  func next() {
    guard !busy, current == nil, !queue.isEmpty else { return }
    let job = queue.removeFirst()
    current = job
    message = ""
    progress = "准备下载…"
    retry = nil
    let args =
      job.role == "app"
      ? ["get-app"] : ["download", job.role, job.kind, job.repair ? "repair" : "normal"]
    host.runResource("maintenance.py", args, progress: { self.progress = $0 }) { ok, text in
      self.current = nil
      self.progress = ""
      if ok {
        if job.role == "app", let path = self.decode([String: String].self, text)?["file"] {
          self.downloadPath = URL(fileURLWithPath: path)
          self.message = "已核对签名与版本。退出桌宠后，请用 DMG 中的应用替换原位置的副本。"
        } else {
          self.installed(job.role, job.kind)
          self.message = job.label + "已就绪。"
        }
      } else {
        self.message = text
        if !text.contains("已取消") { self.retry = job }
      }
      self.refresh()
      self.next()
    }
  }
  func installed(_ role: String, _ kind: String) {
    let state = host.s
    if kind == "hd" {
      var selected = state.config.fullResolutionByRole ?? [:]
      selected[role] = true
      state.config.fullResolutionByRole = selected
    }
    if role == state.config.pendingPackRestore {
      host.chooseCharacter(role)
    }
    reload(role == state.config.pack && kind == "standard")
    if kind == "standard" { cleanup() }
    if readyWeb == role && role == state.config.pack && kind == "web" {
      readyWeb = nil
      host.send(["op": "web-open"])
    }
  }
  func control(_ job: PackJob, _ command: String) {
    if command == "cancel", job.kind == "web", readyWeb == job.role { readyWeb = nil }
    if current?.id != job.id {
      queue.removeAll { $0.id == job.id }
      if command == "cancel" { retry = nil }
    }
    run([command, job.role, job.kind]) { ok, text in
      if !ok { self.message = text }
      self.refresh()
    }
  }
  func manage(_ args: [String], _ success: String, _ completion: ((String) -> Void)? = nil) {
    guard !busy, current == nil else {
      message = "请等待当前操作结束。"
      return
    }
    busy = true
    message = "正在处理…"
    run(args) { ok, text in
      self.busy = false
      self.message = ok ? success : text
      if ok { completion?(text) }
      self.refresh()
      self.next()
    }
  }
  func importPack() {
    let p = NSOpenPanel()
    p.allowsMultipleSelection = false
    p.message = "选择标准角色包 .petpack 或附加资源 .petpart"
    guard p.runModal() == .OK, let path = p.url else { return }
    manage(["import", path.path], "已校验并导入。") { text in
      if let d = self.decode([String: String].self, text), let role = d["id"] {
        self.host.libraryControls.selected = role
        self.host.libraryControls.action = ""
        self.installed(role, d["part"] ?? "standard")
      }
    }
  }
  func recover(_ role: String, _ kind: String) {
    let p = NSOpenPanel()
    p.canChooseDirectories = true
    p.canChooseFiles = true
    p.message = "选择旧版角色文件夹或已挂载的 0.4.2 DMG 中的应用。仅复用校验匹配的资源。"
    guard p.runModal() == .OK, let file = p.url else { return }
    manage(["reuse", role, kind, file.path], "已从旧版本复用资源。") { _ in self.installed(role, kind) }
  }
  func remove(_ role: String, _ kind: String) {
    guard !otherWindows else {
      message = "请先退出其他伙伴窗口，以免移除正在播放的资源。"
      return
    }
    let bytes =
      record(role)?.parts.reduce(Int64(0)) {
        $0 + ((kind == "standard" || $1.key == kind) ? $1.value.installed : 0)
      } ?? 0
    let alert = NSAlert()
    alert.messageText = "移除" + PackJob(role: role, kind: kind).label + "？"
    alert.informativeText =
      "约 \(readableSize(bytes))。个人资料和对话仍会保留。" + (kind == "standard" ? "同时移除此角色的附加资源。" : "")
    alert.addButton(withTitle: "移除")
    alert.addButton(withTitle: "取消")
    guard alert.runModal() == .alertFirstButtonReturn else { return }
    if role == host.s.config.pack && kind == "standard" { host.chooseCharacter("cartethyia") }
    manage(["remove", role, kind], "资源已移除，角色资料已保留。") { _ in
      if kind == "hd" {
        var choices = self.host.s.config.fullResolutionByRole ?? [:]
        choices[role] = false
        self.host.s.config.fullResolutionByRole = choices
      }
      self.reload(false)
    }
  }
  func stage() {
    let role = host.s.config.pack
    let root = petDirectory(role)
    if record(role) == nil
      && (CharacterInfo.catalog.contains(where: { $0.id == role }) || role == "cartethyia")
    {
      run(["inventory"]) { ok, text in
        guard ok, let data = self.decode(Inventory.self, text),
          data.roles.contains(where: { $0.id == role })
        else {
          self.message = "无法读取网页资源清单。"
          self.host.showService(.storage)
          return
        }
        self.inventory = data
        if role == self.host.s.config.pack { self.stage() }
      }
      return
    }
    if let part = record(role)?.parts["web"], part.installed == 0, host.sprite.film != nil,
      !FileManager.default.fileExists(atPath: root.appendingPathComponent("films/idle.mp4").path)
    {
      let alert = NSAlert()
      alert.messageText = "添加网页舞台资源？"
      alert.informativeText =
        "仅为" + host.s.character.name + "下载 " + readableSize(part.bytes) + "。桌面可继续使用。"
      alert.addButton(withTitle: "下载并打开")
      alert.addButton(withTitle: "取消")
      if alert.runModal() == .alertFirstButtonReturn {
        readyWeb = role
        enqueue(role, "web")
        host.showService(.storage)
      } else if CommandLine.arguments.contains("--browser-only") {
        host.showService(.storage)
      }
    } else {
      host.send(["op": "web-open"])
    }
  }
}
extension Host {
  func showService(_ section: ServiceSection) {
    manager.section = section
    if serviceWindow == nil {
      serviceWindow = window("Codex Pet Plus · 管理", ServicePanel(state: s, manager: manager))
    }
    manager.refresh()
    present(serviceWindow)
  }
}
