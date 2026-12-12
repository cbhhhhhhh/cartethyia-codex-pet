import AppKit
import SwiftUI

typealias CPPState<T> = SwiftUI.State<T>

extension Color {
  init(petHex: String) {
    let n = Int(petHex, radix: 16) ?? 0x437870
    self.init(
      red: Double((n >> 16) & 255) / 255, green: Double((n >> 8) & 255) / 255,
      blue: Double(n & 255) / 255)
  }
}
extension CompanionState {
  var useEnglish: Bool { config.interfaceLanguage == "en" }
  func l(_ zh: String, _ en: String) -> String { useEnglish ? en : zh }
  var accent: Color { Color(petHex: traits?.hue ?? "437870") }
  var paper: Color { Color(petHex: traits?.paper ?? "DAEBE4") }
  var relation: String {
    let tiers =
      useEnglish
      ? ["First meeting", "Getting closer", "In tune", "Together", "Cherished"]
      : ["初次相遇", "渐渐熟悉", "默契伙伴", "长久陪伴", "珍贵回忆"]
    return journal.value.growing ? tiers[journal.value.tier] : l("已暂停记录", "Recording paused")
  }
  func span(_ seconds: Int) -> String {
    l("\(seconds/3600) 小时 \(seconds/60%60) 分", "\(seconds/3600) h \(seconds/60%60) m")
  }
  func eventLabel(_ key: String) -> String {
    switch key {
    case "met": return l("第一次相遇", "First meeting")
    case "focus": return l("第一次一起专注", "First focus session")
    case "memory": return l("保存了第一条记忆", "First saved memory")
    default:
      if key.hasPrefix("birthday") { return l("一起过生日", "Birthday together") }
      if key.hasPrefix("day") {
        return l("相遇第 \(key.dropFirst(3)) 天", "Day \(key.dropFirst(3)) together")
      }
      return l("陪伴有了新的默契", "A new chapter together")
    }
  }
}
extension Host {
  func rememberText(_ text: String, source: String = "", kind: String = "experience") {
    s.journal.update { $0.put(Keepsake(text: text, kind: kind, source: source)) }
    openJournal()
  }
  func noteTodo(_ note: String) {
    if sleeping { return }
    card.todoText = String(note.prefix(256))
    card.dated = false
    showTodos()
  }
  func openJournal() {
    mainPage(.journal)
  }
}

struct JournalPage: View {
  @ObservedObject var state: CompanionState
  @ObservedObject var journal: Journal
  let host: Host
  @CPPState var search = ""
  @CPPState var selection = 0
  @CPPState var note = Keepsake(text: "", kind: "preference", source: "")
  @CPPState var editing = false
  @CPPState var filter = "*"
  var book: Album { journal.value }
  func setting<T>(_ k: WritableKeyPath<Album, T>) -> Binding<T> {
    Binding(get: { book[keyPath: k] }, set: { v in journal.update { $0[keyPath: k] = v } })
  }
  func profile(_ k: WritableKeyPath<Config, String?>) -> Binding<String> {
    Binding(
      get: { state.config[keyPath: k] ?? "" },
      set: { v in state.config[keyPath: k] = String(v.prefix(260)) })
  }
  var body: some View {
    VStack(alignment: .leading, spacing: 15) {
      HStack {
        Image(systemName: "book.pages").font(.title2).foregroundStyle(state.accent)
        Text(state.useEnglish ? state.character.nameEN : state.character.name).font(
          .title2.weight(.semibold))
        Spacer()
        Text(state.relation).font(.headline).foregroundStyle(state.accent)
      }
      Picker("", selection: $selection) {
        Text(state.l("记忆", "Memories") + " · \(book.memories.count)").tag(0)
        Text(state.l("日记", "Moments")).tag(1)
        Text(state.l("陪伴习惯", "Habits")).tag(2)
        Text(state.l("共享偏好", "Shared profile")).tag(3)
      }.labelsHidden().pickerStyle(.segmented)
      if !journal.problem.isEmpty { Text(journal.problem).foregroundStyle(.red) }
      switch selection {
      case 0: notebook
      case 1: milestones
      case 2: habits
      default: shared
      }
    }.tint(state.accent)
      .onChange(of: journal.role) { _, _ in
        editing = false
        search = ""
        note = Keepsake(text: "", kind: "preference", source: "")
      }
      .sheet(isPresented: $editing) { editor }
  }
  var notebook: some View {
    VStack(spacing: 12) {
      HStack {
        TextField(state.l("搜索记忆", "Search memories"), text: $search).textFieldStyle(.roundedBorder)
        Picker("", selection: $filter) {
          Text(state.l("全部", "All")).tag("*")
          Text(state.l("待确认", "Suggestions")).tag("pending")
          kinds
        }.labelsHidden().frame(width: 110)
        Button(state.l("新建记忆", "New memory")) {
          note = Keepsake(text: "", kind: "preference", source: "")
          editing = true
        }.buttonStyle(.borderedProminent).disabled(book.memories.count >= 256)
      }
      if book.memories.isEmpty {
        ContentUnavailableView(
          state.l("还没有保存的记忆", "No saved memories"), systemImage: "bookmark",
          description: Text(
            state.l(
              "在聊天记录中右键一句话，或在这里手动添加。", "Right-click a message in History or add a memory here.")))
      }
      ScrollView {
        LazyVStack(spacing: 10) {
          ForEach(
            book.memories.filter {
              (filter == "*" || ($0.pending ? filter == "pending" : $0.kind == filter))
                && (search.isEmpty || $0.text.localizedCaseInsensitiveContains(search))
            }
          ) { entry in
            VStack(alignment: .leading, spacing: 8) {
              HStack {
                Label(
                  entry.pending ? state.l("待你确认", "Review") : label(entry.kind),
                  systemImage: entry.pending ? "questionmark.circle" : "bookmark.fill"
                ).foregroundStyle(state.accent)
                Text(
                  entry.source.isEmpty ? state.l("手动添加", "Manual") : state.l("聊天记录", "From chat"))
                Text(Date(timeIntervalSince1970: entry.at), style: .date)
                if entry.expires > 0 {
                  Text("→")
                  Text(Date(timeIntervalSince1970: entry.expires), style: .date)
                }
                Spacer()
              }.font(.caption)
              Text(entry.text).textSelection(.enabled).frame(
                maxWidth: .infinity, alignment: .leading)
              HStack {
                if entry.pending {
                  Button(state.l("记住", "Remember")) {
                    var copy = entry
                    copy.pending = false
                    journal.update { $0.put(copy) }
                  }
                }
                Button(state.l("编辑", "Edit")) {
                  note = entry
                  editing = true
                }
                if !entry.pending {
                  Button(state.l("提醒我…", "Remind me…")) { host.noteTodo(entry.text) }
                }
                Spacer()
                Button(
                  entry.pending ? state.l("忽略", "Dismiss") : state.l("忘记", "Forget"),
                  role: .destructive
                ) { journal.update { $0.forget(entry.id) } }
              }.controlSize(.small)
            }.padding(14).background(.quinary, in: RoundedRectangle(cornerRadius: 13))
          }
        }
      }
      Toggle(
        state.l("从新对话中建议记忆，逐条确认", "Suggest memories from new messages for review"),
        isOn: setting(\.suggest))
      Text(
        state.l(
          "仅在本机识别你明确表达的偏好和近况。待确认项不会作为长期记忆发送。遗忘会停止引用来源，不会删除聊天原文。",
          "Local suggestions only. Pending notes stay out of prompts. Forgetting excludes the source from future context and keeps your transcript."
        )
      ).font(.caption).foregroundStyle(.secondary)
    }
  }
  func label(_ key: String) -> String {
    key == "preference"
      ? state.l("偏好", "Preference")
      : key == "temporary" ? state.l("临时约定", "Temporary") : state.l("共同经历", "Moment")
  }
  @ViewBuilder var kinds: some View {
    ForEach(["preference", "experience", "temporary"], id: \.self) { k in Text(label(k)).tag(k) }
  }
  var editor: some View {
    VStack(alignment: .leading, spacing: 14) {
      Text(state.l("留在记忆里", "Save for later")).font(.title2.bold())
      Picker(state.l("分类", "Kind"), selection: $note.kind) { kinds }.pickerStyle(.segmented)
      TextEditor(text: $note.text).font(.body).frame(height: 100).padding(6).border(.quaternary)
      if note.kind == "temporary" {
        DatePicker(
          state.l("有效期至", "Expires"),
          selection: Binding(
            get: { Date(timeIntervalSince1970: note.expires) },
            set: { note.expires = $0.timeIntervalSince1970 }), in: Date()...)
      }
      Text(
        state.l(
          "有效期结束时不再引用。提醒需要单独添加到待办。",
          "Expired notes leave the context. Add a separate reminder if needed.")
      ).font(.caption)
      HStack {
        Text("\(note.text.count)/320").foregroundStyle(.secondary)
        Spacer()
        Button(state.l("取消", "Cancel")) { editing = false }.keyboardShortcut(.cancelAction)
        Button(state.l("保存", "Save")) {
          var copy = note
          copy.pending = false
          if copy.kind != "temporary" { copy.expires = 0 }
          journal.update { $0.put(copy) }
          editing = false
        }.keyboardShortcut(.defaultAction).disabled(
          note.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || note.text.count > 320
            || (note.kind == "temporary" && note.expires <= Date().timeIntervalSince1970)
            || book.memories.contains { $0.id != note.id && $0.text == note.text })
      }
    }.padding(24).frame(width: 460).onChange(of: note.kind, initial: true) { _, k in
      if k == "temporary" && note.expires < Date().timeIntervalSince1970 {
        note.expires = Date().timeIntervalSince1970 + 86400
      }
    }
  }
  var milestones: some View {
    VStack(alignment: .leading, spacing: 14) {
      HStack(spacing: 24) {
        summary(state.l("相遇天数", "Days together"), "\(book.days)")
        summary(state.l("可见陪伴", "Time visible"), state.span(book.together))
        summary(state.l("累计专注", "Focus time"), state.span(book.focused))
      }.padding().background(state.paper.opacity(0.25), in: RoundedRectangle(cornerRadius: 14))
      if let name = book.plays.max(by: { $0.value < $1.value })?.key {
        Text(state.l("常点播的动作 · ", "Most requested · ") + name)
      }
      ScrollView {
        LazyVStack(alignment: .leading, spacing: 16) {
          ForEach(book.moments) { m in
            HStack(spacing: 12) {
              if let picture = state.pictures.first(where: {
                $0.id
                  == (m.id == "met" ? "calm-0" : m.id.hasPrefix("birthday") ? "happy-1" : "happy-0")
              }),
                let img = picture.thumbnail(size: 62)
              {
                Image(nsImage: img).resizable().scaledToFit().frame(width: 62, height: 62)
                  .background(state.accent.opacity(0.1), in: RoundedRectangle(cornerRadius: 12))
              } else {
                Image(systemName: "sparkle").foregroundStyle(state.accent)
              }
              Text(state.eventLabel(m.id)).font(.headline)
              Spacer()
              Text(Date(timeIntervalSince1970: m.at), style: .date).foregroundStyle(.secondary)
            }
          }
        }
      }
      Toggle(state.l("记录陪伴、关系与纪念日", "Record time and milestones"), isOn: setting(\.growing))
      Text(
        state.l(
          "从首次使用新版开始记录。离线不扣减，锁屏不计时，所有动作始终可用。",
          "Records start with this version. No loss while away. Lock pauses time. All actions stay available."
        )
      ).font(.caption).foregroundStyle(.secondary)
    }
  }
  func summary(_ title: String, _ data: String) -> some View {
    VStack(alignment: .leading) {
      Text(title).foregroundStyle(.secondary)
      Text(data).font(.title3.weight(.medium).monospacedDigit())
    }.frame(maxWidth: .infinity, alignment: .leading)
  }
  var habits: some View {
    Form {
      Section(state.l("自主活动", "Activity")) {
        Picker(state.l("陪伴方式", "Style"), selection: setting(\.mode)) {
          ForEach(
            Array(["work", "quiet", "natural", "lively", "custom"].enumerated()), id: \.element
          ) { i, k in
            Text(
              state.l(
                ["仅工作提醒", "安静", "自然", "活泼", "自定义"][i],
                ["Work only", "Quiet", "Natural", "Lively", "Custom"][i])
            ).tag(k)
          }
        }
        if book.mode == "custom" {
          Slider(value: setting(\.pace), in: 0.4...3, step: 0.1) {
            Text(state.l("动作间隔", "Interval") + " ×" + String(format: "%.1f", book.pace))
          }
        }
        if let t = state.traits {
          Text(state.useEnglish ? state.descriptionOf(state.character) : t.tone).foregroundStyle(
            .secondary)
        }
      }
      Section(state.l("主动交流", "Proactive speech")) {
        Toggle(state.l("开启碎碎念", "Enable whispers"), isOn: $state.config.whispers)
        Picker(
          state.l("内容来源", "Source"),
          selection: Binding(
            get: { state.config.offlineLines == true }, set: { state.config.offlineLines = $0 })
        ) {
          Text(state.l("本地角色台词", "Offline lines")).tag(true)
          Text(state.l("已配置的模型", "Configured model")).tag(false)
        }
        Text(
          state.l(
            "仅工作提醒与安静模式会暂停主动台词。模型需要另行配置，调用可能产生用量。",
            "Work only and Quiet suppress spontaneous lines. Model use requires setup and may be billed."
          )
        ).font(.caption)
      }
    }.formStyle(.grouped)
  }
  var shared: some View {
    Form {
      Section(state.l("仅共享你主动填写的资料", "Only the details you enter here are shared")) {
        TextField(state.l("称呼", "Address me as"), text: profile(\.sharedAddress))
        TextField(state.l("生日 MM-DD", "Birthday MM-DD"), text: profile(\.sharedBirthday))
        TextField(state.l("共同偏好", "Preferences"), text: profile(\.sharedBio), axis: .vertical)
        TextField(
          state.l("禁谈内容（逗号分隔）", "Blocked topics, comma separated"), text: profile(\.sharedBlocks),
          axis: .vertical)
      }
      Text(
        state.l(
          "同一档案下的角色可共用这些资料。启用模型时，称呼、偏好、禁谈规则和当前角色确认的记忆可进入请求。生日只用于本机纪念提醒。",
          "Shared within this profile. Your address, preferences, exclusions and confirmed memories can enter model requests. Birthdays stay local."
        )
      ).font(.callout).foregroundStyle(.secondary)
    }.formStyle(.grouped)
  }
}
