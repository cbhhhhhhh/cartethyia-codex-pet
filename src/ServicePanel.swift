import AppKit
import SwiftUI
import UserNotifications

// Use the property wrapper on command-line Swift toolchains without the State macro.
private typealias LocalValue<T> = SwiftUI.State<T>

struct TransferFeedback: View {
  @ObservedObject var manager: LibraryManager
  var body: some View {
    VStack(alignment: .leading, spacing: 4) {
      if let job = manager.current {
        HStack {
          Text(job.label).fontWeight(.medium)
          Spacer()
          Button(manager.host.s.ui("暂停")) { manager.control(job, "pause") }
          Button(manager.host.s.ui("取消")) { manager.control(job, "cancel") }
        }
        if let p = Double(manager.progress.prefix(while: { $0 != "%" })) {
          ProgressView(value: min(100, p), total: 100)
        }
        Text(manager.progress).monospacedDigit()
      } else {
        HStack {
          if manager.busy { ProgressView().controlSize(.small) }
          Text(manager.message).lineLimit(3).textSelection(.enabled)
          if let job = manager.retry {
            Button(manager.host.s.ui("继续")) { manager.enqueue(job.role, job.kind, repair: job.repair) }
            Button(manager.host.s.ui("放弃")) { manager.control(job, "cancel") }
          }
        }
      }
      if !manager.note.isEmpty { Text(manager.note).foregroundStyle(.secondary) }
    }.font(.callout).frame(maxWidth: .infinity, alignment: .leading)
  }
}
struct ServicePanel: View {
  @ObservedObject var state: CompanionState
  @ObservedObject var manager: LibraryManager
  var body: some View {
    VStack(spacing: 12) {
      Picker(state.ui("应用管理"), selection: $manager.section) {
        ForEach(ServiceSection.allCases) { section in Text(state.ui(section.rawValue)).tag(section) }
      }.pickerStyle(.segmented).labelsHidden().frame(maxWidth: 430)
      switch manager.section {
      case .storage: StorageSection(state: state, manager: manager)
      case .backup: BackupSection(state: state, manager: manager)
      case .health: HealthSection(state: state, manager: manager)
      }
      TransferFeedback(manager: manager)
    }.padding(16).frame(minWidth: 610, idealWidth: 660, minHeight: 610, idealHeight: 660)
  }
}

private struct StorageSection: View {
  @ObservedObject var state: CompanionState
  @ObservedObject var manager: LibraryManager
  @AppStorage("manualOptInForDailyUpdates") var daily = false
  var inv: Inventory { manager.inventory }
  func total(_ part: String) -> Int64 {
    inv.roles.reduce(0) { $0 + ($1.parts[part]?.installed ?? 0) }
  }
  var body: some View {
    Form {
      Section(state.ui("应用更新")) {
        HStack {
          Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 44, height: 44)
          VStack(alignment: .leading, spacing: 3) {
            Text("Codex Pet Plus").font(.headline)
            Text(state.ui("Mac 0.7.0 · Apple Silicon · 本地签名")).foregroundStyle(.secondary).font(.caption)
          }
          Spacer()
          Button(state.ui("检查更新")) { manager.checkApp() }.disabled(manager.busy || manager.current != nil)
          Link(
            state.ui("发行说明"),
            destination: URL(string: "https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases")!)
        }
        Toggle(state.ui("启动时检查正式版更新，每天最多一次"), isOn: $daily)
        if let update = manager.update {
          Text(update.notes).font(.callout)
          if update.newer {
            Button("下载并校验 \(update.version) · " + readableSize(update.bytes)) {
              manager.enqueue("app", "dmg")
            }
          }
        }
        if let path = manager.downloadPath {
          Button(state.ui("打开已验证的 DMG")) { NSWorkspace.shared.open(path) }
        }
      }
      Section(state.ui("已安装的伙伴")) {
        ForEach(inv.roles.filter { !$0.current.isEmpty }) { item in
          HStack {
            Text(item.name).frame(width: 86, alignment: .leading)
            Text(item.current).foregroundStyle(.secondary)
            Spacer()
            if item.upgrade {
              Button(state.ui("更新至 ") + item.available) { manager.enqueue(item.id, "standard") }
            }
            Text(readableSize(item.parts.values.reduce(0) { $0 + $1.installed })).monospacedDigit()
            Button(state.ui("管理")) {
              manager.host.libraryControls.selected = item.id
              manager.host.libraryControls.action = ""
              manager.host.openLibrary()
            }
          }
        }
        Button(state.ui("检查已安装角色的更新")) { manager.checkRoles() }.disabled(
          manager.current != nil || manager.busy)
      }
      if !manager.queue.isEmpty || pending.count > 0 {
        Section(state.ui("下载队列")) {
          ForEach(manager.queue) { job in
            HStack {
              Text(job.label)
              Spacer()
              Button(state.ui("移出队列")) { manager.queue.removeAll { $0.id == job.id } }
            }
          }
          ForEach(pending) { job in
            HStack {
              Text(job.label + state.ui(" · 未完成"))
              Spacer()
              Button(state.ui("继续")) { manager.enqueue(job.role, job.kind) }
              Button(state.ui("取消")) { manager.control(job, "cancel") }
            }
          }
        }
      }
      Section(state.ui("存储空间")) {
        LabeledContent(
          state.ui("应用与运行资源（不含内置角色）"), value: readableSize(max(0, inv.app - inv.builtin + inv.runtime)))
        LabeledContent(state.ui("内置卡提（只读）"), value: readableSize(inv.builtin))
        LabeledContent(state.ui("外置标准资源"), value: readableSize(max(0, total("standard") - inv.builtin)))
        LabeledContent(state.ui("高清原片"), value: readableSize(total("hd")))
        LabeledContent(state.ui("网页舞台"), value: readableSize(total("web")))
        LabeledContent(state.ui("个人档案"), value: readableSize(inv.personal))
        HStack {
          Text(state.ui("下载缓存")).frame(maxWidth: .infinity, alignment: .leading)
          Text(readableSize(inv.cache))
          Button(state.ui("清理…")) { clear() }.disabled(
            inv.cache == 0 || manager.current != nil || manager.busy)
        }
        Text(state.ui("可用空间 ") + readableSize(inv.free) + state.ui("。移除角色会保留个人资料。废纸篓内的文件仍占用磁盘。")).font(.caption)
          .foregroundStyle(.secondary)
      }
    }.formStyle(.grouped)
  }
  var pending: [PackJob] {
    inv.roles.flatMap { role in
      ["standard", "hd", "web"].compactMap { k -> PackJob? in
        let job = PackJob(role: role.id, kind: k)
        return (role.parts[k]?.partial ?? 0) > 0 && job.id != manager.current?.id
          && !manager.queue.contains(job) ? job : nil
      }
    }
  }
  func clear() {
    let alert = NSAlert()
    alert.messageText = state.ui("清理 ") + readableSize(inv.cache) + state.ui(" 下载缓存？")
    alert.informativeText = state.ui("将移除未完成的分片和已下载的应用安装包，保留已安装角色、聊天和设置。")
    alert.addButton(withTitle: state.ui("清理"))
    alert.addButton(withTitle: state.ui("取消"))
    if alert.runModal() == .alertFirstButtonReturn {
      manager.manage(["clean"], state.ui("已清理下载缓存。")) { _ in
        manager.downloadPath = nil
        manager.retry = nil
      }
    }
  }
}

private struct BackupBook: Decodable {
  let profile: String, roles, sections: [String], tasks, messages: Int
  let versions: [String: String]
}
private struct BackupSection: View {
  @ObservedObject var state: CompanionState
  @ObservedObject var manager: LibraryManager
  @LocalValue private var profile = "main"
  @LocalValue private var role = "*"
  @LocalValue private var destination = "restored"
  @LocalValue private var selected = Set([
    "settings", "persona", "model", "memory", "history", "images", "tasks",
  ])
  @LocalValue private var incoming: URL?
  @LocalValue private var book: BackupBook?
  @LocalValue private var addTasks = false
  @LocalValue private var restored = ""
  let keys = ["settings", "persona", "model", "memory", "history", "images", "tasks"]
  let captions = ["通用偏好", "人设与动作", "模型偏好", "记忆、日记及共享偏好", "完整聊天", "图片附件", "全局待办"]
  var body: some View {
    Form {
      Section(state.ui("导出本地备份")) {
        Picker(state.ui("来源档案"), selection: $profile) {
          ForEach(manager.profileChoices.keys.sorted(), id: \.self) { Text($0).tag($0) }
        }.onChange(of: profile) { _, _ in role = "*" }
        Picker(state.ui("角色范围"), selection: $role) {
          Text(state.ui("全部角色")).tag("*")
          ForEach(manager.profileChoices[profile] ?? [], id: \.self) { id in
            Text(
              CharacterInfo.catalog.first(where: { $0.id == id })?.name
                ?? CharacterInfo.read(id).name
            ).tag(id)
          }
        }
        LazyVGrid(
          columns: [GridItem(.flexible()), GridItem(.flexible()), GridItem(.flexible())],
          alignment: .leading, spacing: 9
        ) {
          ForEach(keys.indices, id: \.self) { i in
            Toggle(
              state.ui(captions[i]),
              isOn: Binding(
                get: { selected.contains(keys[i]) },
                set: { yes in
                  if yes { selected.insert(keys[i]) } else { selected.remove(keys[i]) }
                })
            ).toggleStyle(.checkbox)
          }
        }
        Text(state.ui("备份未加密，请检查对话、人设、待办和图片中的私人信息。不导出凭据设置、Codex 会话或角色动画。")).foregroundStyle(.secondary).font(
          .callout)
        Button(state.ui("导出 .petbackup…")) { save() }.disabled(
          selected.isEmpty || selected == ["images"] || manager.busy || manager.current != nil)
      }
      Section(state.ui("恢复到新档案")) {
        Button(state.ui("选择备份并检查…")) { readBackup() }
        if let book, let url = incoming {
          Text(
            "\(book.profile) · \(book.roles.joined(separator:"、"))\n\(book.messages) 轮聊天，\(book.tasks) 项待办"
          )
          if !book.versions.isEmpty {
            Text(
              book.versions.keys.sorted().map { $0 + " " + (book.versions[$0] ?? "") }.joined(
                separator: " · ")
            ).font(.caption)
          }
          Text(
            book.sections.compactMap { v in keys.firstIndex(of: v).map { state.ui(captions[$0]) } }.joined(
              separator: "、")
          ).font(.caption)
          TextField(state.ui("新档案名称"), text: $destination)
          if book.tasks > 0 { Toggle(state.ui("将待办合入本机，跳过重复项"), isOn: $addTasks) }
          let conflict = manager.profileChoices.keys.contains(destination)
          if conflict { Text(state.ui("此名称已使用，请选择其他名称。")).foregroundStyle(.orange) }
          Button(state.ui("恢复到新档案")) {
            manager.manage(
              ["restore", url.path, destination, addTasks ? "tasks" : "none"], state.ui("已恢复。聊天通道需在本机重新确认。")
            ) { text in
              if let d = try? JSONSerialization.jsonObject(with: Data(text.utf8)) as? [String: Any]
              {
                restored = d["restored"] as? String ?? ""
              }
              loadProfiles()
            }
          }.disabled(
            conflict
              || destination.range(of: "^[A-Za-z0-9_-]{1,48}$", options: .regularExpression) == nil)
        }
        if !restored.isEmpty {
          Button(state.ui("打开已恢复的伙伴 · ") + restored) {
            let p = Process()
            p.executableURL = Bundle.main.executableURL
            p.arguments = ["--profile", restored]
            do { try p.run() } catch { manager.message = error.localizedDescription }
          }
        }
        Text(state.ui("新档案使用英文、数字、短横线或下划线。角色缺失时先用卡提，原有资料独立保存。新电脑需要重新选择模型凭据。")).font(.caption).foregroundStyle(
          .secondary)
      }
    }.formStyle(.grouped).disabled(manager.busy || manager.current != nil).onAppear {
      profile = state.profile
      loadProfiles()
    }
  }
  func loadProfiles() {
    manager.run(["profiles"]) { ok, text in
      if ok, let result = manager.decode([String: [String]].self, text) {
        manager.profileChoices = result
        if result[profile] == nil { profile = result.keys.sorted().first ?? "main" }
      }
    }
  }
  func save() {
    let panel = NSSavePanel()
    panel.nameFieldStringValue = "CodexPetPlus-" + profile + ".petbackup"
    guard panel.runModal() == .OK, let url = panel.url else { return }
    manager.manage(
      ["export", profile, role, selected.sorted().joined(separator: ","), url.path], state.ui("备份已完成并通过校验。"))
  }
  func readBackup() {
    let panel = NSOpenPanel()
    guard panel.runModal() == .OK, let url = panel.url else { return }
    book = nil
    incoming = nil
    addTasks = false
    manager.manage(["inspect", url.path], state.ui("校验通过，请核对内容。")) { text in
      book = manager.decode(BackupBook.self, text)
      incoming = url
    }
  }
}

private struct HealthSection: View {
  @ObservedObject var state: CompanionState
  @ObservedObject var manager: LibraryManager
  @LocalValue private var checking = false
  var body: some View {
    Form {
      Section(state.ui("本机检查")) {
        if checking { ProgressView(state.ui("正在校验角色、插件和服务…")) }
        ForEach(manager.reports.keys.sorted(), id: \.self) { key in
          LabeledContent(key, value: manager.reports[key] ?? state.ui("尚未验证"))
        }
        HStack {
          Button(state.ui("重新检测")) { scan() }.disabled(checking)
          Button(state.ui("保存脱敏报告…")) { export() }.disabled(manager.reports.isEmpty || checking)
        }
        Text(state.ui("仅保存上方状态与应用版本，不包含任务、项目路径、对话或密钥。近期没有任务时，审批事件可能尚未验证。")).font(.caption).foregroundStyle(
          .secondary)
      }
      Section(state.ui("处理建议")) {
        Button(state.ui("演示本地互动")) { manager.host.act("waving") }
        Button(state.ui("重启事件服务")) {
          let host = manager.host
          if host.process?.isRunning == true {
            host.process?.terminate()
          } else if host.process == nil {
            host.startBroker()
          }
          manager.message = state.ui("正在恢复事件连接，请稍后重新检测。")
        }
        Button(state.ui("重新连接 Codex…")) { manager.host.showWizard() }
        Button(state.ui("检查系统通知权限")) { manager.host.requestNotifications() }
        Button(state.ui("管理角色资源…")) {
          manager.host.libraryControls.selected = state.config.pack
          manager.host.openLibrary()
        }
        Button(state.ui("打开模型设置…")) {
          state.settingsTab = "模型"
          manager.host.settings()
        }
        Text(state.ui("重新连接将打开配置向导。请在 Codex 的 Hooks 设置中审阅命令。模型连接测试由你手动触发，可能产生用量。")).font(.caption)
          .foregroundStyle(.secondary)
      }
    }.formStyle(.grouped).onAppear { scan() }
  }
  func scan() {
    checking = true
    manager.run(["diagnose", state.config.pack]) { ok, text in
      checking = false
      if !ok {
        manager.message = text
        return
      }
      var data = manager.decode([String: [String: String]].self, text)?["rows"] ?? [:]
      data[state.ui("桌宠后台")] =
        manager.host.process?.isRunning == true
          && manager.host.uptime - manager.host.lastHeartbeat < 10 ? state.ui("正常") : state.ui("请检查")
      data[state.ui("聊天模型")] = state.config.chat ? state.ui("已配置 · 未联网测试") : state.ui("未启用")
      manager.reports = data
      UNUserNotificationCenter.current().getNotificationSettings { permissions in
        let result =
          permissions.authorizationStatus == .authorized
          ? state.ui("已授权") : (permissions.authorizationStatus == .denied ? state.ui("未授权") : state.ui("尚未验证"))
        DispatchQueue.main.async { manager.reports[state.ui("系统通知")] = result }
      }
    }
  }
  func export() {
    let p = NSSavePanel()
    p.nameFieldStringValue = "CodexPetPlus-Diagnostics.json"
    guard p.runModal() == .OK, let url = p.url else { return }
    do {
      var data = manager.reports
      data["app"] = "0.7.0"
      try JSONSerialization.data(withJSONObject: data, options: [.prettyPrinted, .sortedKeys])
        .write(to: url, options: .atomic)
      manager.message = state.ui("报告已保存到本机。")
    } catch { manager.message = error.localizedDescription }
  }
}
