import AppKit
import Security
import SwiftUI

struct PetPicture: Codable, Identifiable {
  let id: String, title: String, description: String, file: String
  func thumbnail(size: CGFloat) -> NSImage? {
    guard let image = NSImage(contentsOfFile: file) else { return nil }
    let factor = size / max(image.size.width, image.size.height, 1)
    image.size = NSSize(width: image.size.width * factor, height: image.size.height * factor)
    return image
  }
}
struct UsageChoice: Codable { let key: String, label: String }

struct ModelSettings: View {
  @ObservedObject var state: CompanionState
  let host: Host
  func option(_ field: WritableKeyPath<Config, String?>, _ fallback: String = "") -> Binding<String> {
    Binding(get: { state.config[keyPath: field] ?? fallback }, set: { state.config[keyPath: field] = $0 })
  }
  func route(_ title: String, _ field: WritableKeyPath<Config, String?>, whisper: Bool) -> some View {
    Picker(title, selection: Binding(get:{state.config[keyPath:field] ?? (whisper ? "inherit" : "off")},set:{ source in
      var cfg=state.config;cfg[keyPath:field]=source
      if !whisper {cfg.chat=["api","codex"].contains(source);cfg.pendingProviderChoice=false}
      state.config=cfg
    })) {
      if whisper { Text(state.ui("跟随聊天")).tag("inherit") }
      Text(whisper ? state.ui("关闭") : state.ui("仅工作提醒")).tag("off")
      Text(state.ui("兼容 API")).tag("api")
      Text(state.ui("Codex 账户")).tag("codex")
    }
  }
  @ViewBuilder func selectModel(_ source: String, _ field: WritableKeyPath<Config, String?>, _ title: String) -> some View {
    HStack {
      TextField(title, text: option(field))
      Menu(state.ui("选择")) {
        if source == "codex" { Button(state.ui("跟随 Codex 默认模型")) { state.config[keyPath: field] = "" } }
        ForEach(state.modelLists[source] ?? [], id: \.self) { value in
          Button(value) { state.config[keyPath: field] = value }
        }
        Divider()
        Button(state.ui("读取可用模型")) {
          state.modelFeedback = state.ui("正在读取模型列表…")
          host.send(["op":"model-list", "source":source])
        }
      }.fixedSize()
    }
  }
  var body: some View {
    ScrollView {
      Form {
        route(state.ui("对话来源"), \.chatSource, whisper: false)
        route(state.ui("碎碎念与梦话"), \.whisperSource, whisper: true)
        let chat = state.config.chatSource ?? "off"
        let whisper = state.config.whisperSource ?? "inherit"
        if chat == "api" || whisper == "api" {
          Divider()
          TextField(state.ui("API 基址（含 /v1）"), text: option(\.apiURL))
          TextField(state.ui("密钥环境变量名（可选）"), text: option(\.apiKeyEnv))
          HStack {
            SecureField(state.ui("或存入本机钥匙串"), text: $state.keyDraft)
            Button(state.ui("保存密钥"), action: saveKey).disabled(state.keyDraft.isEmpty)
          }
          if !state.keyFeedback.isEmpty { Text(state.keyFeedback).font(.caption) }
          Button(state.ui("测试 API 连接（读取模型列表）")) {
            state.modelFeedback = state.ui("正在连接所填的 API…")
            host.send(["op":"model-list", "source":"api"])
          }
          if chat == "api" { selectModel("api", \.apiModel, state.ui("聊天 API 模型")) }
          if whisper == "api" { selectModel("api", \.whisperApiModel, state.ui("碎碎念 API 模型")) }
        }
        if chat == "codex" || whisper == "codex" {
          Divider()
          if chat == "codex" { selectModel("codex", \.codexModel, state.ui("聊天 Codex 模型（留空使用账户默认）")) }
          if whisper == "codex" { selectModel("codex", \.whisperCodexModel, state.ui("碎碎念 Codex 模型")) }
        }
        LegacyModelCleanup(model:host.cleanupControls)
        if !state.modelFeedback.isEmpty { Text(state.modelFeedback).font(.caption) }
        if ["api","codex"].contains(chat) || ["api","codex"].contains(whisper) {
          Text(state.ui("所选服务会收到该通道的人设、消息和选用的上下文，使用量按服务账户规则计算。"))
            .font(.caption).foregroundStyle(.secondary)
        }
      }.padding(12)
    }
  }
  private func saveKey() {
    guard let url = URLComponents(string: state.config.apiURL ?? ""), let scheme = url.scheme,
      let domain = url.host, ["https","http"].contains(scheme), url.user == nil, url.password == nil,
      scheme == "https" || ["localhost","127.0.0.1","::1"].contains(domain)
    else { state.keyFeedback = state.ui("请先填写有效的 API 基址。"); return }
    let name = domain.contains(":") && !domain.hasPrefix("[") ? "[" + domain + "]" : domain
    let origin = scheme + "://" + name + (url.port.map { ":" + String($0) } ?? "")
    let query: [String: Any] = [kSecClass as String:kSecClassGenericPassword,
      kSecAttrService as String:"local.cartethyia.petplus.api", kSecAttrAccount as String:origin]
    let data: [String: Any] = [kSecValueData as String:Data(state.keyDraft.utf8)]
    var result = SecItemUpdate(query as CFDictionary, data as CFDictionary)
    if result == errSecItemNotFound { result = SecItemAdd(query.merging(data) { _, new in new } as CFDictionary, nil) }
    state.keyFeedback = result == errSecSuccess ? state.ui("已存入本机钥匙串") : "保存失败（\(result)）"
    if result == errSecSuccess { state.keyDraft = "" }
  }
}
