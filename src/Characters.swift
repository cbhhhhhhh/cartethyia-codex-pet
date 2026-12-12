import AppKit
import SwiftUI

struct CharacterInfo: Decodable, Identifiable {
  let id, name, nameEN, shortName, version, description, persona, cover: String
  var bytes: Int64? = nil
  var clips:Int? = nil
  static let catalogDirectory = Bundle.main.bundleURL.appendingPathComponent(
    "Contents/Resources/character-catalog")
  static let catalog: [Self] = {
    guard let data = try? Data(contentsOf: catalogDirectory.appendingPathComponent("roles.json"))
    else { return [] }
    return (try? JSONDecoder().decode([Self].self, from: data)) ?? []
  }()
  static func read(_ id: String) -> CharacterInfo {
    let root = petDirectory(id)
    if let bytes = try? Data(contentsOf: root.appendingPathComponent("character.json")),
      let info = try? JSONDecoder().decode(Self.self, from: bytes), info.id == id
    {
      return info
    }
    return Self(
      id: id, name: id, nameEN: id, shortName: id, version: "", description: "Codex 自定义宠物",
      persona: "你是\(id)。以第一人称自然地说简短中文。", cover: "")
  }
}

func characterVersion(_ string: String) -> [Int]? {
  guard
    string.range(of: #"^(0|[1-9]\d{0,5})(\.(0|[1-9]\d{0,5})){2}$"#, options: .regularExpression)
      != nil
  else { return nil }
  return string.split(separator: ".").compactMap { Int($0) }
}

struct RolePreferences: Codable {
  var persona: String, rounds: Int, mapping: [String: String]
  var blockedWords: String?, chatImages: Bool?, whisperImages: Bool?, chatActions: Bool?,
    chatImageLimit: Int?, randomActions: Bool?
  init(_ config: Config) {
    persona = config.persona
    rounds = config.rounds
    mapping = config.mapping
    blockedWords = config.blockedWords
    chatImages = config.chatImages
    whisperImages = config.whisperImages
    chatActions = config.chatActions
    chatImageLimit = config.chatImageLimit
    randomActions = config.randomActions
  }
  func apply(to config: inout Config) {
    config.persona = persona
    config.rounds = rounds
    config.mapping = mapping
    config.blockedWords = blockedWords
    config.chatImages = chatImages
    config.whisperImages = whisperImages
    config.chatActions = chatActions
    config.chatImageLimit = chatImageLimit
    config.randomActions = randomActions
  }
}
extension Config {
  static func load(_ url: URL) -> Config? {
    guard let data = try? Data(contentsOf: url),
      let overrides = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
      let base = try? JSONEncoder().encode(Config()),
      var values = try? JSONSerialization.jsonObject(with: base) as? [String: Any]
    else { return nil }
    if overrides["characterSchema"] == nil {
      let backup = url.deletingLastPathComponent().appendingPathComponent(
        "config.before-0.3.0.json")
      if !FileManager.default.fileExists(atPath: backup.path) {
        try? data.write(to: backup, options: .withoutOverwriting)
      }
    }
    values.merge(overrides) { _, user in user }
    guard let merged = try? JSONSerialization.data(withJSONObject: values),
      var cfg = try? JSONDecoder().decode(Config.self, from: merged)
    else { return nil }
    if overrides["characterSchema"] == nil
      && !["codex", "api", "off"].contains(cfg.chatSource ?? "")
    {
      cfg.pendingProviderChoice = true
    }
    if !["codex", "api"].contains(cfg.chatSource ?? "") {
      cfg.chatSource = "off"
      cfg.chat = false
      if !["codex", "api"].contains(cfg.whisperSource ?? "") {
        if cfg.offlineLines != true {cfg.whispers = false}
        cfg.dreams = false
      }
    }
    if cfg.whisperSource == "local" {
      cfg.whisperSource = "off"
      if cfg.offlineLines != true {cfg.whispers = false}
      cfg.dreams = false
    }
    cfg.characterSchema = 1
    return cfg
  }
  mutating func select(_ id: String) {
    guard pack != id else { return }
    var saved = rolePreferences ?? [:]
    saved[pack] = RolePreferences(self)
    var defaults = Config()
    defaults.persona = CharacterInfo.read(id).persona
    defaults.migrateWords()
    (saved[id] ?? RolePreferences(defaults)).apply(to: &self)
    pack = id
    rolePreferences = saved
    pendingPackRestore = nil
  }

  // Older DMGs shipped Lily. Keep her settings in the same per-character
  // preferences and make the new download an explicit, reversible choice.
  mutating func recoverMissingPack(installed: [String], catalog: [String]) -> Bool {
    if let pending = pendingPackRestore, installed.contains(pending) {
      select(pending)
      pendingPackRestore = nil
      return false
    }
    guard !installed.contains(pack), catalog.contains(pack), installed.contains("cartethyia") else {
      return false
    }
    let previous = pack
    select("cartethyia")
    pendingPackRestore = previous
    return true
  }
}

extension CompanionState {
  var character: CharacterInfo { CharacterInfo.read(config.pack) }
  var roleFolder: URL { folder.appendingPathComponent("characters/" + config.pack) }
}

extension Host {
  func chooseCharacter(_ id: String) {
    guard s.packList.contains(id), s.config.pack != id else { return }
    var cfg = s.config
    cfg.select(id)
    s.config = cfg
  }
  func resetCharacterSurface() {
    roleToken = UUID().uuidString
    if s.talking { send(["op": "cancel"]) }
    s.talking = false
    s.partial = ""
    s.draft = ""
    s.attachment = nil
    s.pairs = []
    s.pictures = []
    historyEdits.selected.removeAll()
    historyEdits.confirmClear = false
    bubbleTimer?.invalidate()
    pendingReview?.invalidate()
    bubble?.orderOut(nil)
    galleryPreview?.orderOut(nil)
    heldSpeech.removeAll()
    pendingNotices.removeAll()
    shownNotice = nil
    card.message = ""
    card.picture = ""
    card.art = nil
    speech.stopSpeaking(at: .immediate)
    recentPerformances = []
    nextRandomShow = 0
    lastEveryday = ""
    stopFlight()
    lastChatGesture = ""
    lastRandomClip = ""
    terminalUntil = 0
    overrideUntil = 0
    nextPose = 0
    lastWorkKey = ""
    workCaption = ""
    presentedWork = "idle"
    showingWork = false
  }
  @objc func openLibrary() {
    mainPage(.library)
  }
  func runResource(
    _ name: String, _ args: [String], progress: ((String) -> Void)? = nil,
    completion: @escaping (Bool, String) -> Void
  ) {
    let resources = Bundle.main.resourceURL!
    DispatchQueue.global(qos: .userInitiated).async {
      let p = Process()
      let pipe = Pipe()
      p.executableURL = resources.appendingPathComponent(
        name.hasSuffix(".py") ? "pet-python" : name)
      p.arguments =
        (name.hasSuffix(".py") ? ["-B", resources.appendingPathComponent(name).path] : []) + args
      p.standardOutput = pipe
      p.standardError = pipe
      do {
        if progress != nil {
          p.environment = ProcessInfo.processInfo.environment.merging(["PET_PLUS_PROGRESS": "1"]) {
            _, new in new
          }
        }
        try p.run()
        var bytes = Data()
        while true {
          let chunk = pipe.fileHandleForReading.availableData
          if chunk.isEmpty { break }
          bytes.append(chunk)
          while progress != nil, bytes.starts(with: Data("PROGRESS ".utf8)),
            let end = bytes.firstIndex(of: 10)
          {
            let message = String(decoding: bytes[..<end].dropFirst(9), as: UTF8.self)
            bytes.removeSubrange(...end)
            DispatchQueue.main.async { progress?(message) }
          }
        }
        p.waitUntilExit()
        let msg = String(decoding: bytes, as: UTF8.self).trimmingCharacters(
          in: .whitespacesAndNewlines)
        DispatchQueue.main.async { completion(p.terminationStatus == 0, msg) }
      } catch { DispatchQueue.main.async { completion(false, error.localizedDescription) } }
    }
  }
}

// Previews use a separate Sprite and Core Animation layer. No working pet events or positioning are touched.
struct ActionPreview: NSViewRepresentable {
  var role: String, clip: String, revision: Int
  final class Coordinator { var key = "" }
  func makeCoordinator() -> Coordinator { Coordinator() }
  func makeNSView(context: Context) -> Sprite {
    Sprite(frame: .init(x: 0, y: 0, width: 168, height: 182))
  }
  func updateNSView(_ view: Sprite, context: Context) {
    let key = petDirectory(role).path + "#" + String(revision)
    if context.coordinator.key != key {
      context.coordinator.key = key
      _ = view.load(role)
    }
    if !clip.isEmpty && view.activeClip?.key != clip { _ = view.playClip(clip, loop: true) }
    view.refreshClipLayer(visible: true)
  }
  static func dismantleNSView(_ view: Sprite, coordinator: Coordinator) {
    view.refreshClipLayer(visible: false)
  }
}
final class LibraryControls: ObservableObject {
  @Published var selected = ""
  @Published var action = ""
  @Published var feedback = ""
  @Published var available = ""
  @Published var busy = false
  @Published var revision = 0
}

struct CharacterLibrary: View {
  @ObservedObject var state: CompanionState
  let host: Host
  @ObservedObject var controls: LibraryControls
  var chosen: String { controls.selected.isEmpty ? state.config.pack : controls.selected }
  var body: some View {
    LibraryBody(state: state, controls: controls, manager: host.manager, chosen: chosen)
      .onAppear { host.manager.refresh() }
  }
}
private struct LibraryBody: View {
  @ObservedObject var state: CompanionState
  @ObservedObject var controls: LibraryControls
  @ObservedObject var manager: LibraryManager
  let chosen: String
  var host: Host { manager.host }
  var body: some View {
    let local = state.packList
    let remote = CharacterInfo.catalog.filter { !local.contains($0.id) }
    let installed = local.contains(chosen)
    let info = remote.first(where: { $0.id == chosen }) ?? CharacterInfo.read(chosen)
    let root = installed ? petDirectory(chosen) : CharacterInfo.catalogDirectory
    return HStack(spacing: 0) {
      VStack(alignment: .leading, spacing: 11) {
        HStack {
          Text(state.ui("角色库")).font(.title2.bold())
          Spacer()
          Button {
            manager.checkRoles()
          } label: {
            Image(systemName: "arrow.clockwise")
          }.buttonStyle(.borderless).help(state.ui("检查已安装角色的更新")).accessibilityLabel(state.ui("检查角色更新"))
        }
        ScrollView {
          VStack(alignment: .leading, spacing: 5) {
            Text(state.l("已安装 · ","Installed · ")+String(local.count)).font(.caption).foregroundStyle(.secondary)
            ForEach(local, id: \.self) { id in card(CharacterInfo.read(id), petDirectory(id), true)
            }
            if !remote.isEmpty {
              Text(state.l("可下载 · ","Available · ")+String(remote.count)).font(.caption).foregroundStyle(.secondary).padding(
                .top, 9)
              ForEach(remote) { m in card(m, CharacterInfo.catalogDirectory, false) }
            }
          }
        }
        Button(state.ui("导入本地角色包…")) { manager.importPack() }.disabled(manager.busy || manager.current != nil)
        Button(state.ui("存储与更新…")) { host.showService(.storage) }
      }.frame(width: 174).padding(16).background(.thinMaterial)
      Divider()
      VStack(alignment: .leading, spacing: 10) {
        HStack(alignment: .firstTextBaseline) {
          Text(info.name).font(.title.bold())
          Text(info.nameEN).foregroundStyle(.secondary)
          Spacer()
          Text(info.version.isEmpty ? state.ui("本地角色") : "v" + info.version).monospacedDigit().font(.callout)
        }
        Text(state.descriptionOf(info)).font(.callout).lineLimit(3).fixedSize(
          horizontal: false, vertical: true)
        if installed { preview(root, info) } else { discovery(root, info) }
        Spacer(minLength: 0)
        TransferFeedback(manager: manager)
      }.padding(20).frame(maxWidth: .infinity, alignment: .leading)
    }.frame(minWidth: 740, idealWidth: 770, minHeight: 622, idealHeight: 646)
  }

  func card(_ info: CharacterInfo, _ root: URL, _ installed: Bool) -> some View {
    Button {
      controls.selected = info.id
      controls.action = ""
      controls.feedback = ""
      controls.available = ""
    } label: {
      HStack(spacing: 9) {
        if let file = localArt(root, info.cover), let image = NSImage(contentsOf: file) {
          Image(nsImage: image).resizable().scaledToFit().frame(width: 39, height: 46)
        }
        VStack(alignment: .leading, spacing: 4) {
          Text(state.useEnglish ? info.nameEN:info.name).fontWeight(chosen == info.id ? .semibold : .regular)
          let rec = manager.record(info.id)
          let part = rec?.parts["standard"]
          Text(
            installed
              ? (rec?.upgrade == true
                ? state.ui("有新版本") : (info.version.isEmpty ? state.ui("自定义") : "v" + info.version))
              : ((part?.partial ?? 0) > 0 ? state.ui("已暂停") : readableSize(part?.bytes ?? info.bytes ?? 0))
          )
          .font(.caption).foregroundStyle(.secondary)
        }
        Spacer()
        if state.config.pack == info.id {
          Image(systemName: "checkmark.circle.fill").foregroundStyle(state.accent)
            .accessibilityLabel(state.ui("使用中"))
        } else if !installed {
          Image(systemName: "arrow.down.circle").foregroundStyle(.secondary).accessibilityLabel(
            state.ui("可下载"))
        }
      }.padding(7).contentShape(Rectangle()).background(
        chosen == info.id ? state.accent.opacity(0.14) : Color.clear,
        in: RoundedRectangle(cornerRadius: 10))
    }.buttonStyle(.plain)
  }
  func stageBox<V: View>(@ViewBuilder content: () -> V) -> some View {
    ZStack {
      RoundedRectangle(cornerRadius: 16).fill(
        LinearGradient(
          colors: [state.accent.opacity(0.13), state.paper.opacity(0.24)], startPoint: .topLeading,
          endPoint: .bottomTrailing))
      content()
    }.frame(height: 210)
  }
  @ViewBuilder func preview(_ root: URL, _ info: CharacterInfo) -> some View {
    let entries =
      (try? Data(contentsOf: root.appendingPathComponent("repertoire.json"))).flatMap {
        try? JSONSerialization.jsonObject(with: $0) as? [[String: Any]]
      } ?? []
    let titles = entries.compactMap { $0["title"] as? String }
    let title = titles.contains(controls.action) ? controls.action : titles.first ?? ""
    let master = entries.first(where: { $0["title"] as? String == title })?["master"] as? String
    let rec = manager.record(chosen)
    stageBox {
      ActionPreview(role: chosen, clip: title, revision: controls.revision).frame(
        width: 202, height: 200)
    }
    HStack {
      Picker(state.ui("动作预览"), selection: Binding(get: { title }, set: { controls.action = $0 })) {
        ForEach(titles, id: \.self) { Text($0).tag($0) }
      }.disabled(titles.isEmpty)
      if let master, let file = hdFile(root, master), file.pathExtension == "mov" {
        Button(state.ui("查看 2K 原片")) { host.filmPreview.open(file, title: title) }
      }
    }
    if let rec, !rec.current.isEmpty {
      VStack(spacing: 8) {
        HStack {
          Text(chosen == "cartethyia" ? state.ui("标准画质 · 随应用安装") : state.ui("标准画质"))
          Spacer()
          Text(readableSize(rec.parts["standard"]?.installed ?? 0)).foregroundStyle(.secondary)
          if rec.upgrade { Button(state.ui("更新至 ") + rec.available) { manager.enqueue(chosen, "standard") } }
        }
        Divider()
        extra("hd", state.ui("2K 高清"), rec)
        extra("web", state.ui("网页舞台"), rec)
      }.font(.callout).padding(12).background(
        .quaternary.opacity(0.45), in: RoundedRectangle(cornerRadius: 12))
    }
    HStack {
      Button(state.config.pack == chosen ? state.ui("正在使用") : state.ui("切换到") + info.shortName) {
        host.chooseCharacter(chosen)
      }
      .buttonStyle(.borderedProminent).disabled(state.config.pack == chosen || manager.busy)
      if rec != nil {
        Button(state.ui("检查更新")) { manager.checkRoles() }
        Spacer()
        Menu(state.ui("更多")) {
          if let rec,rec.upgrade,rec.current==(chosen=="cartethyia" ? "2.2.0":"2.1.0") {
            Button(state.ui("从旧应用或目录提取 2K…")) { manager.recover(chosen, "hd") }
            Button(state.ui("从旧应用或目录提取网页资源…")) { manager.recover(chosen, "web") }
          }
          if chosen != "cartethyia" {
            Button(state.ui("重新下载标准资源")) { manager.enqueue(chosen, "standard", repair: true) }
            Button(state.ui("移除此角色…"), role: .destructive) { manager.remove(chosen, "standard") }
          }
        }.fixedSize().disabled(manager.current != nil || manager.busy)
      }
    }
  }
  @ViewBuilder func extra(_ k: String, _ title: String, _ rec: Inventory.Role) -> some View {
    if let part = rec.parts[k] {
      HStack {
        Text(title)
        if k == "hd", part.installed > 0, chosen == state.config.pack {
          Toggle(
            state.ui("桌面使用"), isOn: Binding(get: { state.config.wantsHD }, set: { state.config.wantsHD = $0 })
          ).toggleStyle(.switch).controlSize(.small)
        }
        Spacer()
        Text(readableSize(part.installed > 0 ? part.installed : part.bytes)).foregroundStyle(
          .secondary)
        if part.installed > 0 {
          Button(state.ui("移除…")) { manager.remove(chosen, k) }.disabled(
            manager.current != nil || manager.busy)
        } else {
          Button(part.partial > 0 ? state.ui("继续") : state.ui("下载")) { manager.enqueue(chosen, k) }.disabled(
            rec.upgrade)
        }
      }
    }
  }
  @ViewBuilder func discovery(_ root: URL, _ info: CharacterInfo) -> some View {
    let part = manager.record(chosen)?.parts["standard"]
    let restoring = state.config.pendingPackRestore == chosen
    stageBox {
      if let image = NSImage(contentsOf: root.appendingPathComponent(info.cover)) {
        Image(nsImage: image).resizable().scaledToFit().frame(height: 190)
      }
    }
    HStack {
      Label(state.l("\(info.clips ?? 51) 段动画","\(info.clips ?? 51) films"), systemImage: "film")
      Spacer()
      Text((info.clips ?? 51)>51 ? state.l("20 项点播 · 16 向注视","20 performances · 16 gazes"):state.l("12 项点播 · 16 向注视","12 performances · 16 gazes")).foregroundStyle(.secondary)
      Button(state.ui("观看实录")) {
        host.filmPreview.open(
          root.appendingPathComponent(info.id + ".mp4"), title: info.name, sample: true)
      }
    }.padding(.vertical, 6)
    Divider()
    Text(restoring ? state.ui("之前的人设和聊天已保留，下载或导入后将恢复这位伙伴。") : state.ui("标准版包含全部动作与插画。2K 原片与网页舞台可稍后添加。")).font(.callout)
    Text(state.ui("下载量 ") + readableSize(part?.bytes ?? info.bytes ?? 0)).foregroundStyle(.secondary)
    HStack {
      Button((part?.partial ?? 0) > 0 ? state.ui("继续下载") : (restoring ? state.ui("下载并切回") + info.shortName : state.ui("下载角色包"))) {
        manager.enqueue(chosen, "standard")
      }.buttonStyle(.borderedProminent)
      if restoring { Button(state.ui("继续使用卡提")) { state.config.pendingPackRestore = nil } }
    }
  }
}
