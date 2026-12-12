import AppKit
import SwiftUI

struct ChatPair: Codable, Identifiable {
  let id: String, user: String, assistant: String
  var action: String?, emotion: String?, image: String?, art: [String]?, spriteArt: Bool?,
    pack: String?, picture: String?, clip: String?
}

struct PairArt: View {
  let pair: ChatPair, host: Host
  var body: some View {
    HStack {
      ForEach(pair.art ?? [], id: \.self) { path in
        if let image = NSImage(contentsOfFile: path) {
          Button {
            NSWorkspace.shared.open(URL(fileURLWithPath: path))
          } label: {
            Image(nsImage: image).resizable().scaledToFit().frame(maxWidth: 65, maxHeight: 55)
          }.buttonStyle(.plain)
        }
      }
      if pair.spriteArt == true, let row = names.firstIndex(of: pair.action ?? ""),
        host.sprite.frames.indices.contains(row), let frame = host.sprite.frames[row].first
      {
        Image(nsImage: frame).resizable().scaledToFit().frame(height: 52).accessibilityLabel(
          host.s.character.shortName + "的表情")
      }
    }
  }
}
final class HistoryEdits: ObservableObject {
  @Published var selected = Set<String>()
  @Published var confirmClear = false
}
struct ChatView: View {
  @ObservedObject var state: CompanionState
  let host: Host
  @ObservedObject var edits: HistoryEdits
  private func bubble(_ text: String, mine: Bool) -> some View {
    Text(verbatim: text).font(.system(size: 14, design: .rounded)).lineSpacing(3)
      .textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
      .padding(.vertical, 10).padding(.horizontal, 13)
      .background(
        mine ? state.accent.opacity(0.12) : Color(nsColor: .controlBackgroundColor),
        in: RoundedRectangle(cornerRadius: 15, style: .continuous))
  }
  private func exchange(_ pair: ChatPair) -> some View {
    VStack(alignment: .leading, spacing: 11) {
      HStack(alignment: .top, spacing: 10) {
        Toggle(
          state.ui("选择"),
          isOn: Binding(
            get: { edits.selected.contains(pair.id) },
            set: {
              if $0 { edits.selected.insert(pair.id) } else { edits.selected.remove(pair.id) }
            })
        )
        .labelsHidden().toggleStyle(.checkbox).padding(.top, 8)
        Spacer(minLength: 42)
        VStack(alignment: .trailing, spacing: 4) {
          if let path = pair.image, let img = NSImage(contentsOfFile: path) {
            Button {
              NSWorkspace.shared.open(URL(fileURLWithPath: path))
            } label: {
              Image(nsImage: img).resizable().scaledToFit().frame(maxHeight: 88)
            }.buttonStyle(.plain)
          }
          bubble(pair.user, mine: true).contextMenu {
            Button(state.ui("记住这句话")) { host.rememberText(pair.user, source: pair.id) }
            Button(state.ui("保存为我的偏好")) {
              host.rememberText(pair.user, source: pair.id, kind: "preference")
            }
            Button(state.ui("添加到待办…")) { host.noteTodo(pair.user) }
          }
        }
      }
      HStack(alignment: .top, spacing: 9) {
        Image(systemName: "sparkles").foregroundStyle(state.accent)
          .frame(width: 28, height: 28).background(state.accent.opacity(0.1), in: Circle())
        VStack(alignment: .leading, spacing: 5) {
          HStack {
            Text(state.useEnglish ? state.character.nameEN : state.character.shortName).font(
              .caption.bold())
            Button {
              host.readAloud(pair.assistant)
            } label: {
              Image(systemName: "speaker.wave.2")
            }
            .help(state.ui("朗读这句话"))
            Button {
              host.rememberText(pair.assistant, source: pair.id)
            } label: {
              Image(systemName: "bookmark")
            }
            .help(state.ui("保存为共同回忆"))
          }.buttonStyle(.plain).foregroundStyle(state.accent)
          bubble(pair.assistant, mine: false).contextMenu {
            Button(state.ui("保存为共同回忆")) { host.rememberText(pair.assistant, source: pair.id) }
          }
          PairArt(pair: pair, host: host)
        }
        Spacer(minLength: 75)
      }
    }.padding(.horizontal, 7).padding(.vertical, 5)
  }
  var transcript: some View {
    ScrollViewReader { scroll in
      ScrollView {
        LazyVStack(alignment: .leading, spacing: 15) {
          ForEach(Array(state.pairs.enumerated()), id: \.element.id) { i, pair in
            if state.config.rounds > 0 && i == max(0, state.pairs.count - state.config.rounds) {
              HStack {
                Rectangle().frame(height: 0.5)
                Text(
                  state.l(
                    "以下对话进入最近 \(state.config.rounds) 轮上下文",
                    "Following messages in \(state.config.rounds)-turn context")
                ).fixedSize()
                Rectangle().frame(height: 0.5)
              }.font(.caption).foregroundStyle(.secondary)
            }
            exchange(pair).id(pair.id)
          }
        }.frame(maxWidth: .infinity, alignment: .leading)
      }.onAppear { if let last = state.pairs.last { scroll.scrollTo(last.id, anchor: .bottom) } }
        .onChange(of: state.pairs.last?.id) { _, id in
          if let id { scroll.scrollTo(id, anchor: .bottom) }
        }
    }
  }
  var body: some View {
    VStack(alignment: .leading, spacing: 15) {
      HStack {
        Text(state.ui("聊天记录")).font(.title2.bold())
        Spacer()
        Button(state.ui("删除选中")) {
          host.send(["op": "history-delete", "ids": Array(edits.selected)])
          edits.selected.removeAll()
        }.disabled(edits.selected.isEmpty)
        Button(state.ui("清空…")) { edits.confirmClear = true }.disabled(state.pairs.isEmpty)
      }
      if state.pairs.isEmpty {
        ContentUnavailableView(state.ui("还没有已完成的对话。"), systemImage: "bubble.left.and.bubble.right")
      } else {
        transcript
      }
      Divider()
      HStack {
        Text(
          state.l(
            "只显示当前角色的记录。右键可以把话语存入日记。",
            "Only this character’s chats. Right-click to save to the journal.")
        )
        .font(.caption).foregroundStyle(.secondary)
        Spacer()
        Button(
          state.l("和" + state.character.shortName + "说话", "Chat with " + state.character.nameEN)
        ) { host.showChat() }.buttonStyle(.borderedProminent)
      }
    }.padding().frame(minWidth: 410, minHeight: 320)
      .alert(state.ui("清空这个角色的全部聊天记录？"), isPresented: $edits.confirmClear) {
        Button(state.ui("取消"), role: .cancel) {}
        Button(state.ui("清空"), role: .destructive) {
          edits.selected.removeAll()
          host.clearChat()
        }
      }
  }
}
