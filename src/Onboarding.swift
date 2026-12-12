import AppKit
import SwiftUI

extension Host {
  var setupComplete: Bool {
    FileManager.default.fileExists(
      atPath: support.appendingPathComponent("onboarding-v3.json").path)
  }
  @objc func showWizard() {
    if wizardWindow == nil {
      wizardWindow = window(
        "欢迎使用 Codex Pet Plus", Onboarding(host: self, state: s, form: WizardControls(s.config)))
    }
    present(wizardWindow)
  }
}
final class WizardControls: ObservableObject {
  @Published var step = 1
  @Published var role: String
  @Published var placement: String
  @Published var source: String
  @Published var busy = false
  @Published var feedback = ""
  init(_ cfg: Config) {
    role = cfg.pack
    placement = cfg.placement ?? "desktop"
    source = cfg.chatSource ?? "off"
  }
}
struct Onboarding: View {
  let host: Host
  @ObservedObject var state: CompanionState
  @ObservedObject var form: WizardControls
  var body: some View {
    VStack(alignment: .leading, spacing: 16) {
      HStack {
        Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 38, height: 38)
        Text("Codex Pet Plus").font(.headline)
        Spacer()
        Button {
          state.config.interfaceLanguage = state.useEnglish ? "zh" : "en"
        } label: {
          Label(state.useEnglish ? "简体中文" : "English", systemImage: "globe")
        }.buttonStyle(.borderless)
      }
      if form.step == 1 {
        Text(host.s.ui("让谁来陪你工作？")).font(.title.bold())
        Text(host.s.ui("卡提随应用安装。进入角色库可按需下载其他六位伙伴。")).font(.callout)
        ScrollView(.horizontal, showsIndicators: false) {
          HStack(spacing: 12) {
            ForEach(host.s.packList, id: \.self) { id in
              let info = CharacterInfo.read(id)
              Button {
                form.role = id
              } label: {
                HStack {
                  if let img = NSImage(
                    contentsOf: petDirectory(id).appendingPathComponent(info.cover))
                  {
                    Image(nsImage: img).resizable().scaledToFit().frame(width: 46, height: 58)
                  }
                  Text(state.useEnglish ? info.nameEN : info.name)
                  Image(systemName: form.role == id ? "checkmark.circle.fill" : "circle")
                }.frame(maxWidth: .infinity)
              }.accessibilityLabel(host.s.ui("选择") + info.name)
            }
          }
        }.frame(height: 68)
        Picker(host.s.ui("摆放位置"), selection: $form.placement) {
          Text(host.s.ui("桌面")).tag("desktop")
          Text(host.s.ui("Codex 窗口")).tag("codex")
          Text(host.s.ui("两处显示")).tag("both")
          Text(host.s.ui("暂时隐藏")).tag("off")
        }
        HStack {
          Spacer()
          Button(host.s.ui("下一步"), action: next).keyboardShortcut(.defaultAction)
        }
      } else {
        Text(host.s.ui("怎样陪你工作？")).font(.title.bold())
        Text(
          (state.useEnglish
            ? CharacterInfo.read(form.role).nameEN : CharacterInfo.read(form.role).name) + " · "
            + ([
              "desktop": host.s.ui("桌面"), "codex": host.s.ui("Codex 窗口"), "both": host.s.ui("两处显示"),
              "off": host.s.ui("暂时隐藏"),
            ][form.placement] ?? host.s.ui("桌面"))
        ).foregroundStyle(.secondary)
        Picker(host.s.ui("陪伴方式"), selection: $form.source) {
          Text(host.s.ui("仅工作提醒")).tag("off")
          Text(host.s.ui("使用 Codex 账户聊天")).tag("codex")
          Text(host.s.ui("使用兼容 API 聊天")).tag("api")
        }
        Text(
          form.source == "off"
            ? host.s.ui("显示本机任务的进度、审批与结果。需要聊天时，可以在设置中开启。")
            : (form.source == "api"
              ? host.s.ui("下一步可设置 API 地址和模型。对话时会向所选服务发送人设和近期消息。")
              : host.s.ui("对话时通过当前 Codex 账户发送人设和近期消息，使用量计入该账户。"))
        ).font(.callout)
        Divider()
        Text(host.s.ui("点「连接本机 Codex」注册工作事件插件。Codex 若提示审阅 hooks，请在其设置中确认。")).font(.caption)
          .foregroundStyle(.secondary)
        if !form.feedback.isEmpty { Text(form.feedback).font(.callout).textSelection(.enabled) }
        HStack {
          Button(host.s.ui("上一步")) { form.step = 1 }
          Spacer()
          if form.busy { ProgressView().controlSize(.small) }
          Button(host.s.ui("连接本机 Codex"), action: finish).keyboardShortcut(.defaultAction)
        }
      }
    }.padding(24).frame(width: 500).disabled(form.busy)
  }
  func next() {
    form.feedback = ""
    form.step = 2
  }
  func finish() {
    guard form.step == 2 else { return }
    if Bundle.main.bundlePath.hasPrefix("/Volumes/")
      || Bundle.main.bundlePath.contains("/AppTranslocation/")
    {
      form.feedback = host.s.ui("请先将应用拖入「应用程序」文件夹，再从那里打开。")
      return
    }
    form.busy = true
    host.runResource("configure-app.sh", []) { ok, text in
      form.busy = false
      guard ok else {
        form.feedback = text
        return
      }
      var config = host.s.config
      config.select(form.role)
      config.placement = form.placement
      config.chatSource = form.source
      config.chat = form.source != "off"
      if config.chat { config.pendingProviderChoice = false }
      if form.source == "off" {
        config.whispers = false
        config.dreams = false
        config.whisperSource = "inherit"
      }
      host.s.config = config
      if form.source == "off" { host.s.journal.update { $0.mode = "work" } }
      do {
        let marker = try JSONEncoder().encode(["version": "0.3.0"])
        try marker.write(to: support.appendingPathComponent("onboarding-v3.json"), options: .atomic)
      } catch {
        form.feedback = error.localizedDescription
        return
      }
      host.wizardWindow?.close()
      host.wizardWindow = nil
      if form.source == "api" {
        host.s.settingsTab = "模型"
        host.settings()
      }
    }
  }
}

final class CleanupControls: ObservableObject {
  @Published var bytes: Int64 = 0
  @Published var confirm = false
  @Published var result = ""
}
struct LegacyModelCleanup: View {
  @ObservedObject var model: CleanupControls
  static let names = [
    "qwen2.5-1.5b-instruct-q4_k_m.gguf", "Qwen3VL-2B-Instruct-Q4_K_M.gguf",
    "mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf", "llama-b12675",
  ]
  static var files: [URL] {
    let runtime = support.appendingPathComponent("runtime")
    return names.map { runtime.appendingPathComponent($0) }.filter {
      FileManager.default.fileExists(atPath: $0.path)
    }
  }
  func measure() {
    DispatchQueue.global(qos: .utility).async {
      let keys: [URLResourceKey] = [.fileSizeKey, .isDirectoryKey, .isSymbolicLinkKey]
      var total: Int64 = 0
      for file in Self.files {
        let attr = try? file.resourceValues(forKeys: Set(keys))
        guard attr?.isSymbolicLink != true else { continue }
        if attr?.isDirectory == true,
          let it = FileManager.default.enumerator(at: file, includingPropertiesForKeys: keys)
        {
          for case let entry as URL in it {
            total += Int64((try? entry.resourceValues(forKeys: Set(keys)).fileSize) ?? 0)
          }
        } else {
          total += Int64(attr?.fileSize ?? 0)
        }
      }
      let measured = total
      DispatchQueue.main.async { model.bytes = measured }
    }
  }
  var body: some View {
    VStack(alignment: .leading) {
      if model.bytes > 0 {
        Button(
          "将旧版本地模型移到废纸篓（" + ByteCountFormatter.string(fromByteCount: model.bytes, countStyle: .file)
            + "）"
        ) { model.confirm = true }
      }
      if !model.result.isEmpty { Text(model.result).font(.caption) }
    }.onAppear { measure() }.alert("清理旧版下载的模型？", isPresented: $model.confirm) {
      Button("取消", role: .cancel) {}
      Button("移到废纸篓", role: .destructive) {
        do {
          for url in Self.files {
            try FileManager.default.trashItem(at: url, resultingItemURL: nil)
          }
          model.result = "旧模型已移入废纸篓。"
        } catch { model.result = error.localizedDescription }
        measure()
      }
    } message: {
      Text("可从访达废纸篓恢复。角色包、聊天记录和事件运行时分别保存。")
    }
  }
}
